from django.contrib import admin
from .models import SystemConfig, Document, Note, Preference

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'folder', 'updated_at']
    search_fields = ['name', 'content']
    list_filter = ['folder', 'owner']

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ['title', 'owner', 'updated_at']
    search_fields = ['title', 'content']

@admin.register(SystemConfig)
class SystemConfigAdmin(admin.ModelAdmin):
    readonly_fields = ['installed_at']

    def has_add_permission(self, request):
        return not SystemConfig.objects.exists() and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

admin.site.register(Preference)
