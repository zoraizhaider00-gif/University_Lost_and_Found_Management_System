"""
Items: item name, private identifying details, timestamps, indexes and CHECK
constraints; reporters are protected from deletion; tables get clear names
(categories, locations, items, item_photos). Existing rows keep their data.
"""
import django.db.models.deletion
import django.db.models.functions.text
import django.utils.timezone
import items.uploads
from django.conf import settings
from django.db import migrations, models


def merge_case_duplicates(apps, schema_editor):
    """
    "Keys" and "keys" become one category (and the same for locations), so the
    case-insensitive unique constraint below can be added. The oldest row is
    kept and every report of the other rows is moved to it: no report is lost.
    """
    Item = apps.get_model("items", "Item")
    for model_name, field in (("Category", "category"), ("Location", "location")):
        Model = apps.get_model("items", model_name)
        kept = {}
        for row in Model.objects.order_by("id"):
            key = row.name.strip().lower()
            if key in kept:
                Item.objects.filter(**{field: row}).update(**{field: kept[key]})
                row.delete()
            else:
                kept[key] = row


class Migration(migrations.Migration):
    dependencies = [
        ("items", "0002_alter_itemphoto_image"),
        ("accounts", "0004_user_profile_role_users_table"),
    ]

    operations = [
        # --- timestamps ----------------------------------------------------------
        migrations.AddField(
            model_name="category",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="category",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AddField(
            model_name="location",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="location",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AddField(
            model_name="item",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AddField(
            model_name="itemphoto",
            name="uploaded_at",
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        # --- new item columns -----------------------------------------------------
        migrations.AddField(
            model_name="item",
            name="title",
            field=models.CharField(
                blank=True,
                help_text="Short name, for example 'Black leather wallet'.",
                max_length=120,
                verbose_name="item name",
            ),
        ),
        migrations.AddField(
            model_name="item",
            name="identifying_features",
            field=models.TextField(blank=True, verbose_name="additional identifying information"),
        ),
        # --- safer deletion rules and longer file names ---------------------------
        migrations.AlterField(
            model_name="item",
            name="reporter",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="items",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="itemphoto",
            name="image",
            field=models.ImageField(max_length=255, upload_to=items.uploads.item_photo_path),
        ),
        # --- indexes and constraints ----------------------------------------------
        migrations.AddIndex(
            model_name="item",
            index=models.Index(fields=["status", "item_type", "-created_at"], name="items_search_idx"),
        ),
        migrations.AddIndex(
            model_name="item",
            index=models.Index(fields=["date"], name="items_date_idx"),
        ),
        migrations.AddConstraint(
            model_name="item",
            constraint=models.CheckConstraint(
                condition=models.Q(("item_type__in", ["lost", "found"])), name="items_item_type_valid"
            ),
        ),
        migrations.AddConstraint(
            model_name="item",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["pending", "listed", "closed"])), name="items_status_valid"
            ),
        ),
        migrations.RunPython(merge_case_duplicates, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="category",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("name"), name="categories_name_ci_unique"
            ),
        ),
        migrations.AddConstraint(
            model_name="location",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("name"), name="locations_name_ci_unique"
            ),
        ),
        # --- clear table names ------------------------------------------------------
        migrations.AlterModelTable(name="category", table="categories"),
        migrations.AlterModelTable(name="location", table="locations"),
        migrations.AlterModelTable(name="item", table="items"),
        migrations.AlterModelTable(name="itemphoto", table="item_photos"),
    ]
