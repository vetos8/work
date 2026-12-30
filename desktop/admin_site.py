from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_http_methods

from .forms import (
    NewsForm,
    SystemSettingsForm,
    StoreAppForm,
    PythonAppUploadForm,
    PythonAppActionForm,
)
from .security import audit
from .models import (
    News,
    Plugin,
    Preference,
    StoreApp,
    PythonApplication,
    SystemConfig,
    Theme,
)


class OrbitAdminSite(admin.AdminSite):
    site_header = "Orbit OS · Управление"
    site_title = "Orbit OS Admin"
    index_title = "Центр управления"
    enable_nav_sidebar = False

    sections = [
        (
            "settings",
            "Настройки",
            "Основные параметры, доступ и регистрация",
            "settings",
            "desktop.change_systemconfig",
        ),
        (
            "plugins",
            "Плагины",
            "Расширяйте возможности своего пространства",
            "puzzle",
            "desktop.change_plugin",
        ),
        (
            "themes",
            "Темы",
            "Цвета и настроение вашего рабочего стола",
            "palette",
            "desktop.change_theme",
        ),
        (
            "news",
            "Новости",
            "Публикации, обновления и важные объявления",
            "news",
            "desktop.view_news",
        ),
        (
            "store",
            "Магазин приложений",
            "Новые инструменты для больших идей",
            "store",
            "desktop.change_storeapp",
        ),
    ]

    @method_decorator(require_http_methods(["GET", "POST"]))
    def backups_view(self, request):
        self._permission(request, "desktop.backup_system")
        if request.method == "POST":
            from .backups import make_backup
            from .security import audit
            from django.http import FileResponse
            from django.core.management.base import CommandError

            try:
                file = make_backup()
            except CommandError as exc:
                messages.error(request, str(exc))
                return redirect("admin:orbit_backups")
            audit(request.user, "backup_created", "SQLite и media")
            return FileResponse(
                file,
                as_attachment=True,
                filename="orbit-backup.zip",
                content_type="application/zip",
            )
        return self._render(request, "backups", "backups", title="Резервные копии")

    @method_decorator(require_http_methods(["GET", "POST"]))
    def store_edit(self, request, pk=None):
        self._permission(
            request, "desktop.change_storeapp" if pk else "desktop.add_storeapp"
        )
        app = get_object_or_404(StoreApp, pk=pk) if pk else None
        if app and app.kind == "python" and not request.user.is_superuser:
            raise PermissionDenied
        form = StoreAppForm(
            request.POST if request.method == "POST" else None, instance=app
        )
        if request.method == "POST" and form.is_valid():
            app = form.save()
            from .security import audit

            audit(request.user, "store_app_saved", app.name)
            messages.success(request, "Карточка приложения сохранена.")
            return redirect("admin:orbit_store")
        return self._render(
            request,
            "store_edit",
            "store",
            title="Редактирование приложения" if pk else "Новое приложение",
            form=form,
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def python_upload(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        from django.conf import settings
        from django.core.exceptions import ValidationError
        from .python_apps import install_application
        from django.db import IntegrityError, OperationalError

        form = PythonAppUploadForm(
            request.POST if request.method == "POST" else None,
            request.FILES if request.method == "POST" else None,
            user=request.user,
        )
        if request.method == "POST" and form.is_valid():
            if not settings.ORBIT_PYTHON_APPS_ENABLED:
                form.add_error(
                    None,
                    "Python-приложения отключены переменной ORBIT_PYTHON_APPS_ENABLED на сервере.",
                )
            else:
                try:
                    app = install_application(
                        form.application_source,
                        form.application_metadata,
                        request.user,
                        replace=form.cleaned_data["replace_existing"],
                        installed=form.cleaned_data["installed"],
                    )
                    messages.success(
                        request,
                        f"Python-приложение «{app.name}» установлено. Код выполнится при первом открытии приложения, не во время загрузки.",
                    )
                    return redirect("admin:orbit_store")
                except ValidationError as exc:
                    form.add_error(None, exc)
                except (IntegrityError, OperationalError):
                    form.add_error(
                        None, "Магазин занят другим обновлением. Повторите загрузку."
                    )
        return self._render(
            request,
            "python_upload",
            "store",
            title="Установка Python-приложения",
            form=form,
            python_enabled=settings.ORBIT_PYTHON_APPS_ENABLED,
        )

    @method_decorator(require_http_methods(["POST"]))
    def python_action(self, request, pk):
        if not request.user.is_superuser:
            raise PermissionDenied
        from django.conf import settings
        from django.db import transaction

        form = PythonAppActionForm(request.POST, user=request.user)
        if not form.is_valid():
            messages.error(
                request, "Нужны верный пароль администратора, действие и подтверждение."
            )
            return redirect("admin:orbit_store")
        action = form.cleaned_data["action"]
        if action == "enable" and not settings.ORBIT_PYTHON_APPS_ENABLED:
            messages.error(
                request, "Выполнение Python-приложений отключено владельцем сервера."
            )
            return redirect("admin:orbit_store")
        with transaction.atomic():
            plugin = get_object_or_404(
                PythonApplication.objects.select_for_update().select_related("app"),
                app_id=pk,
                app__kind="python",
            )
            slug = plugin.app.slug
            if action == "delete":
                plugin.app.delete()
                message = (
                    "Исходный код, карточка и персональные данные приложения удалены."
                )
            else:
                plugin.enabled = action == "enable"
                plugin.save(update_fields=["enabled"])
                message = (
                    "Выполнение разрешено."
                    if plugin.enabled
                    else "Выполнение отключено для всех. Исходный код и данные сохранены."
                )
            audit(request.user, "python_app_" + action, slug)
        messages.success(request, message)
        return redirect("admin:orbit_store")

    @method_decorator(require_http_methods(["GET"]))
    def python_source(self, request, pk):
        if not request.user.is_superuser:
            raise PermissionDenied
        from django.http import HttpResponse

        plugin = get_object_or_404(
            PythonApplication.objects.select_related("app"), app_id=pk
        )
        response = HttpResponse(plugin.source, content_type="text/plain; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{plugin.app.slug}.py"'
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @method_decorator(require_http_methods(["GET"]))
    def python_example(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        from pathlib import Path
        from django.conf import settings
        from django.http import HttpResponse

        response = HttpResponse(
            (Path(settings.BASE_DIR) / "examples" / "hello_orbit.py").read_bytes(),
            content_type="text/plain; charset=utf-8",
        )
        response["Content-Disposition"] = 'attachment; filename="hello_orbit.py"'
        response["X-Content-Type-Options"] = "nosniff"
        return response

    def login(self, request, extra_context=None):
        from .security import OrbitLoginView

        return OrbitLoginView.as_view(require_staff=True)(request)

    def get_urls(self):
        return [
            path(
                "store/python/upload/",
                self.admin_view(self.python_upload),
                name="orbit_python_upload",
            ),
            path(
                "store/python/example/",
                self.admin_view(self.python_example),
                name="orbit_python_example",
            ),
            path(
                "store/python/<int:pk>/action/",
                self.admin_view(self.python_action),
                name="orbit_python_action",
            ),
            path(
                "store/python/<int:pk>/source/",
                self.admin_view(self.python_source),
                name="orbit_python_source",
            ),
            path("backups/", self.admin_view(self.backups_view), name="orbit_backups"),
            path(
                "store/new/", self.admin_view(self.store_edit), name="orbit_store_new"
            ),
            path(
                "store/<int:pk>/",
                self.admin_view(self.store_edit),
                name="orbit_store_edit",
            ),
            path(
                "settings/", self.admin_view(self.settings_view), name="orbit_settings"
            ),
            path("plugins/", self.admin_view(self.plugins_view), name="orbit_plugins"),
            path("themes/", self.admin_view(self.themes_view), name="orbit_themes"),
            path("news/", self.admin_view(self.news_view), name="orbit_news"),
            path("news/new/", self.admin_view(self.news_edit), name="orbit_news_new"),
            path(
                "news/<int:pk>/",
                self.admin_view(self.news_edit),
                name="orbit_news_edit",
            ),
            path("store/", self.admin_view(self.store_view), name="orbit_store"),
        ] + super().get_urls()

    def _id(self, request):
        try:
            value = int(request.POST.get("id", "0"))
            return value if 0 < value < 2**63 else 0
        except (ValueError, TypeError):
            return 0

    def _permission(self, request, permission):
        if not request.user.has_perm(permission):
            raise PermissionDenied

    def _context(self, request, current="overview", **kwargs):
        config = SystemConfig.objects.select_related("active_theme").first()
        sections = []
        for slug, title, description, icon, permission in self.sections:
            if request.user.has_perm(permission):
                sections.append(
                    {
                        "slug": slug,
                        "title": title,
                        "description": description,
                        "icon": icon,
                        "url": reverse(f"admin:orbit_{slug}"),
                    }
                )
        return {
            **self.each_context(request),
            "title": "Центр управления",
            "current": current,
            "sections": sections,
            "system_config": config,
            "admin_name": request.user.get_short_name() or request.user.username,
            **kwargs,
        }

    def _render(self, request, template, current, **kwargs):
        return TemplateResponse(
            request,
            f"desktop/admin/{template}.html",
            self._context(request, current, **kwargs),
        )

    def index(self, request, extra_context=None):
        counts = {
            "users": (
                get_user_model().objects.count()
                if request.user.has_perm("auth.view_user")
                else "—"
            ),
            "plugins": (
                Plugin.objects.filter(enabled=True).count()
                if request.user.has_perm("desktop.view_plugin")
                else "—"
            ),
            "apps": (
                StoreApp.objects.filter(installed=True).count()
                if request.user.has_perm("desktop.view_storeapp")
                else "—"
            ),
            "news": (
                News.objects.filter(is_published=True).count()
                if request.user.has_perm("desktop.view_news")
                else "—"
            ),
        }
        recent_news = (
            News.objects.all()[:3] if request.user.has_perm("desktop.view_news") else []
        )
        return self._render(
            request,
            "dashboard",
            "overview",
            counts=counts,
            recent_news=recent_news,
            **(extra_context or {}),
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def settings_view(self, request):
        self._permission(request, "desktop.change_systemconfig")
        config = SystemConfig.objects.first()
        if config is None:
            messages.warning(
                request, "Сначала завершите первоначальную установку системы."
            )
            return redirect("install")
        form = SystemSettingsForm(
            request.POST if request.method == "POST" else None, instance=config
        )
        if request.method == "POST" and form.is_valid():
            form.save()
            audit(request.user, "system_settings_saved")
            messages.success(request, "Настройки сохранены.")
            return redirect("admin:orbit_settings")
        return self._render(
            request, "settings", "settings", title="Настройки", form=form
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def plugins_view(self, request):
        self._permission(request, "desktop.change_plugin")
        if request.method == "POST":
            plugin = get_object_or_404(Plugin, pk=self._id(request))
            action = request.POST.get("action")
            if action not in ["enable", "disable"]:
                return HttpResponseBadRequest("Неизвестное действие")
            plugin.enabled = action == "enable"
            plugin.save(update_fields=["enabled"])
            audit(request.user, "plugin_changed", plugin.name + ": " + action)
            messages.success(
                request,
                f'Плагин «{plugin.name}» {"включён" if plugin.enabled else "выключен"}.',
            )
            return redirect("admin:orbit_plugins")
        return self._render(
            request, "plugins", "plugins", title="Плагины", plugins=Plugin.objects.all()
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def themes_view(self, request):
        self._permission(request, "desktop.change_theme")
        config = SystemConfig.objects.first()
        if request.method == "POST":
            theme = get_object_or_404(Theme, slug=request.POST.get("slug"))
            action = request.POST.get("action")
            if action == "install":
                theme.installed = True
                theme.save(update_fields=["installed"])
                messages.success(
                    request,
                    f"Тема «{theme.name}» установлена и доступна в настройках пользователей.",
                )
            elif action == "activate" and theme.installed and config:
                self._permission(request, "desktop.change_systemconfig")
                config.active_theme = theme
                config.save(update_fields=["active_theme"])
                messages.success(
                    request,
                    f"«{theme.name}» — основная тема для гостей и новых профилей.",
                )
            elif action == "uninstall" and not theme.built_in:
                if (
                    config and config.active_theme_id == theme.pk
                ) or Preference.objects.filter(wallpaper=theme.slug).exists():
                    messages.error(
                        request,
                        "Тема используется. Сначала смените основную тему и выбор пользователей.",
                    )
                else:
                    theme.installed = False
                    theme.save(update_fields=["installed"])
                    messages.success(request, "Тема удалена из установленных.")
            else:
                return HttpResponseBadRequest("Недопустимое действие с темой")
            audit(request.user, "theme_changed", theme.name + ": " + action)
            return redirect("admin:orbit_themes")
        return self._render(
            request, "themes", "themes", title="Темы", themes=Theme.objects.all()
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def store_view(self, request):
        self._permission(request, "desktop.change_storeapp")
        if request.method == "POST":
            app = get_object_or_404(StoreApp, slug=request.POST.get("slug"))
            if app.kind == "python":
                raise PermissionDenied(
                    "Управляйте выполнением Python через защищённую форму приложения."
                )
            action = request.POST.get("action")
            if action not in ["install", "uninstall"]:
                return HttpResponseBadRequest("Неизвестное действие")
            app.installed = action == "install"
            app.save(update_fields=["installed"])
            audit(request.user, "store_default_changed", app.name + ": " + action)
            messages.success(
                request,
                f'«{app.name}» {"установлен и доступен в меню приложений" if app.installed else "удалён из меню приложений"}.',
            )
            return redirect("admin:orbit_store")
        query = request.GET.get("q", "").strip()[:100]
        apps = StoreApp.objects.select_related("python_application").all()
        if query:
            apps = apps.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(category__icontains=query)
            )
        return self._render(
            request,
            "store",
            "store",
            title="Магазин приложений",
            store_apps=apps,
            query=query,
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def news_view(self, request):
        self._permission(request, "desktop.view_news")
        if request.method == "POST":
            post = get_object_or_404(News, pk=self._id(request))
            action = request.POST.get("action")
            if action == "delete":
                self._permission(request, "desktop.delete_news")
                audit(request.user, "news_deleted", post.title)
                post.delete()
                messages.success(request, "Новость удалена.")
            elif action in ["publish", "unpublish"]:
                self._permission(request, "desktop.change_news")
                post.is_published = action == "publish"
                post.save(update_fields=["is_published", "updated_at"])
                audit(request.user, "news_publication", post.title + ": " + action)
                messages.success(request, "Статус публикации обновлён.")
            else:
                return HttpResponseBadRequest("Неизвестное действие")
            return redirect("admin:orbit_news")
        return self._render(
            request, "news", "news", title="Новости", posts=News.objects.all()
        )

    @method_decorator(require_http_methods(["GET", "POST"]))
    def news_edit(self, request, pk=None):
        self._permission(request, "desktop.change_news" if pk else "desktop.add_news")
        post = get_object_or_404(News, pk=pk) if pk else None
        form = NewsForm(
            request.POST if request.method == "POST" else None, instance=post
        )
        if request.method == "POST" and form.is_valid():
            news = form.save()
            audit(request.user, "news_saved", news.title)
            messages.success(request, "Новость сохранена.")
            return redirect("admin:orbit_news")
        return self._render(
            request,
            "news_edit",
            "news",
            title="Редактирование новости" if pk else "Новая новость",
            form=form,
        )


OrbitAdminSite.sections.append(
    (
        "backups",
        "Резервные копии",
        "Архив базы и файлов, инструкции восстановления",
        "shield",
        "desktop.backup_system",
    )
)
site = OrbitAdminSite(name="admin")
