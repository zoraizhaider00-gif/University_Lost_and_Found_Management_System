from django.conf import settings
from django.db import models


class AdminActivityLog(models.Model):
    """
    One important action of an administrator (table "admin_activity_logs").

    Rows are only ever added, never changed, so the log shows who did what and
    when. If an admin account is deleted the rows stay: "admin" becomes empty
    and "admin_email" still names the person.

    "target_type" + "target_id" point to the record the action was about,
    for example ("claim", 12) or ("item", 40).
    """

    REPORT_APPROVED = "report_approved"
    REPORT_UNLISTED = "report_unlisted"
    REPORT_CLOSED = "report_closed"
    REPORT_FOUND = "report_found"
    CLAIM_UNDER_REVIEW = "claim_under_review"
    CLAIM_APPROVED = "claim_approved"
    CLAIM_REJECTED = "claim_rejected"
    RETURN_COMPLETED = "return_completed"
    RECORD_CREATED = "record_created"
    RECORD_CHANGED = "record_changed"
    RECORD_DELETED = "record_deleted"
    ACTION_CHOICES = [
        (REPORT_APPROVED, "Report approved"),
        (REPORT_UNLISTED, "Report unlisted"),
        (REPORT_CLOSED, "Report closed"),
        (REPORT_FOUND, "Report marked as found"),
        (CLAIM_UNDER_REVIEW, "Claim put under review"),
        (CLAIM_APPROVED, "Claim approved"),
        (CLAIM_REJECTED, "Claim rejected"),
        (RETURN_COMPLETED, "Item handed over"),
        (RECORD_CREATED, "Record created"),
        (RECORD_CHANGED, "Record changed"),
        (RECORD_DELETED, "Record deleted"),
    ]

    admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="admin_activity",
    )
    admin_email = models.EmailField(blank=True)
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    description = models.TextField()
    target_type = models.CharField(max_length=30, blank=True)
    target_id = models.PositiveBigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "admin_activity_logs"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["target_type", "target_id"], name="admin_logs_target_idx"),
            models.Index(fields=["action", "-created_at"], name="admin_logs_action_idx"),
            models.Index(fields=["-created_at"], name="admin_logs_created_idx"),
        ]

    def __str__(self):
        return f"{self.get_action_display()} by {self.admin_email or 'unknown'}"


def log_admin_action(admin, action, description, target=None):
    """Save one row in the activity log. `target` is the model instance the action was about."""
    target_type, target_id = "", None
    if target is not None:
        target_type = target._meta.model_name
        target_id = target.pk
    return AdminActivityLog.objects.create(
        admin=admin if getattr(admin, "pk", None) else None,
        admin_email=getattr(admin, "email", "") or "",
        action=action,
        description=description,
        target_type=target_type,
        target_id=target_id,
    )
