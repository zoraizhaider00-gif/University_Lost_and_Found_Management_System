"""
Adds the standard categories. A category that already exists (in any
spelling, for example "keys") is not added again, and nothing is deleted.
"""
from django.db import migrations

DEFAULT_CATEGORIES = [
    "Electronics",
    "Bags",
    "Documents",
    "Books",
    "Accessories",
    "Clothing",
    "Keys",
    "Other",
]


def add_categories(apps, schema_editor):
    Category = apps.get_model("items", "Category")
    for name in DEFAULT_CATEGORIES:
        if not Category.objects.filter(name__iexact=name).exists():
            Category.objects.create(name=name)


class Migration(migrations.Migration):
    dependencies = [
        ("items", "0003_items_schema_upgrade"),
    ]

    operations = [
        # Going back does not delete them: reports may already use them.
        migrations.RunPython(add_categories, migrations.RunPython.noop),
    ]
