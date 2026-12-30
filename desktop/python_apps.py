"""Trusted .py applications. Validation is NOT isolation or a security sandbox.

Only a superuser can upload/enable source. Source is stored in SQLite, is not
imported at startup or on installation, and executes on an authorized launch.
"""

import ast
import json
import logging
import re
import types
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.middleware.csrf import get_token
from django.utils.html import format_html
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_http_methods

from .models import PythonApplication, PythonAppState, StoreApp

MAX_SOURCE_BYTES = 256 * 1024
MAX_STATE_BYTES = 64 * 1024
logger = logging.getLogger(__name__)


def parse_application(upload):
    """Read literal metadata and compile-check syntax; never execute uploaded code."""
    if Path(upload.name).suffix.lower() != ".py":
        raise ValidationError("Выберите один файл с расширением .py.")
    content = upload.read(MAX_SOURCE_BYTES + 1)
    if len(content) > MAX_SOURCE_BYTES:
        raise ValidationError("Максимальный размер .py-файла — 256 КБ.")
    try:
        source = content.decode("utf-8-sig")
        tree = ast.parse(source)
        compile(tree, "<Orbit application validation>", "exec")
    except (UnicodeError, SyntaxError, ValueError, RecursionError) as exc:
        raise ValidationError(
            "Нужен корректный Python-файл в UTF-8 без синтаксических ошибок."
        ) from exc
    declarations = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "APP"
            for target in node.targets
        ):
            declarations.append(node.value)
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "APP"
        ):
            declarations.append(node.value)
    if len(declarations) != 1:
        raise ValidationError(
            "Объявите один словарь APP = {...} на верхнем уровне файла."
        )
    try:
        metadata = ast.literal_eval(declarations[0])
    except (ValueError, TypeError, SyntaxError, RecursionError) as exc:
        raise ValidationError(
            "APP должен быть обычным словарём с литеральными значениями, без вызовов функций."
        ) from exc
    if (
        not isinstance(metadata, dict)
        or type(metadata.get("api_version")) is not int
        or metadata["api_version"] != 1
    ):
        raise ValidationError("В APP укажите api_version: 1.")
    slug = metadata.get("slug", "")
    if (
        not isinstance(slug, str)
        or not re.fullmatch(r"py-[a-z0-9]+(?:-[a-z0-9]+)*", slug)
        or len(slug) > 50
    ):
        raise ValidationError(
            "APP.slug: от 4 до 50 символов, например py-my-app (латиница в нижнем регистре, цифры, дефисы)."
        )
    fields = {}
    for key, default in [
        ("slug", None),
        ("name", None),
        ("description", None),
        ("version", "1.0"),
        ("category", "Python"),
        ("changelog", ""),
        ("screenshot_url", ""),
    ]:
        value = metadata.get(key, default)
        if not isinstance(value, str) or (
            key in ["name", "description"] and not value.strip()
        ):
            raise ValidationError(f"В APP нужно строковое поле {key}.")
        fields[key] = value.strip()
    if len(fields["description"]) > 10000 or len(fields["changelog"]) > 20000:
        raise ValidationError("Слишком длинное описание или журнал изменений.")
    if fields["screenshot_url"]:
        from urllib.parse import urlsplit

        try:
            url = urlsplit(fields["screenshot_url"])
        except ValueError as exc:
            raise ValidationError("Некорректная ссылка на скриншот.") from exc
        if url.scheme != "https" or url.username or url.password:
            raise ValidationError(
                "Скриншот должен быть HTTPS-ссылкой без логина и пароля."
            )
    handlers = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "view"
    ]
    if (
        len(handlers) != 1
        or len(handlers[0].args.posonlyargs + handlers[0].args.args) != 2
        or any(value is None for value in handlers[0].args.kw_defaults)
    ):
        raise ValidationError(
            "Добавьте одну функцию def view(request, app): с двумя позиционными параметрами."
        )
    StoreApp(kind="python", **fields).full_clean(validate_unique=False)
    return source, fields


def install_application(source, metadata, user, *, replace=False, installed=True):
    """Atomic installation without importing/executing source or modifying project files."""
    from django.core.exceptions import PermissionDenied

    if not user.is_active or not user.is_superuser:
        raise PermissionDenied
    with transaction.atomic():
        app = StoreApp.objects.select_for_update().filter(slug=metadata["slug"]).first()
        if app is not None and (not replace or app.kind != "python"):
            raise ValidationError(
                "Такой код уже занят. Для обновления Python-приложения отметьте замену существующего."
            )
        was_existing = app is not None
        app = app or StoreApp(kind="python", slug=metadata["slug"])
        for key, value in metadata.items():
            setattr(app, key, value)
        app.kind, app.listed, app.installed = "python", True, installed
        app.save()
        PythonApplication.objects.update_or_create(
            app=app, defaults={"source": source, "enabled": True, "uploaded_by": user}
        )
        from .security import audit

        audit(
            user,
            "python_app_updated" if was_existing else "python_app_uploaded",
            app.slug + " v" + app.version,
        )
    return app


class AppContext:
    """Small convenience SDK. Trusted Python can still access all Django/OS APIs."""

    def __init__(self, request, app):
        self.request, self.app = request, app
        self.url = reverse("python_app_launch", args=[app.slug])

    def load(self):
        row = PythonAppState.objects.filter(
            app=self.app, owner=self.request.user
        ).first()
        return row.value if row else {}

    def save(self, value):
        try:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode(
                "utf-8"
            )
            normalized = json.loads(encoded)
        except (ValueError, TypeError, RecursionError) as exc:
            raise ValidationError(
                "Данные приложения должны быть JSON-совместимыми."
            ) from exc
        if len(encoded) > MAX_STATE_BYTES:
            raise ValidationError(
                "На одно приложение доступно до 64 КБ данных пользователя."
            )
        from .workspace import check_quota, lock_storage

        with transaction.atomic():
            lock_storage(self.request.user)
            row = (
                PythonAppState.objects.select_for_update()
                .filter(app=self.app, owner=self.request.user)
                .first()
            )
            check_quota(self.request.user, len(encoded) - (row.byte_size if row else 0))
            PythonAppState.objects.update_or_create(
                app=self.app,
                owner=self.request.user,
                defaults={"value": normalized, "byte_size": len(encoded)},
            )

    def csrf_input(self):
        return format_html(
            '<input type="hidden" name="csrfmiddlewaretoken" value="{}">',
            get_token(self.request),
        )

    def page(self, title, body):
        """Body is trusted application HTML: escape user content with format_html."""
        from .models import Preference

        pref = Preference.objects.filter(owner=self.request.user).first()
        return render(
            self.request,
            "desktop/python_page.html",
            {
                "title": title,
                "body": body,
                "application": self.app,
                "mode": pref.theme_mode if pref else "light",
            },
        )


@login_required
@require_http_methods(["GET", "POST"])
@never_cache
@xframe_options_sameorigin
def launch(request, slug):
    if not settings.ORBIT_PYTHON_APPS_ENABLED:
        raise Http404("Python-приложения отключены владельцем сервера.")
    plugin = get_object_or_404(
        PythonApplication.objects.select_related("app"),
        app__slug=slug,
        app__listed=True,
        enabled=True,
        app__kind="python",
    )
    from .workspace import app_is_installed

    if not app_is_installed(request.user, slug):
        raise Http404("Сначала установите приложение в личном магазине.")
    # No lru_cache, sys.path edits or startup imports: updates and disable take effect
    # on the next request, and module globals are not shared between users.
    try:
        module = types.ModuleType("orbit_uploaded_" + str(plugin.pk))
        code = compile(plugin.source, f"<Orbit application {slug}>", "exec")
        exec(code, module.__dict__)
        view = getattr(module, "view", None)
        if not callable(view):
            raise TypeError("Application view must be callable")
        response = view(request, AppContext(request, plugin.app))
        if not isinstance(response, HttpResponseBase):
            raise TypeError("Application view must return a Django HTTP response")
        return response
    except ValidationError as exc:
        response = AppContext(request, plugin.app).page(
            "Не удалось сохранить",
            format_html(
                "<h1>Не удалось сохранить</h1><p>{}</p>", " ".join(exc.messages)
            ),
        )
        response.status_code = 400
        return response
    except Exception:
        logger.exception("Python application %s failed", slug)
        return render(
            request,
            "desktop/auth_message.html",
            {
                "title": "Ошибка Python-приложения",
                "message": "Приложение не смогло обработать запрос. Администратор может обновить или отключить его в магазине. Подробности записаны в журнал сервера.",
            },
            status=503,
        )
