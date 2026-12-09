"""
Remove the e-mail verification step.

The "email_verified" column was only used to block login until the link in
the verification e-mail was opened. Login is now a single step (e-mail and
password), so the column is dropped. No other user data is touched: every
existing account keeps its e-mail, name, password hash, role and history,
and accounts that had not opened the link yet can now log in.

Undoing this migration adds the column back with every account marked as
verified, so nobody is locked out.
"""
from django.db import migrations


def mark_everyone_verified(apps, schema_editor):
    # Only runs when the migration is undone (after the column is back).
    apps.get_model("accounts", "User").objects.update(email_verified=True)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0004_user_profile_role_users_table")]

    operations = [
        migrations.RunPython(migrations.RunPython.noop, mark_everyone_verified),
        migrations.RemoveField(model_name="user", name="email_verified"),
    ]
