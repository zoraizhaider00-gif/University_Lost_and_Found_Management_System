"""
The views "lost_items" and "found_items".

Lost and found reports share the "items" table (they have the same columns).
These two read-only views show each kind as if it were its own table, with
the category, location and reporter names already joined in, for example:

    SELECT * FROM found_items WHERE status = 'listed';
"""
from django.db import migrations

VIEW_SELECT = """
SELECT
    i.id            AS item_id,
    i.reporter_id   AS user_id,
    u.full_name     AS reporter_name,
    u.email         AS reporter_email,
    i.title         AS item_name,
    i.category_id,
    c.name          AS category_name,
    i.description,
    i.location_id,
    l.name          AS location_name,
    i.date          AS {date_column},
    i.identifying_features,
    i.status,
    i.created_at,
    i.updated_at
FROM items i
JOIN categories c ON c.id = i.category_id
JOIN locations  l ON l.id = i.location_id
JOIN users      u ON u.id = i.reporter_id
WHERE i.item_type = '{item_type}'
"""

VIEWS = {
    "lost_items": VIEW_SELECT.format(date_column="lost_date", item_type="lost"),
    "found_items": VIEW_SELECT.format(date_column="found_date", item_type="found"),
}


CREATE_VIEWS = []
for _name, _select in VIEWS.items():
    CREATE_VIEWS += [f"DROP VIEW IF EXISTS {_name}", f"CREATE VIEW {_name} AS {_select}"]
DROP_VIEWS = [f"DROP VIEW IF EXISTS {name}" for name in VIEWS]


class Migration(migrations.Migration):
    dependencies = [
        ("items", "0004_default_categories"),
        ("accounts", "0004_user_profile_role_users_table"),
    ]

    # Plain SQL that MySQL and SQLite both understand.
    operations = [
        migrations.RunSQL(CREATE_VIEWS, DROP_VIEWS),
    ]
