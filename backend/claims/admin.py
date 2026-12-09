from django.contrib import admin, messages
from django.utils.html import format_html

from .models import Claim, ItemReturn, Notification
from .services import ClaimError, approve_claim, complete_return, reject_claim, start_review


class ItemReturnInline(admin.StackedInline):
    model = ItemReturn
    fk_name = "claim"
    extra = 0
    can_delete = False
    fields = ("status", "verified_by", "return_date", "remarks")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Claim)
class ClaimAdmin(admin.ModelAdmin):
    """
    Verify claims. The status can only be changed with the actions below, so
    the item is closed, the return record is made, the activity is logged and
    the e-mails are sent correctly.
    """

    list_display = ("id", "item", "claimant", "status", "created_at", "reviewed_by", "reviewed_at")
    list_filter = ("status", "created_at")
    search_fields = ("claimant__email", "claimant__full_name", "proof")
    raw_id_fields = ("item", "claimant")
    readonly_fields = (
        "status", "created_at", "updated_at", "reviewed_by", "reviewed_at", "proof_preview",
    )
    fields = (
        "item", "claimant", "proof", "proof_photo", "proof_preview", "admin_remarks",
        "status", "created_at", "updated_at", "reviewed_by", "reviewed_at",
    )
    inlines = [ItemReturnInline]
    actions = ["review_claims", "approve_claims", "reject_claims", "complete_returns"]

    @admin.display(description="Proof photo preview")
    def proof_preview(self, claim):
        if not claim.proof_photo:
            return "-"
        return format_html('<img src="{}" style="max-height:220px;border-radius:6px">', claim.proof_photo.url)

    @admin.action(description="Put selected claims under review")
    def review_claims(self, request, queryset):
        self._decide(request, queryset, start_review, "put under review")

    @admin.action(description="Approve selected claims (item is closed, hand-over is recorded)")
    def approve_claims(self, request, queryset):
        self._decide(request, queryset, approve_claim, "approved")

    @admin.action(description="Reject selected claims")
    def reject_claims(self, request, queryset):
        self._decide(request, queryset, reject_claim, "rejected")

    @admin.action(description="Mark selected approved claims as handed over (completed)")
    def complete_returns(self, request, queryset):
        self._decide(request, queryset, complete_return, "completed")

    def _decide(self, request, queryset, decision, word):
        done = 0
        for claim in list(queryset):
            try:
                decision(claim, request.user)
                done += 1
            except ClaimError as exc:
                self.message_user(request, f"Claim #{claim.pk}: {exc}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} claim(s) {word}.", messages.SUCCESS)


@admin.register(ItemReturn)
class ItemReturnAdmin(admin.ModelAdmin):
    """Return records are made by approving a claim. They can be read here, not edited."""

    list_display = ("id", "item", "claimant", "status", "verified_by", "return_date", "created_at")
    list_filter = ("status", "return_date")
    search_fields = ("claimant__email", "claimant__full_name", "remarks")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Every notification shown to users (and whether its e-mail was sent). Read-only."""

    list_display = ("id", "user", "notification_type", "title", "is_read", "email_sent", "created_at")
    list_filter = ("notification_type", "is_read", "email_sent")
    search_fields = ("user__email", "title")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
