"""
Users: optional student ID and phone number, the role column, "updated_at",
and the table is renamed to "users". Existing users keep all their data; the
role of every existing staff account becomes "admin".
"""
import django.core.validators
from django.db import migrations, models


def fill_roles(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(is_staff=True).update(role="admin")
    User.objects.filter(is_staff=False).update(role="user")


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_user_date_joined"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="student_id",
            field=models.CharField(
                blank=True,
                max_length=30,
                null=True,
                unique=True,
                validators=[
                    django.core.validators.RegexValidator(
                        "^[A-Za-z0-9-]{3,30}$",
                        "Use 3 to 30 letters, digits or dashes (for example 70123456 or FA22-BSCS-001).",
                    )
                ],
                verbose_name="student / university ID",
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="phone_number",
            field=models.CharField(
                blank=True,
                max_length=20,
                validators=[
                    django.core.validators.RegexValidator(
                        "^\\+?[0-9][0-9 -]{6,18}[0-9]$",
                        "Enter a phone number with 8 to 20 digits, for example +92 300 1234567.",
                    )
                ],
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[("user", "User"), ("admin", "Administrator")],
                default="user",
                editable=False,
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="user",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.RunPython(fill_roles, migrations.RunPython.noop),
        migrations.AddIndex(
            model_name="user",
            index=models.Index(fields=["role"], name="users_role_idx"),
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=models.Q(("is_staff", True), ("role", "admin"))
                | models.Q(("is_staff", False), ("role", "user")),
                name="users_role_matches_is_staff",
            ),
        ),
        migrations.AlterModelTable(name="user", table="users"),
    ]
