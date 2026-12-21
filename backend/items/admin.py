from functools import partial

from django.contrib import admin, messages
from django.db import transaction
from django.utils.html import format_html

from audit.admin import LoggedModelAdmin

from .found_email import FoundActionRefused, mark_found, retry_found_email, send_found_email
from .matching import notify_matches
from .models import Category, FoundEmail, Item, ItemPhoto, Location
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

    list_display = (
        "id", "item_type", "title", "category", "location", "date", "status", "found_email_status", "reporter", "created_at",
    )
    list_select_related = ("category", "location", "reporter", "found_email")
    list_filter = ("status", "item_type", "category", "location", "created_at")
    search_fields = ("title", "description", "reporter__email", "reporter__full_name")
    raw_id_fields = ("reporter",)
    readonly_fields = ("created_at", "updated_at")
    # No date_hierarchy: on MySQL it needs the time-zone tables, which a normal
    # Windows installation does not have. The "created at" filter works everywhere.
    inlines = [ItemPhotoInline]
    actions = ["approve_reports", "unlist_reports", "close_reports", "mark_reports_found", "retry_found_emails"]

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

    @admin.action(description="Mark selected lost reports as found (e-mails the reporter)")
    def mark_reports_found(self, request, queryset):
        found = failed = 0
        for item in queryset.filter(item_type=Item.LOST, status=Item.LISTED):
            try:
                record = mark_found(request.user, item.pk)
            except FoundActionRefused:  # changed by someone else meanwhile
                continue
            found += 1
            failed += record.status != FoundEmail.SENT
        self.message_user(request, f"{found} report(s) marked as found.", messages.SUCCESS)
        if failed:
            self.message_user(
                request, f"{failed} e-mail(s) could not be sent. Use \"Retry found e-mail\" later.", messages.WARNING
            )

    @admin.action(description="Retry found e-mail of selected reports")
    def retry_found_emails(self, request, queryset):
        sent = 0
        for item in queryset.filter(status=Item.MARKED_FOUND):
            try:
                sent += retry_found_email(request.user, item.pk).status == FoundEmail.SENT
            except FoundActionRefused:  # already sent
                continue
        self.message_user(request, f"{sent} e-mail(s) sent.", messages.SUCCESS if sent else messages.WARNING)

    @admin.display(description="Found e-mail")
    def found_email_status(self, item):
        record = getattr(item, "found_email", None)
        return record.get_status_display() if record else "-"

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.item_type == Item.LOST and obj.status == Item.MARKED_FOUND and change and "status" in form.changed_data:
            # Choosing "Found" in the edit form works like the Mark as Found button:
            # the e-mail row is made now and the e-mail goes once the change is saved.
            record, _ = FoundEmail.objects.get_or_create(item=obj)
            transaction.on_commit(partial(send_found_email, record.pk))
        # Setting a found report's status to Listed in the edit form approves it
        # too, so the owner of a matching lost report is told just like with the
        # Approve action. Saving it again without changing the status does nothing.
        if obj.item_type == Item.FOUND and obj.status == Item.LISTED and (not change or "status" in form.changed_data):
            transaction.on_commit(partial(notify_matches, obj.pk))
