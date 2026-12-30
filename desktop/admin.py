from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import Group
from .admin_site import site
from .forms import SystemSettingsForm
from .models import (
    SystemConfig,
    Document,
    Note,
    Preference,
    Theme,
)


@admin.register(Document, site=site)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "folder", "updated_at"]
    search_fields = ["name", "content"]
    list_filter = ["folder", "owner"]


@admin.register(Note, site=site)
class NoteAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "updated_at"]
    search_fields = ["title", "content"]


@admin.register(SystemConfig, site=site)
class SystemConfigAdmin(admin.ModelAdmin):
    form = SystemSettingsForm
    readonly_fields = ["installed_at"]

    def has_add_permission(self, request):
        return not SystemConfig.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


site.register(Preference)
site.register(get_user_model(), UserAdmin)
site.register(Group, GroupAdmin)


@admin.register(Theme, site=site)
class ThemeAdmin(admin.ModelAdmin):
    list_display = ["name", "installed", "built_in"]
    readonly_fields = ["slug", "installed", "built_in"]

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
