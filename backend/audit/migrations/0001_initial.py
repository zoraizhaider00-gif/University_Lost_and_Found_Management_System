import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AdminActivityLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("admin_email", models.EmailField(blank=True, max_length=254)),
                (
                    "action",
                    models.CharField(
                        choices=[
                            ("report_approved", "Report approved"),
                            ("report_unlisted", "Report unlisted"),
                            ("report_closed", "Report closed"),
                            ("claim_under_review", "Claim put under review"),
                            ("claim_approved", "Claim approved"),
                            ("claim_rejected", "Claim rejected"),
                            ("return_completed", "Item handed over"),
                            ("record_created", "Record created"),
                            ("record_changed", "Record changed"),
                            ("record_deleted", "Record deleted"),
                        ],
                        max_length=30,
                    ),
                ),
                ("description", models.TextField()),
                ("target_type", models.CharField(blank=True, max_length=30)),
                ("target_id", models.PositiveBigIntegerField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "admin",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="admin_activity",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "db_table": "admin_activity_logs",
                "ordering": ["-created_at", "-id"],
                "indexes": [
                    models.Index(fields=["target_type", "target_id"], name="admin_logs_target_idx"),
                    models.Index(fields=["action", "-created_at"], name="admin_logs_action_idx"),
                    models.Index(fields=["-created_at"], name="admin_logs_created_idx"),
                ],
            },
        ),
    ]
