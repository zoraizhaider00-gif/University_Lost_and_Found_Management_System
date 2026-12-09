"""
Re-create the views "lost_items" and "found_items" with SQL SECURITY INVOKER (MySQL only).

By default a MySQL view runs with the rights of the account that created it (its
"definer"). After a backup is restored on another computer, or under another
database name, that account may not exist or may have no rights there, and the
views stop working. With SQL SECURITY INVOKER a view simply uses the rights of
whoever reads it, so restored backups keep working.

SQLite has no such option, so nothing changes there.
"""
from importlib import import_module

from django.db import migrations

# The same SELECT statements as migration 0005 (a module name that starts with a digit
# cannot be imported with a normal "import" line).
VIEWS = import_module("items.migrations.0005_lost_found_views").VIEWS


def make_invoker_views(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for name, select in VIEWS.items():
        schema_editor.execute(f"CREATE OR REPLACE SQL SECURITY INVOKER VIEW {name} AS {select}")


def make_definer_views(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for name, select in VIEWS.items():
        schema_editor.execute(f"CREATE OR REPLACE VIEW {name} AS {select}")


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("items", "0005_lost_found_views"),
    ]

    operations = [
        migrations.RunPython(make_invoker_views, make_definer_views),
    ]
