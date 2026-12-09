from django.db import migrations, models


def mark_existing_users_as_verified(apps, schema_editor):
    """
    Accounts that exist before this change registered without a verification
    link. They are treated as verified, so nobody is locked out after updating.
    """
    User = apps.get_model("accounts", "User")
    User.objects.all().update(email_verified=True)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='email_verified',
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(mark_existing_users_as_verified, migrations.RunPython.noop),
    ]
