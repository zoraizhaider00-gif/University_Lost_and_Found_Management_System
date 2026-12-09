"""
Claims, item returns and notifications.

* Claims: new statuses (under_review, completed), admin remarks, updated_at,
  protected foreign keys, an index and CHECK constraints.
* New table "item_returns": one row per item given back to its owner.
* Notifications become real in-app notifications: type, related item / claim,
  read / unread, and whether the e-mail was sent. The old "subject" column is
  renamed to "title", so every existing row keeps its text.

Existing data is converted, never deleted:
  * every claim that was approved before this upgrade meant "the item was
    returned", so it gets a completed return record and the status "completed";
  * every existing notification was an e-mail that was sent, so email_sent = True.
"""
import django.db.models.deletion
import items.uploads
from django.conf import settings
from django.db import migrations, models


def classify_old_notifications(apps, schema_editor):
    Notification = apps.get_model("claims", "Notification")
    Notification.objects.update(email_sent=True)
    Notification.objects.filter(title="Your claim has been approved").update(
        notification_type="claim_approved"
    )
    Notification.objects.filter(title="Your claim was not approved").update(
        notification_type="claim_rejected"
    )


def fill_review_times(apps, schema_editor):
    """A decided claim must have a decision time (needed by a constraint below)."""
    Claim = apps.get_model("claims", "Claim")
    for claim in Claim.objects.filter(status__in=["approved", "rejected"], reviewed_at__isnull=True):
        claim.reviewed_at = claim.created_at
        claim.save(update_fields=["reviewed_at"])


def make_return_records(apps, schema_editor):
    Claim = apps.get_model("claims", "Claim")
    ItemReturn = apps.get_model("claims", "ItemReturn")
    for claim in Claim.objects.filter(status="approved"):
        if not ItemReturn.objects.filter(item_id=claim.item_id).exists():
            ItemReturn.objects.create(
                claim=claim,
                item_id=claim.item_id,
                claimant_id=claim.claimant_id,
                verified_by_id=claim.reviewed_by_id,
                status="completed",
                return_date=claim.reviewed_at,
                remarks="Created automatically from a claim approved before return records existed.",
            )
        claim.status = "completed"
        claim.save(update_fields=["status"])


class Migration(migrations.Migration):
    dependencies = [
        ("claims", "0002_alter_claim_proof_photo"),
        ("items", "0003_items_schema_upgrade"),
        ("accounts", "0004_user_profile_role_users_table"),
    ]

    operations = [
        # --- notifications -----------------------------------------------------------
        migrations.RenameField(model_name="notification", old_name="subject", new_name="title"),
        migrations.AddField(
            model_name="notification",
            name="notification_type",
            field=models.CharField(
                choices=[
                    ("claim_submitted", "Claim submitted"),
                    ("claim_under_review", "Claim under review"),
                    ("claim_approved", "Claim approved"),
                    ("claim_rejected", "Claim rejected"),
                    ("item_status", "Item status update"),
                    ("item_returned", "Item returned"),
                    ("account", "Account"),
                ],
                default="account",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="notification",
            name="item",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="notifications",
                to="items.item",
            ),
        ),
        migrations.AddField(
            model_name="notification",
            name="claim",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="notifications",
                to="claims.claim",
            ),
        ),
        migrations.AddField(
            model_name="notification",
            name="is_read",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="notification",
            name="read_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="notification",
            name="email_sent",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(classify_old_notifications, migrations.RunPython.noop),
        migrations.AddIndex(
            model_name="notification",
            index=models.Index(fields=["user", "is_read", "-created_at"], name="notifications_user_idx"),
        ),
        # --- claims --------------------------------------------------------------------
        migrations.AddField(
            model_name="claim",
            name="admin_remarks",
            field=models.TextField(blank=True, help_text="Note from the admin, shown to the claimant."),
        ),
        migrations.AddField(
            model_name="claim",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AlterField(
            model_name="claim",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "Pending"),
                    ("under_review", "Under review"),
                    ("approved", "Approved"),
                    ("rejected", "Rejected"),
                    ("completed", "Completed"),
                ],
                default="pending",
                max_length=12,
            ),
        ),
        migrations.AlterField(
            model_name="claim",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, verbose_name="submitted at"),
        ),
        migrations.AlterField(
            model_name="claim",
            name="item",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, related_name="claims", to="items.item"
            ),
        ),
        migrations.AlterField(
            model_name="claim",
            name="claimant",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="claims",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="claim",
            name="proof_photo",
            field=models.ImageField(max_length=255, upload_to=items.uploads.claim_photo_path),
        ),
        migrations.RunPython(fill_review_times, migrations.RunPython.noop),
        # --- item returns ----------------------------------------------------------------
        migrations.CreateModel(
            name="ItemReturn",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "status",
                    models.CharField(
                        choices=[("pending", "Awaiting hand-over"), ("completed", "Returned")],
                        default="pending",
                        max_length=10,
                    ),
                ),
                (
                    "return_date",
                    models.DateTimeField(blank=True, help_text="When the item was handed over.", null=True),
                ),
                ("remarks", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "claim",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="return_record",
                        to="claims.claim",
                    ),
                ),
                (
                    "item",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="return_record",
                        to="items.item",
                    ),
                ),
                (
                    "claimant",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="item_returns",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "verified_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="verified_returns",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "item_returns",
                "ordering": ["-created_at", "-id"],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["pending", "completed"])),
                        name="item_returns_status_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status", "pending")) | models.Q(("return_date__isnull", False)),
                        name="item_returns_completed_has_date",
                    ),
                ],
            },
        ),
        migrations.RunPython(make_return_records, migrations.RunPython.noop),
        # --- claim indexes and constraints (after the data is converted) ------------------
        migrations.AddIndex(
            model_name="claim",
            index=models.Index(fields=["status", "-created_at"], name="claims_status_idx"),
        ),
        migrations.AddConstraint(
            model_name="claim",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("status__in", ["pending", "under_review", "approved", "rejected", "completed"])
                ),
                name="claims_status_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="claim",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["pending", "under_review"]))
                | models.Q(("reviewed_at__isnull", False)),
                name="claims_decided_has_review_time",
            ),
        ),
        # --- clear table names ------------------------------------------------------------
        migrations.AlterModelTable(name="claim", table="claims"),
        migrations.AlterModelTable(name="notification", table="notifications"),
    ]
