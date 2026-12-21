from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from items.uploads import claim_photo_path


class Claim(models.Model):
    """
    A user's request to get a found item back, with proof (table "claims").

    pending       -> sent, nobody has looked at it yet
    under_review  -> an admin is checking the proof
    approved      -> ownership verified; the item is closed and a return record
                     is waiting for the hand-over
    rejected      -> not approved
    completed     -> the item was handed over to the claimant
    """

    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (UNDER_REVIEW, "Under review"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
        (COMPLETED, "Completed"),
    ]
    OPEN_STATUSES = (PENDING, UNDER_REVIEW)  # still waiting for a decision
    DECIDED_STATUSES = (APPROVED, REJECTED, COMPLETED)

    # PROTECT: an item or a user with claims cannot be deleted by mistake,
    # so the history of who claimed what is kept.
    item = models.ForeignKey("items.Item", on_delete=models.PROTECT, related_name="claims")
    claimant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="claims"
    )
    # The ownership proof: a written description and a photo.
    proof = models.TextField(help_text="Written description that proves the item is yours.")
    proof_photo = models.ImageField(upload_to=claim_photo_path, max_length=255)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=PENDING)
    admin_remarks = models.TextField(blank=True, help_text="Note from the admin, shown to the claimant.")
    created_at = models.DateTimeField("submitted at", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    # Which admin decided, and when.
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_claims",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "claims"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at"], name="claims_status_idx")]
        constraints = [
            # A user can claim the same item only once.
            models.UniqueConstraint(
                fields=["item", "claimant"], name="one_claim_per_user_per_item"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=["pending", "under_review", "approved", "rejected", "completed"]
                ),
                name="claims_status_valid",
            ),
            # A decided claim always records when it was decided.
            models.CheckConstraint(
                condition=(
                    models.Q(status__in=["pending", "under_review"])
                    | models.Q(reviewed_at__isnull=False)
                ),
                name="claims_decided_has_review_time",
            ),
        ]

    def __str__(self):
        return f"Claim #{self.pk} on item #{self.item_id} by {self.claimant}"


class ItemReturn(models.Model):
    """
    The record of an item being given back to its owner (table "item_returns").

    It is created when an admin approves a claim (status "pending": waiting for
    the hand-over) and is completed when the item is handed over. Every return
    belongs to exactly one approved claim, and an item can be returned only once.
    The item and claimant columns repeat the claim's values so returns can be
    listed without joins; save() refuses a record where they do not match.
    """

    PENDING = "pending"
    COMPLETED = "completed"
    STATUS_CHOICES = [(PENDING, "Awaiting hand-over"), (COMPLETED, "Returned")]

    claim = models.OneToOneField(Claim, on_delete=models.PROTECT, related_name="return_record")
    item = models.OneToOneField("items.Item", on_delete=models.PROTECT, related_name="return_record")
    claimant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="item_returns"
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_returns",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    return_date = models.DateTimeField(null=True, blank=True, help_text="When the item was handed over.")
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "item_returns"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "completed"]), name="item_returns_status_valid"
            ),
            # A completed return always has its date.
            models.CheckConstraint(
                condition=models.Q(status="pending") | models.Q(return_date__isnull=False),
                name="item_returns_completed_has_date",
            ),
        ]

    def clean(self):
        claim = self.claim
        if claim.status not in (Claim.APPROVED, Claim.COMPLETED):
            raise ValidationError("A return record can only be made for an approved claim.")
        if self.item_id != claim.item_id:
            raise ValidationError("The item must be the item of the claim.")
        if self.claimant_id != claim.claimant_id:
            raise ValidationError("The claimant must be the person who made the claim.")

    def save(self, *args, **kwargs):
        self.clean()  # never store a return that does not match its claim
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Return of item #{self.item_id} to {self.claimant}"


class Notification(models.Model):
    """
    A message for one user (table "notifications").

    It is shown in the website (the bell in the top bar) and some kinds are
    also sent by e-mail; "email_sent" records whether that worked.
    """

    CLAIM_SUBMITTED = "claim_submitted"
    CLAIM_UNDER_REVIEW = "claim_under_review"
    CLAIM_APPROVED = "claim_approved"
    CLAIM_REJECTED = "claim_rejected"
    ITEM_STATUS = "item_status"
    ITEM_RETURNED = "item_returned"
    ITEM_MATCH = "item_match"  # a found item may be the one in your lost report
    ACCOUNT = "account"
    TYPE_CHOICES = [
        (CLAIM_SUBMITTED, "Claim submitted"),
        (CLAIM_UNDER_REVIEW, "Claim under review"),
        (CLAIM_APPROVED, "Claim approved"),
        (CLAIM_REJECTED, "Claim rejected"),
        (ITEM_STATUS, "Item status update"),
        (ITEM_RETURNED, "Item returned"),
        (ITEM_MATCH, "Possible match found"),
        (ACCOUNT, "Account"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=ACCOUNT)
    title = models.CharField(max_length=200)
    message = models.TextField()
    # What the notification is about (empty when it is about the account).
    item = models.ForeignKey(
        "items.Item", null=True, blank=True, on_delete=models.SET_NULL, related_name="notifications"
    )
    claim = models.ForeignKey(
        Claim, null=True, blank=True, on_delete=models.SET_NULL, related_name="notifications"
    )
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    email_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["user", "is_read", "-created_at"], name="notifications_user_idx"),
        ]

    def __str__(self):
        return f"{self.title} -> {self.user}"
