import io
import json
import re
from datetime import timedelta
from pathlib import Path

import bleach
import markdown
from PIL import Image, UnidentifiedImageError
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Q, Sum
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_http_methods

from .api import api
from .models import (
    Document,
    Note,
    Preference,
    Plugin,
    Theme,
    StoreApp,
    News,
    Folder,
    DocumentVersion,
    ShareLink,
    UserApp,
    CalendarEntry,
    Bookmark,
    ChatMessage,
    SystemConfig,
    PythonAppState,
)
from .security import audit, allow_attempt


def checked_text(value, maximum=1_000_000):
    value = str(value)
    if len(value.encode("utf-8")) > maximum:
        raise ValidationError(f"Максимум {maximum} байт текста.")
    return value


def folder_path(value):
    value = str(value).strip().strip("/") or "Документы"
    if (
        len(value) > 240
        or any(part in ["", ".", ".."] for part in value.split("/"))
        or any(ord(c) < 32 or c == "\\" for c in value)
    ):
        raise ValidationError("Некорректный путь папки.")
    return value


def ensure_folder(user, path):
    parts = path.split("/")
    for index in range(1, len(parts) + 1):
        Folder.objects.get_or_create(owner=user, path="/".join(parts[:index]))


def limits(user):
    config = SystemConfig.objects.first()
    pref, _ = Preference.objects.get_or_create(owner=user)
    return (
        (pref.storage_limit_mb or (config.storage_limit_mb if config else 100))
        * 1024**2,
        (pref.upload_limit_mb or (config.upload_limit_mb if config else 20)) * 1024**2,
    )


def used_storage(user):
    total = Document.objects.filter(owner=user).aggregate(n=Sum("byte_size"))["n"] or 0
    total += Note.objects.filter(owner=user).aggregate(n=Sum("byte_size"))["n"] or 0
    total += sum(
        len(text.encode("utf-8"))
        for text in DocumentVersion.objects.filter(document__owner=user).values_list(
            "content", flat=True
        )
    )
    total += (
        PythonAppState.objects.filter(owner=user).aggregate(n=Sum("byte_size"))["n"]
        or 0
    )
    pref = Preference.objects.filter(owner=user).first()
    if pref and pref.custom_wallpaper:
        try:
            total += pref.custom_wallpaper.size
        except FileNotFoundError:
            pass
    return total


def check_quota(user, additional):
    if additional > 0 and used_storage(user) + additional > limits(user)[0]:
        raise ValidationError(
            "Недостаточно места. Очистите корзину или историю версий; администратор может увеличить квоту."
        )


def lock_storage(user):
    Preference.objects.get_or_create(owner=user)
    return Preference.objects.select_for_update().get(owner=user)


def file_data(obj):
    return {
        "id": obj.pk,
        "name": obj.name,
        "content": obj.content if not obj.blob else "",
        "folder": obj.folder,
        "updated_at": obj.updated_at,
        "deleted_at": obj.deleted_at,
        "byte_size": obj.byte_size,
        "blob": bool(obj.blob),
        "media_type": obj.media_type,
        "url": reverse("file_content", args=[obj.pk]),
    }


def app_is_installed(user, slug):
    app = StoreApp.objects.filter(slug=slug, listed=True).first()
    if not app:
        return False
    if app.kind == "python":
        from django.conf import settings
        from .models import PythonApplication

        if (
            not settings.ORBIT_PYTHON_APPS_ENABLED
            or not user.is_authenticated
            or not PythonApplication.objects.filter(app=app, enabled=True).exists()
        ):
            return False
    override = (
        UserApp.objects.filter(owner=user, app=app).first()
        if user.is_authenticated
        else None
    )
    return override.installed if override else app.installed


@require_http_methods(["GET"])
def state(request):
    config = SystemConfig.objects.select_related("active_theme").first()
    default = (
        config.active_theme.slug
        if config and config.active_theme and config.active_theme.installed
        else "aurora"
    )
    data = {"authenticated": request.user.is_authenticated, "installed": bool(config)}
    if request.user.is_authenticated:
        pref, _ = Preference.objects.get_or_create(owner=request.user)
        storage, upload = limits(request.user)
        note_enabled = not Plugin.objects.filter(slug="notes", enabled=False).exists()
        data.update(
            username=request.user.username,
            display_name=pref.display_name or request.user.username,
            is_staff=request.user.is_staff,
            wallpaper=pref.wallpaper or default,
            theme_mode=pref.theme_mode,
            accent=pref.accent,
            pinned_apps=pref.pinned_apps,
            workspace=pref.workspace,
            icon_positions=pref.icon_positions,
            custom_wallpaper=reverse("wallpaper") if pref.custom_wallpaper else "",
            files=[
                file_data(f)
                for f in Document.objects.filter(owner=request.user, deleted_at=None)
            ],
            notes=(
                list(Note.objects.filter(owner=request.user, deleted_at=None).values())
                if note_enabled
                else []
            ),
            trash={
                "files": [
                    file_data(f)
                    for f in Document.objects.filter(
                        owner=request.user, deleted_at__isnull=False
                    )
                ],
                "notes": (
                    list(
                        Note.objects.filter(
                            owner=request.user, deleted_at__isnull=False
                        ).values()
                    )
                    if note_enabled
                    else []
                ),
            },
            folders=list(
                Folder.objects.filter(owner=request.user).values("id", "path")
            ),
            storage={
                "used": used_storage(request.user),
                "limit": storage,
                "upload_limit": upload,
            },
        )
    response = JsonResponse(data)
    response["Cache-Control"] = "no-store"
    return response


@require_http_methods(["POST"])
@api
def files(request):
    name = str(request.payload.get("name", "")).strip()[:150]
    if not name:
        raise ValidationError("Укажите название файла.")
    content = checked_text(request.payload.get("content", ""))
    path = folder_path(request.payload.get("folder", "Документы"))
    size = len(content.encode("utf-8"))
    with transaction.atomic():
        lock_storage(request.user)
        check_quota(request.user, size)
        ensure_folder(request.user, path)
        obj = Document.objects.create(
            owner=request.user, name=name, content=content, folder=path, byte_size=size
        )
        audit(request.user, "file_created", name)
    return JsonResponse({"id": obj.pk}, status=201)


def update_document(request, obj, payload):
    if obj.blob and "content" in payload:
        raise ValidationError("Бинарный файл нельзя изменять текстовым редактором.")
    content = checked_text(payload.get("content", obj.content))
    name = str(payload.get("name", obj.name)).strip()[:150] or obj.name
    path = folder_path(payload.get("folder", obj.folder))
    size = obj.byte_size if obj.blob else len(content.encode("utf-8"))
    changed = not obj.blob and (content != obj.content or name != obj.name)
    versions = list(obj.versions.order_by("-pk"))
    version_delta = len(obj.content.encode("utf-8")) if changed else 0
    if changed and len(versions) >= 20:
        version_delta -= sum(len(v.content.encode("utf-8")) for v in versions[19:])
    check_quota(request.user, size - obj.byte_size + version_delta)
    if changed:
        DocumentVersion.objects.create(document=obj, name=obj.name, content=obj.content)
        stale = list(obj.versions.values_list("pk", flat=True)[20:])
        obj.versions.filter(pk__in=stale).delete()
    ensure_folder(request.user, path)
    obj.content, obj.name, obj.folder, obj.byte_size = content, name, path, size
    obj.save()


@require_http_methods(["PATCH", "DELETE"])
@api
def file_detail(request, pk):
    with transaction.atomic():
        lock_storage(request.user)
        obj = get_object_or_404(
            Document.objects.select_for_update(),
            pk=pk,
            owner=request.user,
            deleted_at=None,
        )
        if request.method == "DELETE":
            obj.deleted_at = timezone.now()
            obj.save(update_fields=["deleted_at"])
            obj.share_links.all().delete()
            audit(request.user, "file_trashed", obj.name)
        else:
            update_document(request, obj, request.payload)
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
@api
def upload(request):
    incoming = request.FILES.get("file")
    if not incoming:
        raise ValidationError("Выберите файл.")
    if incoming.size > limits(request.user)[1]:
        raise ValidationError("Файл больше разрешённого лимита загрузки.")
    path = folder_path(request.POST.get("folder", "Документы"))
    name = Path(incoming.name.replace("\\", "/")).name[:150] or "Файл"
    suffix = Path(name).suffix.lower()
    media_type = "application/octet-stream"
    # Never serve HTML, SVG, or arbitrary uploaded scripts inline.
    if suffix in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
        try:
            image = Image.open(incoming)
            image.verify()
            media_type = Image.MIME.get(image.format, "application/octet-stream")
        except (
            UnidentifiedImageError,
            OSError,
            SyntaxError,
            Image.DecompressionBombError,
        ):
            raise ValidationError("Изображение повреждено или слишком большое.")
        finally:
            incoming.seek(0)
    elif suffix == ".pdf" and incoming.read(5) == b"%PDF-":
        media_type = "application/pdf"
        incoming.seek(0)
    elif suffix in [".mp3", ".ogg", ".wav", ".mp4", ".webm"]:
        media_type = {
            ".mp3": "audio/mpeg",
            ".ogg": "audio/ogg",
            ".wav": "audio/wav",
            ".mp4": "video/mp4",
            ".webm": "video/webm",
        }[suffix]
    incoming.seek(0)
    obj = None
    try:
        with transaction.atomic():
            lock_storage(request.user)
            check_quota(request.user, incoming.size)
            ensure_folder(request.user, path)
            obj = Document(
                owner=request.user,
                name=name,
                folder=path,
                byte_size=incoming.size,
                media_type=media_type,
            )
            obj.blob.save(name, incoming, save=False)
            obj.save()
            audit(request.user, "file_uploaded", name)
    except Exception:
        if obj and obj.blob:
            obj.blob.delete(save=False)
        raise
    return JsonResponse(file_data(obj), status=201)


def stream_document(obj, attachment=False):
    safe_types = [
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/gif",
        "application/pdf",
        "audio/mpeg",
        "audio/ogg",
        "audio/wav",
        "video/mp4",
        "video/webm",
    ]
    if obj.blob:
        try:
            response = FileResponse(
                obj.blob.open("rb"),
                content_type=(
                    obj.media_type
                    if obj.media_type in safe_types
                    else "application/octet-stream"
                ),
                as_attachment=attachment or obj.media_type not in safe_types,
                filename=obj.name,
            )
        except FileNotFoundError:
            raise Http404("Файл не найден в хранилище.")
    else:
        response = FileResponse(
            io.BytesIO(obj.content.encode("utf-8")),
            content_type="text/plain; charset=utf-8",
            as_attachment=True,
            filename=obj.name,
        )
    if obj.media_type == "application/pdf":
        response["X-Frame-Options"] = "SAMEORIGIN"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = (
        "sandbox; default-src 'none'; media-src 'self'"
    )
    return response


@require_http_methods(["GET"])
@api
def file_content(request, pk):
    obj = get_object_or_404(Document, pk=pk, owner=request.user, deleted_at=None)
    return stream_document(obj, request.GET.get("download") == "1")


@require_http_methods(["GET", "POST", "DELETE"])
@api
def versions(request, pk):
    with transaction.atomic():
        lock_storage(request.user)
        obj = get_object_or_404(
            Document.objects.select_for_update(),
            pk=pk,
            owner=request.user,
            deleted_at=None,
        )
        if obj.blob:
            raise ValidationError("История доступна только текстовым документам.")
        if request.method == "GET":
            return JsonResponse(
                {
                    "versions": list(
                        obj.versions.values("id", "name", "content", "created_at")
                    )
                }
            )
        if request.method == "DELETE":
            obj.versions.all().delete()
        else:
            version = get_object_or_404(
                DocumentVersion, pk=request.payload.get("id"), document=obj
            )
            update_document(
                request, obj, {"name": version.name, "content": version.content}
            )
            audit(request.user, "version_restored", obj.name)
    return JsonResponse({"ok": True})


@require_http_methods(["GET", "POST"])
@api
def shares(request, pk):
    obj = get_object_or_404(Document, pk=pk, owner=request.user, deleted_at=None)
    if request.method == "POST":
        hours = int(request.payload.get("hours", 24))
        if not 1 <= hours <= 720:
            raise ValidationError("Срок ссылки — от 1 часа до 30 дней.")
        if obj.share_links.filter(expires_at__gt=timezone.now()).count() >= 20:
            raise ValidationError("Сначала отзовите одну из активных ссылок.")
        link = ShareLink.objects.create(
            document=obj, expires_at=timezone.now() + timedelta(hours=hours)
        )
        audit(request.user, "share_created", obj.name)
    return JsonResponse(
        {
            "links": [
                {
                    "token": str(link.token),
                    "url": reverse("shared_file", args=[link.token]),
                    "expires_at": link.expires_at,
                }
                for link in obj.share_links.filter(expires_at__gt=timezone.now())
            ]
        }
    )


@require_http_methods(["DELETE"])
@api
def revoke_share(request, token):
    get_object_or_404(ShareLink, token=token, document__owner=request.user).delete()
    return JsonResponse({"ok": True})


@require_http_methods(["GET"])
def shared_file(request, token):
    link = get_object_or_404(
        ShareLink.objects.select_related("document"),
        token=token,
        expires_at__gt=timezone.now(),
        document__deleted_at=None,
    )
    return stream_document(link.document, attachment=True)


@require_http_methods(["POST", "DELETE"])
@api
def trash(request, kind, pk):
    model = {"files": Document, "notes": Note}.get(kind)
    if model is None:
        raise Http404
    if kind == "notes" and Plugin.objects.filter(slug="notes", enabled=False).exists():
        return JsonResponse({"error": "Плагин заметок выключен."}, status=403)
    obj = get_object_or_404(model, pk=pk, owner=request.user, deleted_at__isnull=False)
    if request.method == "POST":
        obj.deleted_at = None
        obj.save(update_fields=["deleted_at"])
        if kind == "files":
            ensure_folder(request.user, obj.folder)
        audit(
            request.user,
            "trash_restored",
            getattr(obj, "name", getattr(obj, "title", "")),
        )
    else:
        if kind == "files" and obj.blob:
            obj.blob.delete(save=False)
        obj.delete()
        audit(request.user, "trash_deleted", kind)
    return JsonResponse({"ok": True})


@require_http_methods(["POST", "PATCH", "DELETE"])
@api
def folders(request, pk=None):
    with transaction.atomic():
        lock_storage(request.user)
        if pk is None:
            path = folder_path(request.payload.get("path", ""))
            ensure_folder(request.user, path)
        else:
            obj = get_object_or_404(Folder, pk=pk, owner=request.user)
            children = Folder.objects.filter(owner=request.user).filter(
                Q(path=obj.path) | Q(path__startswith=obj.path + "/")
            )
            docs = Document.objects.filter(owner=request.user).filter(
                Q(folder=obj.path) | Q(folder__startswith=obj.path + "/")
            )
            if request.method == "DELETE":
                doc_ids = list(docs.values_list("pk", flat=True))
                docs.filter(deleted_at=None).update(deleted_at=timezone.now())
                ShareLink.objects.filter(document_id__in=doc_ids).delete()
                children.delete()
            else:
                new = folder_path(request.payload.get("path", ""))
                if new.startswith(obj.path + "/") or (
                    new != obj.path
                    and Folder.objects.filter(owner=request.user, path=new).exists()
                ):
                    raise ValidationError(
                        "Нельзя переместить папку в саму себя или заменить существующую."
                    )
                paths = [
                    (folder.pk, new + folder.path[len(obj.path) :])
                    for folder in children
                ]
                if any(len(path) > 240 for _, path in paths):
                    raise ValidationError("Слишком длинный путь.")
                for key, path in paths:
                    Folder.objects.filter(pk=key).update(path=path)
                for doc in docs:
                    doc.folder = new + doc.folder[len(obj.path) :]
                    doc.save(update_fields=["folder"])
                ensure_folder(request.user, new)
    return JsonResponse({"ok": True})


@require_http_methods(["POST", "PATCH", "DELETE"])
@api
def notes(request, pk=None):
    if Plugin.objects.filter(slug="notes", enabled=False).exists():
        return JsonResponse({"error": "Плагин заметок выключен."}, status=403)
    with transaction.atomic():
        lock_storage(request.user)
        obj = (
            get_object_or_404(
                Note.objects.select_for_update(),
                pk=pk,
                owner=request.user,
                deleted_at=None,
            )
            if pk
            else Note(owner=request.user)
        )
        if request.method == "DELETE":
            if not pk:
                raise Http404
            obj.deleted_at = timezone.now()
            obj.save(update_fields=["deleted_at"])
        else:
            obj.title = (
                str(request.payload.get("title", obj.title)).strip()[:150]
                or "Без названия"
            )
            obj.content = checked_text(request.payload.get("content", obj.content))
            size = len(obj.content.encode("utf-8"))
            check_quota(request.user, size - obj.byte_size)
            obj.byte_size = size
            obj.save()
    return JsonResponse({"id": obj.pk, "ok": True}, status=201 if not pk else 200)


@require_http_methods(["PATCH"])
@api
def preferences(request):
    pref, _ = Preference.objects.get_or_create(owner=request.user)
    data = request.payload
    if Theme.objects.filter(slug=data.get("wallpaper"), installed=True).exists():
        pref.wallpaper = data["wallpaper"]
    if "display_name" in data:
        pref.display_name = str(data["display_name"])[:80]
    if data.get("theme_mode") in ["light", "dark"]:
        pref.theme_mode = data["theme_mode"]
    if "accent" in data:
        if not re.fullmatch("#[0-9a-fA-F]{6}", str(data["accent"])):
            raise ValidationError("Некорректный цвет.")
        pref.accent = data["accent"]
    if "pinned_apps" in data:
        value = data["pinned_apps"]
        if (
            not isinstance(value, list)
            or len(value) > 16
            or not all(
                isinstance(x, str) and re.fullmatch("[a-z][a-z0-9_-]{0,49}", x)
                for x in value
            )
        ):
            raise ValidationError("Некорректная панель приложений.")
        pref.pinned_apps = value
    if "workspace" in data:
        value = data["workspace"]
        if not isinstance(value, list) or len(value) > 16:
            raise ValidationError("Слишком много окон.")
        cleaned = []
        for item in value:
            if not isinstance(item, dict) or not re.fullmatch(
                "[a-z][a-z0-9_-]{0,49}", str(item.get("app", ""))
            ):
                raise ValidationError("Некорректное окно.")
            cleaned.append(
                {
                    "app": item["app"],
                    **{
                        key: max(0, min(10000, int(item.get(key, 0))))
                        for key in ["x", "y", "w", "h"]
                    },
                }
            )
        pref.workspace = cleaned
    if "icon_positions" in data:
        value = data["icon_positions"]
        if not isinstance(value, dict) or len(value) > 32:
            raise ValidationError("Некорректное расположение значков.")
        pref.icon_positions = {
            str(k)[:50]: [max(0, min(10000, int(c))) for c in v]
            for k, v in value.items()
            if isinstance(v, list) and len(v) == 2
        }
    pref.save()
    return JsonResponse({"ok": True})


@require_http_methods(["GET", "POST", "DELETE"])
@api
def wallpaper(request):
    pref, _ = Preference.objects.get_or_create(owner=request.user)
    if request.method == "GET":
        if not pref.custom_wallpaper:
            raise Http404
        response = FileResponse(
            pref.custom_wallpaper.open("rb"), content_type="image/jpeg"
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
    if request.method == "DELETE":
        pref.custom_wallpaper.delete(save=True)
        return JsonResponse({"ok": True})
    file = request.FILES.get("file")
    if not file or file.size > 5 * 1024**2:
        raise ValidationError("Выберите изображение до 5 МБ.")
    try:
        image = Image.open(file)
        if image.width > 4096 or image.height > 4096:
            raise ValidationError("Максимальный размер обоев — 4096 × 4096.")
        image = image.convert("RGB")
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=85)
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ValidationError("Не удалось открыть изображение.")
    with transaction.atomic():
        lock_storage(request.user)
        old = pref.custom_wallpaper
        old_name = old.name if old else ""
        old_storage = old.storage
        old_size = old.size if old else 0
        check_quota(request.user, len(output.getvalue()) - old_size)
        pref.custom_wallpaper.save(
            "wallpaper.jpg", ContentFile(output.getvalue()), save=True
        )
        if old_name:
            old_storage.delete(old_name)
    return JsonResponse({"ok": True})


@require_http_methods(["GET"])
def catalog(request):
    config = SystemConfig.objects.select_related("active_theme").first()
    from django.conf import settings

    available_apps = StoreApp.objects.filter(listed=True)
    if not settings.ORBIT_PYTHON_APPS_ENABLED or not request.user.is_authenticated:
        available_apps = available_apps.exclude(kind="python")
    else:
        available_apps = available_apps.exclude(
            Q(kind="python") & ~Q(python_application__enabled=True)
        )
    all_apps = list(
        available_apps.values(
            "slug",
            "name",
            "description",
            "kind",
            "launch_url",
            "screenshot_url",
            "changelog",
            "version",
            "category",
            "installed",
        )
    )
    overrides = (
        dict(
            UserApp.objects.filter(owner=request.user).values_list(
                "app__slug", "installed"
            )
        )
        if request.user.is_authenticated
        else {}
    )
    for app in all_apps:
        app["installed"] = overrides.get(app["slug"], app["installed"])
        if app["kind"] == "python":
            app["launch_url"] = reverse("python_app_launch", args=[app["slug"]])
    return JsonResponse(
        {
            "system_name": config.name if config else "Orbit OS",
            "tagline": config.tagline if config else "",
            "registration_open": bool(config and config.registration_open),
            "default_theme": (
                config.active_theme.slug
                if config and config.active_theme and config.active_theme.installed
                else "aurora"
            ),
            "plugins": list(Plugin.objects.values("slug", "enabled")),
            "themes": list(
                Theme.objects.filter(installed=True).values(
                    "slug", "name", "color_a", "color_b", "color_c"
                )
            ),
            "apps": [app for app in all_apps if app["installed"]],
            "store": all_apps,
        }
    )


@require_http_methods(["POST"])
@api
def install_app(request, slug):
    app = get_object_or_404(StoreApp, slug=slug, listed=True)
    if app.kind == "python":
        from django.conf import settings
        from .models import PythonApplication

        if (
            not settings.ORBIT_PYTHON_APPS_ENABLED
            or not PythonApplication.objects.filter(app=app, enabled=True).exists()
        ):
            raise Http404
    if request.payload.get("action") not in ["install", "uninstall"]:
        raise ValidationError("Неизвестное действие.")
    enabled = request.payload["action"] == "install"
    UserApp.objects.update_or_create(
        owner=request.user, app=app, defaults={"installed": enabled}
    )
    audit(request.user, "app_installed" if enabled else "app_uninstalled", app.name)
    return JsonResponse({"ok": True})


@require_http_methods(["GET"])
def published_news(request):
    if not app_is_installed(request.user, "news"):
        return JsonResponse(
            {"error": "Приложение «Новости» не установлено."}, status=403
        )
    return JsonResponse(
        {
            "posts": list(
                News.objects.filter(is_published=True).values(
                    "id", "title", "content", "created_at"
                )[:100]
            )
        }
    )


@require_http_methods(["GET"])
@api
def search(request):
    query = request.GET.get("q", "").strip()[:100]
    if len(query) < 2:
        return JsonResponse({"files": [], "notes": [], "apps": [], "news": []})
    notes = Note.objects.filter(owner=request.user, deleted_at=None).filter(
        Q(title__icontains=query) | Q(content__icontains=query)
    )
    if Plugin.objects.filter(slug="notes", enabled=False).exists():
        notes = Note.objects.none()
    return JsonResponse(
        {
            "files": list(
                Document.objects.filter(owner=request.user, deleted_at=None)
                .filter(Q(name__icontains=query) | Q(content__icontains=query))
                .values("id", "name", "folder")[:30]
            ),
            "notes": list(notes.values("id", "title")[:30]),
            "apps": list(
                StoreApp.objects.filter(listed=True)
                .filter(Q(name__icontains=query) | Q(description__icontains=query))
                .values("slug", "name")[:20]
            ),
            "news": list(
                News.objects.filter(is_published=True)
                .filter(Q(title__icontains=query) | Q(content__icontains=query))
                .values("id", "title")[:20]
            ),
        }
    )


@require_http_methods(["POST"])
@api
def markdown_preview(request):
    text = checked_text(request.payload.get("content", ""), 100000)
    html = markdown.markdown(text, extensions=["fenced_code", "tables", "nl2br"])
    html = bleach.clean(
        html,
        tags=[
            "p",
            "br",
            "strong",
            "em",
            "h1",
            "h2",
            "h3",
            "h4",
            "ul",
            "ol",
            "li",
            "blockquote",
            "code",
            "pre",
            "a",
            "table",
            "thead",
            "tbody",
            "tr",
            "td",
            "th",
            "hr",
        ],
        attributes={"a": ["href", "title"]},
        protocols=["http", "https", "mailto"],
        strip=True,
    )
    return JsonResponse({"html": html})


def entry_data(data, obj):
    obj.title = str(data.get("title", obj.title)).strip()[:160]
    if not obj.title:
        raise ValidationError("Укажите название.")
    obj.description = checked_text(data.get("description", obj.description), 20000)
    if "starts_at" in data:
        date = parse_datetime(str(data["starts_at"]))
        if not date:
            raise ValidationError("Укажите дату и время.")
        obj.starts_at = timezone.make_aware(date) if timezone.is_naive(date) else date
    if not obj.starts_at:
        raise ValidationError("Укажите дату.")
    if "reminder_at" in data:
        date = parse_datetime(str(data["reminder_at"])) if data["reminder_at"] else None
        if data["reminder_at"] and not date:
            raise ValidationError("Некорректное время напоминания.")
        obj.reminder_at = (
            timezone.make_aware(date) if date and timezone.is_naive(date) else date
        )
        obj.reminder_sent = False
    for key in ["is_task", "completed"]:
        if key in data:
            if not isinstance(data[key], bool):
                raise ValidationError("Ожидалось логическое значение.")
            setattr(obj, key, data[key])


@require_http_methods(["GET", "POST", "PATCH", "DELETE"])
@api
def calendar(request, pk=None):
    if request.method == "GET":
        return JsonResponse(
            {"entries": list(CalendarEntry.objects.filter(owner=request.user).values())}
        )
    obj = (
        get_object_or_404(CalendarEntry, pk=pk, owner=request.user)
        if pk
        else CalendarEntry(owner=request.user)
    )
    if request.method == "DELETE":
        if not pk:
            raise Http404
        obj.delete()
    else:
        entry_data(request.payload, obj)
        obj.save()
    return JsonResponse({"ok": True, "id": obj.pk})


@require_http_methods(["GET", "POST"])
@api
def reminders(request):
    due = CalendarEntry.objects.filter(
        owner=request.user,
        reminder_at__lte=timezone.now(),
        reminder_sent=False,
        completed=False,
    )
    if request.method == "POST":
        ids = request.payload.get("ids", [])
        if not isinstance(ids, list) or len(ids) > 100:
            raise ValidationError("Некорректные уведомления.")
        due.filter(pk__in=ids).update(reminder_sent=True)
        return JsonResponse({"ok": True})
    return JsonResponse({"entries": list(due.values("id", "title", "starts_at")[:30])})


@require_http_methods(["GET", "POST", "PATCH", "DELETE"])
@api
def bookmarks(request, pk=None):
    if request.method == "GET":
        return JsonResponse(
            {"bookmarks": list(Bookmark.objects.filter(owner=request.user).values())}
        )
    obj = (
        get_object_or_404(Bookmark, pk=pk, owner=request.user)
        if pk
        else Bookmark(owner=request.user)
    )
    if request.method == "DELETE":
        if not pk:
            raise Http404
        obj.delete()
    else:
        obj.title = str(request.payload.get("title", obj.title)).strip()[:150]
        obj.url = str(request.payload.get("url", obj.url)).strip()[:1000]
        obj.category = (
            str(request.payload.get("category", obj.category)).strip()[:80]
            or "Избранное"
        )
        obj.full_clean()
        obj.save()
    return JsonResponse({"ok": True, "id": obj.pk})


@require_http_methods(["GET", "POST"])
@api
def chat(request):
    if request.method == "POST":
        if not allow_attempt(request, "chat", 60, 60):
            return JsonResponse(
                {"error": "Слишком много сообщений. Подождите минуту."}, status=429
            )
        peer = get_object_or_404(
            get_user_model(), pk=request.payload.get("recipient"), is_active=True
        )
        if peer.pk == request.user.pk:
            raise ValidationError("Выберите другого собеседника.")
        content = checked_text(request.payload.get("content", ""), 2000).strip()
        if not content:
            raise ValidationError("Введите сообщение.")
        ChatMessage.objects.create(sender=request.user, recipient=peer, content=content)
        return JsonResponse({"ok": True}, status=201)
    users = [
        {
            "id": user.pk,
            "name": (
                user.preference.display_name
                if hasattr(user, "preference") and user.preference.display_name
                else user.username
            ),
        }
        for user in get_user_model()
        .objects.filter(is_active=True)
        .exclude(pk=request.user.pk)
        .select_related("preference")[:200]
    ]
    peer = request.GET.get("with")
    messages = []
    if peer:
        peer_id = int(peer)
        queryset = ChatMessage.objects.filter(
            Q(sender=request.user, recipient_id=peer_id)
            | Q(sender_id=peer_id, recipient=request.user)
        ).order_by("-pk")[:100]
        messages = list(
            reversed(
                list(
                    queryset.values(
                        "id", "sender_id", "recipient_id", "content", "created_at"
                    )
                )
            )
        )
    return JsonResponse({"users": users, "messages": messages, "self": request.user.pk})
