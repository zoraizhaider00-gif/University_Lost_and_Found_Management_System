from django.contrib import admin, messages
from django.utils.html import format_html

from audit.admin import LoggedModelAdmin

from .models import Category, Item, ItemPhoto, Location
from .moderation import moderate


@admin.register(Category)
class CategoryAdmin(LoggedModelAdmin):
    list_display = ("name", "created_at", "updated_at")
    search_fields = ("name",)


@admin.register(Location)
class LocationAdmin(LoggedModelAdmin):
    list_display = ("name", "created_at", "updated_at")
    search_fields = ("name",)


class ItemPhotoInline(admin.TabularInline):
    model = ItemPhoto
    extra = 0
    readonly_fields = ("preview", "uploaded_at")

    @admin.display(description="Preview")
    def preview(self, photo):
        if not photo.image:
            return "-"
        return format_html('<img src="{}" style="max-height:120px;border-radius:6px">', photo.image.url)


@admin.register(Item)
class ItemAdmin(LoggedModelAdmin):
    """
    Moderate lost and found reports.

    New reports start as "pending". Approve them to make them searchable.
    An incorrect or inappropriate report can be unlisted (hidden from the search
    again) or closed. A report that has claims cannot be deleted (close it instead).
    Every action is written to the admin activity log and the reporter is notified.
    """

    list_display = ("id", "item_type", "title", "category", "location", "date", "status", "reporter", "created_at")
    list_filter = ("status", "item_type", "category", "location", "created_at")
    search_fields = ("title", "description", "reporter__email", "reporter__full_name")
    raw_id_fields = ("reporter",)
    readonly_fields = ("created_at", "updated_at")
    # No date_hierarchy: on MySQL it needs the time-zone tables, which a normal
    # Windows installation does not have. The "created at" filter works everywhere.
    inlines = [ItemPhotoInline]
    actions = ["approve_reports", "unlist_reports", "close_reports"]

    @admin.action(description="Approve selected reports (make them listed)")
    def approve_reports(self, request, queryset):
        updated = self._moderate(request, queryset, "approve")
        self.message_user(request, f"{updated} report(s) approved.", messages.SUCCESS)

    @admin.action(description="Unlist selected reports (hide them from the search)")
    def unlist_reports(self, request, queryset):
        updated = self._moderate(request, queryset, "unlist")
        self.message_user(request, f"{updated} report(s) hidden from the search.", messages.SUCCESS)

    @admin.action(description="Close selected reports")
    def close_reports(self, request, queryset):
        updated = self._moderate(request, queryset, "close")
        self.message_user(request, f"{updated} report(s) closed.", messages.SUCCESS)

    def _moderate(self, request, queryset, name):
        return moderate(request.user, queryset, name)
