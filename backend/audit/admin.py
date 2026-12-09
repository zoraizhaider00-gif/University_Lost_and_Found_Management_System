from django.contrib import admin

from .models import AdminActivityLog, log_admin_action


class LoggedModelAdmin(admin.ModelAdmin):
    """
    A ModelAdmin that writes every add, change and delete made in the admin
    panel to the admin activity log. Used for categories, locations and users.
    """

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change:
            fields = ", ".join(form.changed_data) or "nothing"
            log_admin_action(
                request.user, AdminActivityLog.RECORD_CHANGED,
                f"Changed {obj._meta.verbose_name} '{obj}' (fields: {fields}).", obj,
            )
        else:
            log_admin_action(
                request.user, AdminActivityLog.RECORD_CREATED,
                f"Created {obj._meta.verbose_name} '{obj}'.", obj,
            )

    def delete_model(self, request, obj):
        self._log_delete(request, obj)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            self._log_delete(request, obj)
        super().delete_queryset(request, queryset)

    def _log_delete(self, request, obj):
        log_admin_action(
            request.user, AdminActivityLog.RECORD_DELETED,
            f"Deleted {obj._meta.verbose_name} '{obj}'.", obj,
        )


@admin.register(AdminActivityLog)
class AdminActivityLogAdmin(admin.ModelAdmin):
    """The activity log is read-only: rows cannot be added, changed or deleted here."""

    list_display = ("created_at", "admin_email", "action", "target_type", "target_id", "description")
    list_filter = ("action", "target_type", "created_at")
    search_fields = ("admin_email", "description")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
