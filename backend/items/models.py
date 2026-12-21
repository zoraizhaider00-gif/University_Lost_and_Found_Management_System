from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from .uploads import item_photo_path


class Category(models.Model):
    """A kind of item, for example "Electronics" or "Keys". Managed by the admins (table "categories")."""

    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "categories"
        ordering = ["name"]
        verbose_name_plural = "categories"
        constraints = [
            # "Keys" and "keys" would be the same category.
            models.UniqueConstraint(Lower("name"), name="categories_name_ci_unique"),
        ]

    def __str__(self):
        return self.name


class Location(models.Model):
    """A place on campus, for example "Main Library". Managed by the admins (table "locations")."""

    name = models.CharField(max_length=150, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "locations"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="locations_name_ci_unique"),
        ]

    def __str__(self):
        return self.name


class Item(models.Model):
    """
    One lost report or one found report (table "items").

    Lost and found reports have exactly the same columns, so they share one
    table and "item_type" says which kind a row is. The MySQL views
    "lost_items" and "found_items" show each kind on its own.
    """

    LOST = "lost"
    FOUND = "found"
    TYPE_CHOICES = [(LOST, "Lost"), (FOUND, "Found")]

    PENDING = "pending"  # waiting for the admin to review it
    LISTED = "listed"  # approved by the admin, visible in search
    CLOSED = "closed"  # item has been returned (or closed by the admin)
    # A lost report whose item was handed in at the Administration Office.
    # The admin sets it with "Mark as Found" (see found_email.py).
    MARKED_FOUND = "found"
    STATUS_CHOICES = [(PENDING, "Pending"), (LISTED, "Listed"), (CLOSED, "Closed"), (MARKED_FOUND, "Found")]

    # PROTECT: a user who still has reports cannot be deleted by mistake
    # (disable the account instead), so the history is kept.
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="items"
    )
    item_type = models.CharField(max_length=5, choices=TYPE_CHOICES)
    title = models.CharField(
        "item name", max_length=120, blank=True, help_text="Short name, for example 'Black leather wallet'."
    )
    # PROTECT: a category or location that is still used cannot be deleted by mistake.
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="items")
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name="items")
    date = models.DateField(help_text="The date the item was lost or found.")
    description = models.TextField()
    # Private details (serial number, contents, marks). Only the reporter and the
    # admins can see them, so they can be used to check a claim.
    identifying_features = models.TextField("additional identifying information", blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "items"
        ordering = ["-created_at", "-id"]
        indexes = [
            # The search: listed items of one kind, newest first.
            models.Index(fields=["status", "item_type", "-created_at"], name="items_search_idx"),
            models.Index(fields=["date"], name="items_date_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(item_type__in=["lost", "found"]), name="items_item_type_valid"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "listed", "closed", "found"]), name="items_status_valid"
            ),
        ]

    def __str__(self):
        name = self.title or self.category
        return f"{self.get_item_type_display()} #{self.pk} - {name}"


class FoundEmail(models.Model):
    """
    The "Your Lost Item Has Been Found" e-mail of one lost report (table
    "found_item_emails"), made when an admin clicks "Mark as Found".

    It is kept apart from the report's status on purpose: the report stays
    "found" even when the e-mail could not be sent, and the admin can send it
    again with "Retry Email". One report has at most one row (OneToOne), so
    the e-mail can never be queued twice. The address is not stored: it is
    read from the reporter's account each time the e-mail is sent.
    """

    PENDING = "pending"  # not sent yet
    SENT = "sent"  # accepted by the mail server
    FAILED = "failed"  # the last try did not work
    STATUS_CHOICES = [(PENDING, "Pending"), (SENT, "Sent"), (FAILED, "Failed")]

    item = models.OneToOneField(Item, on_delete=models.CASCADE, related_name="found_email")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    attempts = models.PositiveIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "found_item_emails"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "sent", "failed"]), name="found_item_emails_status_valid"
            ),
        ]

    def __str__(self):
        return f"Found e-mail for item #{self.item_id} ({self.status})"


class ItemPhoto(models.Model):
    """One photo of an item. An item can have several photos (table "item_photos")."""

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=item_photo_path, max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "item_photos"

    def __str__(self):
        return f"Photo {self.pk} of item #{self.item_id}"
