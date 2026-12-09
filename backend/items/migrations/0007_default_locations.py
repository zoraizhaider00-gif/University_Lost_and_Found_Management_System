"""
Adds a starter list of campus locations, so the Report Lost and Report Found
forms work as soon as the project is installed (like the categories in 0004).

They are added only when the locations table is empty: a database where an
administrator has already entered locations is not touched. Administrators can
rename, add or delete locations at any time in the admin panel
(Items > Locations); the forms load the list from MySQL every time they open.
"""
from django.db import migrations

DEFAULT_LOCATIONS = [
    "Main Library",
    "Cafeteria",
    "Main Gate",
    "Auditorium",
    "Mosque",
    "Sports Complex",
    "Parking Area",
    "Other",
]


def add_locations(apps, schema_editor):
    Location = apps.get_model("items", "Location")
    if Location.objects.exists():
        return
    Location.objects.bulk_create(Location(name=name) for name in DEFAULT_LOCATIONS)


class Migration(migrations.Migration):
    dependencies = [
        ("items", "0006_views_sql_security_invoker"),
    ]

    operations = [
        # Going back does not delete them: reports may already use them.
        migrations.RunPython(add_locations, migrations.RunPython.noop),
    ]
