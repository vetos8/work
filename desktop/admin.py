from django.contrib import admin
from django import forms
from django.contrib.auth.forms import UserChangeForm, UserCreationForm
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
    AuditEvent,
)


@admin.register(Document, site=site)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "folder", "updated_at", "deleted_at"]
    search_fields = ["name", "content"]
    list_filter = ["folder", "owner"]


@admin.register(Note, site=site)
class NoteAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "updated_at", "deleted_at"]
    search_fields = ["title", "content"]


@admin.register(SystemConfig, site=site)
class SystemConfigAdmin(admin.ModelAdmin):
    form = SystemSettingsForm
    readonly_fields = ["installed_at"]

    def has_add_permission(self, request):
        return not SystemConfig.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Preference, site=site)
class PreferenceAdmin(admin.ModelAdmin):
    list_display = ["owner", "storage_limit_mb", "upload_limit_mb", "email_verified"]
    fields = ["owner", "display_name", "storage_limit_mb", "upload_limit_mb"]

    def has_add_permission(self, request):
        return False


class OrbitUserChangeForm(UserChangeForm):
    role = forms.ChoiceField(
        label="Роль Orbit",
        choices=[
            ("user", "Пользователь"),
            ("editor", "Редактор новостей"),
            ("admin", "Администратор"),
        ],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].initial = (
            "admin"
            if self.instance.is_superuser
            else "editor" if self.instance.is_staff else "user"
        )


class OrbitUserCreationForm(UserCreationForm):
    role = forms.ChoiceField(
        label="Роль Orbit",
        choices=[
            ("user", "Пользователь"),
            ("editor", "Редактор новостей"),
            ("admin", "Администратор"),
        ],
    )

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "email"]


class PreferenceInline(admin.StackedInline):
    model = Preference
    fk_name = "owner"
    fields = ["display_name", "storage_limit_mb", "upload_limit_mb", "email_verified"]
    readonly_fields = ["email_verified"]
    extra = 0


@admin.register(get_user_model(), site=site)
class OrbitUserAdmin(UserAdmin):
    form = OrbitUserChangeForm
    add_form = OrbitUserCreationForm
    inlines = [PreferenceInline]
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Профиль", {"fields": ("first_name", "last_name", "email")}),
        ("Доступ", {"fields": ("is_active", "role", "groups", "user_permissions")}),
        ("Даты", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "email", "password1", "password2", "role"),
            },
        ),
    )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and (obj is None or obj.pk != request.user.pk)

    def save_model(self, request, obj, form, change):
        previous = (
            get_user_model()
            .objects.filter(pk=obj.pk)
            .values_list("email", flat=True)
            .first()
            if change
            else None
        )
        role = form.cleaned_data.get("role", "user")
        obj.is_staff = role in ["editor", "admin"]
        obj.is_superuser = role == "admin"
        super().save_model(request, obj, form, change)
        pref, _ = Preference.objects.get_or_create(owner=obj)
        if previous is not None and previous != obj.email:
            pref.email_verified = False
            pref.save(update_fields=["email_verified"])
        from .security import audit

        audit(request.user, "user_role_changed", obj.username + ": " + role)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        user = form.instance
        user.groups.remove(
            *Group.objects.filter(name__in=["Пользователь", "Редактор новостей"])
        )
        group = Group.objects.filter(
            name=(
                "Редактор новостей"
                if form.cleaned_data.get("role") == "editor"
                else "Пользователь"
            )
        ).first()
        if group:
            user.groups.add(group)


@admin.register(AuditEvent, site=site)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ["created_at", "actor", "action", "detail"]
    list_filter = ["action", "actor"]
    search_fields = ["detail", "actor__username"]
    readonly_fields = ["created_at", "actor", "action", "detail"]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


site.register(Group, GroupAdmin)


@admin.register(Theme, site=site)
class ThemeAdmin(admin.ModelAdmin):
    list_display = ["name", "installed", "built_in"]
    readonly_fields = ["slug", "installed", "built_in"]

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
