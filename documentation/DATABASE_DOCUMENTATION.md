# The MySQL Database – University Lost and Found Management System

This guide explains and sets up the project's database: **`university_lost_and_found`** on **MySQL 8**. The files it talks about are in the project's **`database/`** folder.

| File (in `database/`) | What it is | Do you need it? |
|---|---|---|
| `setup_database.ps1` | Windows helper: asks for the MySQL root password and a new password for `lostfound_user`, runs `database_setup.sql` with it and writes the database lines into `backend\.env` | Easiest way on Windows |
| `database_setup.sql` | Creates the empty database and the MySQL user `lostfound_user` | **Yes**, run it once (or let `setup_database.ps1` run it) |
| `database_schema.sql` | The complete structure: every table, key, index, rule, the two views, the default categories and the starter locations | No – `python manage.py migrate` builds exactly the same. Use it to study the design or to build the tables without Django |
| `ERD.png`, `ERD.svg` | The Entity Relationship Diagram | For reports and presentations |

---

## Contents

1. [How the database fits in the project](#1-how-the-database-fits-in-the-project)
2. [Install MySQL](#2-install-mysql)
3. [Create the database (step by step)](#3-create-the-database-step-by-step)
4. [Connect Django to MySQL](#4-connect-django-to-mysql)
5. [Create the tables (migrations)](#5-create-the-tables-migrations)
6. [Check that it works](#6-check-that-it-works)
7. [The ERD explained](#7-the-erd-explained)
8. [Every table and column](#8-every-table-and-column)
9. [Keys, indexes and rules](#9-keys-indexes-and-rules)
10. [What happens when something is deleted](#10-what-happens-when-something-is-deleted)
11. [The views lost_items and found_items](#11-the-views-lost_items-and-found_items)
12. [Backup and restore](#12-backup-and-restore)
13. [Moving data from lostfound_db (older versions)](#13-moving-data-from-lostfound_db-older-versions)
14. [Useful SQL queries](#14-useful-sql-queries)
15. [Security](#15-security)
16. [Troubleshooting](#16-troubleshooting)
17. [How this database was tested](#17-how-this-database-was-tested)

---

## 1. How the database fits in the project

```
React website  ──HTTP──>  Django REST API  ──Django ORM──>  MySQL database
(frontend/)               (backend/)                        university_lost_and_found
```

* The **website never talks to MySQL directly**. It calls the Django API, and Django reads and writes the database. The database password exists only in `backend/.env` on the server, never in the website's code.
* The tables are **defined in Python** (`backend/*/models.py`). Django's **migrations** (`backend/*/migrations/`) turn those definitions into MySQL tables. This keeps the code and the database always in step, so the SQL file in this folder was **generated from the real database** that the migrations built, not written by hand.
* Django uses its **ORM** (Object-Relational Mapper): Python code such as `Claim.objects.filter(status="pending")` becomes safe SQL. No hand-written SQL is used in the application.

Design choices in short:

| Choice | Why |
|---|---|
| **InnoDB** for every table | Supports foreign keys and transactions (an approval changes several tables all-or-nothing) |
| **utf8mb4 / utf8mb4_unicode_ci** | Stores every character (Urdu, emoji); comparisons ignore capital letters |
| **One `items` table** for lost *and* found reports, with `item_type` | Both have exactly the same columns, search works across both, and a claim always points to one table. The views `lost_items` and `found_items` show them as two separate "tables" |
| Status values as short text (`pending`, `listed`...) with **CHECK** rules | Readable in any SQL tool, and MySQL refuses any other value |
| **Protected history** (`PROTECT`) | Claims, returns and reports cannot disappear by deleting a user or item by mistake |

---

## 2. Install MySQL

You need **MySQL Server 8.0 or newer** (tested with 8.4 LTS). MariaDB and old XAMPP versions do **not** work with Django 5.2.

### Windows

1. Download **MySQL Installer for Windows** from https://dev.mysql.com/downloads/installer/ (the larger "mysql-installer-community" file; you can skip the Oracle login with *"No thanks, just start my download"*).
2. Run it and choose **Server only** (or **Custom** and add *MySQL Server* and *MySQL Workbench*).
3. Keep the defaults: *Development Computer*, port **3306**, *Use Strong Password Encryption*.
4. Choose a **root password** and write it down. You need it in step 3.
5. Keep *Configure MySQL Server as a Windows Service* ticked, so MySQL starts with Windows (service name `MySQL80` or `MySQL84`).
6. Optional – make the `mysql` command work in any terminal: add `C:\Program Files\MySQL\MySQL Server 8.4\bin` (your version number) to the **Path** (Start → "Edit the system environment variables" → Environment Variables → Path → Edit → New). Open a **new** terminal afterwards.

Without step 6 you can use **MySQL 8.4 Command Line Client** from the Start menu, or **MySQL Workbench**.

### macOS

```bash
brew install mysql
brew services start mysql
mysql_secure_installation      # sets the root password
```

### Ubuntu / Debian Linux

```bash
sudo apt update
sudo apt install mysql-server
sudo systemctl enable --now mysql
sudo mysql                     # on Ubuntu, root logs in through sudo
```

### Check

```powershell
mysql --version
mysql -u root -p -e "SELECT VERSION();"
```

---

## 3. Create the database (step by step)

1. Open `database/database_setup.sql` in an editor (VS Code, Notepad).
2. Replace **every** `CHANGE_ME_TO_A_STRONG_PASSWORD` with a password you choose for the application (for example with *Edit → Replace All*). Use letters, digits and symbols, but avoid quotes `'` and `"`. Save the file.
3. Open a terminal in the **project folder** (the one that contains `database`, `backend` and `frontend`) and run:

```powershell
mysql -u root -p -e "source database/database_setup.sql"
```

   Type your **root** password when asked. (MySQL Workbench instead: *File → Open SQL Script*, choose the file, click the lightning button.)

4. The last lines show:

```
SCHEMA_NAME                 DEFAULT_CHARACTER_SET_NAME  DEFAULT_COLLATION_NAME
university_lost_and_found   utf8mb4                     utf8mb4_unicode_ci
```

What the script did:

* created the database `university_lost_and_found` with utf8mb4;
* created the user **`lostfound_user`**, allowed to connect only from this computer (`localhost` and `127.0.0.1`);
* gave that user rights **only on this database** (and on `test_university_lost_and_found`, the temporary database used by the automated tests).

The script is safe to run again: it creates only what is missing and never deletes anything.

> **Tip:** after running it, you may put `CHANGE_ME_TO_A_STRONG_PASSWORD` back in the file so your password is not left in it, especially before uploading the project to GitHub.

---

## 4. Connect Django to MySQL

Django reads the connection settings from `backend/.env` (create it from `backend/.env.example` if you have not: `copy .env.example .env` in the `backend` folder).

```ini
DB_ENGINE=mysql
DB_NAME=university_lost_and_found
DB_USER=lostfound_user
DB_PASSWORD=the-password-you-put-in-database_setup.sql
DB_HOST=127.0.0.1
DB_PORT=3306
```

`backend/config/settings.py` turns these into Django's `DATABASES` setting:

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.getenv("DB_NAME", "university_lost_and_found"),
        "USER": os.getenv("DB_USER", "lostfound_user"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("DB_PORT", "3306"),
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES', default_storage_engine=INNODB",
        },
        "TEST": {"CHARSET": "utf8mb4", "COLLATION": "utf8mb4_unicode_ci"},
    }
}
```

* `STRICT_TRANS_TABLES` makes MySQL **refuse** wrong data (a text that is too long, a missing value) instead of silently cutting it.
* The Python package that talks to MySQL is **mysqlclient** (in `backend/requirements.txt`).
* `.env` is listed in `.gitignore`, so the password is never uploaded to GitHub.

---

## 5. Create the tables (migrations)

In the `backend` folder, with the virtual environment active:

```powershell
python manage.py migrate
```

You see a list of `Applying ... OK` lines. This creates all tables, indexes, foreign keys, CHECK rules, the two views, and adds the 8 default categories and 8 starter campus locations. Then create the first admin:

```powershell
python manage.py createsuperuser
```

and adjust the campus **locations** in the admin panel (http://127.0.0.1:8000/admin/ → Items → Locations) so they match your campus.

**Migrations in this project**

| App | Migration | What it does |
|---|---|---|
| accounts | 0001–0003 | The user table (0002 added an e-mail verification flag, removed again by 0005), join date |
| accounts | 0004 | Student ID, phone number, role, `updated_at`; renames the table to `users` |
| accounts | 0005 | Removes `email_verified` (the e-mail verification step before login was removed). Every user and all their data are kept; accounts that never opened a verification link can now log in |
| items | 0001–0002 | Categories, locations, items, photos |
| items | 0003 | Item name, private identifying details, timestamps, indexes, CHECK rules; renames tables to `categories`, `locations`, `items`, `item_photos`; merges categories / locations that differ only in capital letters |
| items | 0004 | Adds the 8 default categories (skips any that already exist) |
| items | 0005 | Creates the views `lost_items` and `found_items` |
| items | 0006 | MySQL: makes the views use the reader's rights (`SQL SECURITY INVOKER`), so restored backups keep working |
| claims | 0001–0002 | Claims and notifications |
| claims | 0003 | New claim statuses, admin remarks, the `item_returns` table, notification types and read status; renames tables to `claims` and `notifications`; turns old approved claims into completed claims with a return record |
| audit | 0001 | The `admin_activity_logs` table |

All of them **keep existing data**: an older database is upgraded, not emptied. To see which are applied: `python manage.py showmigrations`.

**When do I use `database_schema.sql` instead?** Only if you want the tables without running Django (for example to explore them in Workbench first). Load it into the empty database:

```powershell
mysql -u root -p university_lost_and_found -e "source database/database_schema.sql"
```

It also records the migrations as applied, so a later `python manage.py migrate` says *No migrations to apply* and does not try to create the tables twice. It never drops tables or deletes rows.

---

## 6. Check that it works

```powershell
python manage.py check                              # "System check identified no issues"
python manage.py showmigrations                     # every line has [X]
python manage.py makemigrations --check --dry-run   # "No changes detected" = models and database match
```

Look inside MySQL:

```powershell
mysql -u lostfound_user -p university_lost_and_found
```

```sql
SHOW FULL TABLES;            -- 19 base tables and 2 views
DESCRIBE claims;             -- the columns of one table
SELECT * FROM categories;    -- the 8 default categories
```

Finally run the automated tests (they use a temporary database and never touch your data):

```powershell
python manage.py test        # ends with: Ran 211 tests ... OK
```

---

## 7. The ERD explained

![ERD](ERD.png)

*(Open `ERD.svg` for a sharp version you can zoom.)*

How to read it:

* Each box is a **table**; each line in it is a **column**. `PK` = primary key, `FK` = foreign key, `UQ` = unique.
* A line connects a foreign key to the table it points to. At the "one" end there is a double bar `||`; at the "many" end a **crow's foot** (three prongs). Two double bars mean **one-to-one**.
* A **solid** line is a required link (the column cannot be empty). A **dashed** line is optional (the column may be `NULL`).
* The red word on each line is the **deletion rule** (section 10).

The relationships in words:

| From | To | Type | Meaning |
|---|---|---|---|
| users | items | 1 : N | A user reports many items (`items.reporter_id`) |
| categories | items | 1 : N | A category has many items |
| locations | items | 1 : N | A location has many items |
| items | item_photos | 1 : N | An item has up to 5 photos |
| items | claims | 1 : N | A found item can be claimed by several users (one claim per user) |
| users | claims | 1 : N | A user submits many claims (`claimant_id`) |
| users | claims | 1 : N, optional | An admin reviews many claims (`reviewed_by_id`) |
| claims | item_returns | 1 : 1 | An approved claim has exactly one return record |
| items | item_returns | 1 : 1 | An item can be returned only once |
| users | item_returns | 1 : N | The owner who received the item (`claimant_id`) and, optional, the admin who handed it over (`verified_by_id`) |
| users | notifications | 1 : N | A user receives many notifications |
| items / claims | notifications | 1 : N, optional | A notification may be about an item and / or a claim |
| users | admin_activity_logs | 1 : N, optional | An admin performs many logged actions |

Not shown: Django's own tables (`django_migrations`, `django_session`, `django_content_type`, `django_admin_log`, `auth_permission`, `auth_group`, `auth_group_permissions`, `users_groups`, `users_user_permissions`) and `authtoken_token` (one login token per user).

---

## 8. Every table and column

Types: `BIGINT` = whole number; `VARCHAR(n)` = text up to n characters; `LONGTEXT` = long text; `DATETIME(6)` = date and time (stored in UTC, shown in Pakistan time by Django); `DATE` = a day; `TINYINT(1)` = true/false (1/0). "NULL" = the value may be empty. Every table has `id BIGINT AUTO_INCREMENT` as its primary key.

### users – people with an account

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| email | VARCHAR(254) | no | Login e-mail, **unique**. Students must use `@student.uol.edu.pk` |
| password | VARCHAR(128) | no | **Hash** of the password (PBKDF2-SHA256 with salt). The real password is never stored |
| full_name | VARCHAR(150) | no | Name |
| student_id | VARCHAR(30) | yes | Student / university ID, **unique** when given, stored in capitals (e.g. `FA22-BSCS-101`) |
| phone_number | VARCHAR(20) | no (may be empty) | Contact number |
| role | VARCHAR(10) | no | `user` or `admin`. Kept equal to `is_staff` by the code and by a CHECK rule |
| is_staff | TINYINT(1) | no | 1 = may use the staff pages and the admin panel |
| is_superuser | TINYINT(1) | no | 1 = has every permission in the admin panel |
| is_active | TINYINT(1) | no | **Account status**: 1 = active (can log in with e-mail and password), 0 = deactivated (cannot log in) |
| last_login | DATETIME(6) | yes | Last login |
| date_joined | DATETIME(6) | no | **Created at** |
| updated_at | DATETIME(6) | no | Last change |

### categories – kinds of items

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| name | VARCHAR(100) | no | Unique, also ignoring capital letters ("Keys" = "keys") |
| created_at, updated_at | DATETIME(6) | no | Timestamps |

Starts with: Electronics, Bags, Documents, Books, Accessories, Clothing, Keys, Other.

### locations – places on campus

Same columns as `categories` (`name` VARCHAR(150)). Migration `items/0007` adds 8 starter locations to an empty table; admins rename, add and delete them in the admin panel. A location used by a report cannot be deleted (`PROTECT`).

### items – lost and found reports

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| reporter_id | BIGINT | no | FK → users.id: who reported it |
| item_type | VARCHAR(5) | no | `lost` or `found` |
| title | VARCHAR(120) | no (may be empty) | **Item name**, e.g. "Black Samsung phone" |
| category_id | BIGINT | no | FK → categories.id |
| location_id | BIGINT | no | FK → locations.id: where it was lost / found |
| date | DATE | no | **Lost date** or **found date** (cannot be in the future) |
| description | LONGTEXT | no | Public description (max 2000 characters, checked by Django) |
| identifying_features | LONGTEXT | no (may be empty) | **Private** details; the API shows them only to the reporter and admins |
| status | VARCHAR(10) | no | `pending` (waiting for approval), `listed` (searchable), `closed` (returned / finished) |
| created_at, updated_at | DATETIME(6) | no | Timestamps |

Photos are in `item_photos`, not in this table.

### item_photos – pictures of an item

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| item_id | BIGINT | no | FK → items.id |
| image | VARCHAR(255) | no | Path of the file inside `backend/media/` (e.g. `items/2026/12/a356...ffd337.png`). The picture itself is a file, not stored in MySQL |
| uploaded_at | DATETIME(6) | no | When it was uploaded |

### claims – requests to get a found item back

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| item_id | BIGINT | no | FK → items.id: the claimed item |
| claimant_id | BIGINT | no | FK → users.id: who claims it |
| proof | LONGTEXT | no | Written proof of ownership |
| proof_photo | VARCHAR(255) | no | Path of the proof photo file in `media/` |
| status | VARCHAR(12) | no | `pending`, `under_review`, `approved`, `rejected`, `completed` |
| admin_remarks | LONGTEXT | no (may be empty) | Note from the admin, shown to the claimant |
| reviewed_by_id | BIGINT | yes | FK → users.id: the admin who approved / rejected |
| reviewed_at | DATETIME(6) | yes | **Reviewed date** (required once approved / rejected / completed) |
| created_at | DATETIME(6) | no | **Submitted at** |
| updated_at | DATETIME(6) | no | Last change |

One user can claim the same item only **once** (unique pair item_id + claimant_id).

### item_returns – hand-overs to the owner

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| claim_id | BIGINT | no | FK → claims.id, **unique** (one return per claim) |
| item_id | BIGINT | no | FK → items.id, **unique** (an item is returned once) |
| claimant_id | BIGINT | no | FK → users.id: the owner who receives it |
| verified_by_id | BIGINT | yes | FK → users.id: the admin who handed it over |
| status | VARCHAR(10) | no | `pending` (awaiting hand-over) or `completed` (returned) |
| return_date | DATETIME(6) | yes | When it was handed over (required when completed) |
| remarks | LONGTEXT | no (may be empty) | Hand-over note, e.g. "student card checked" |
| created_at, updated_at | DATETIME(6) | no | Timestamps |

A row is created automatically when a claim is approved, and completed when the admin clicks *Mark as handed over*. Django also checks that item_id and claimant_id match the claim.

### notifications – messages to users

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| user_id | BIGINT | no | FK → users.id: who receives it |
| notification_type | VARCHAR(20) | no | `claim_submitted`, `claim_under_review`, `claim_approved`, `claim_rejected`, `item_status`, `item_returned`, `account` |
| title | VARCHAR(200) | no | Short title (also the e-mail subject) |
| message | LONGTEXT | no | Full text. Secret links (password reset) are never stored |
| item_id | BIGINT | yes | FK → items.id: the related item |
| claim_id | BIGINT | yes | FK → claims.id: the related claim |
| is_read | TINYINT(1) | no | **Read / unread** |
| read_at | DATETIME(6) | yes | When it was read |
| email_sent | TINYINT(1) | no | 1 = it was also e-mailed successfully |
| created_at | DATETIME(6) | no | When it was created |

### admin_activity_logs – what admins did

| Column | Type | NULL | Description |
|---|---|---|---|
| id | BIGINT | no | Primary key |
| admin_id | BIGINT | yes | FK → users.id: the admin |
| admin_email | VARCHAR(254) | no | Copy of the admin's e-mail, so the log stays readable if the account is deleted |
| action | VARCHAR(30) | no | `report_approved`, `report_unlisted`, `report_closed`, `claim_under_review`, `claim_approved`, `claim_rejected`, `return_completed`, `record_created`, `record_changed`, `record_deleted` |
| description | LONGTEXT | no | What happened, in words |
| target_type | VARCHAR(30) | no | Kind of record (`item`, `claim`, `itemreturn`, `location`, `user`...) |
| target_id | BIGINT UNSIGNED | yes | Id of that record |
| created_at | DATETIME(6) | no | When |

Nobody can change or delete log rows in the admin panel.

---

## 9. Keys, indexes and rules

**Primary keys:** `id` in every table (auto-increment).

**Foreign keys:** 15 in the project's tables, listed in section 7 and drawn in the ERD. MySQL refuses a foreign key value that does not exist (for example a claim for item 999) and refuses to delete a row that is still referenced.

**Unique constraints**

| Table | Unique | Why |
|---|---|---|
| users | `email`, `student_id` | One account per e-mail and per student ID |
| categories, locations | `name`, and `LOWER(name)` | No duplicates, also not "Library" and "library" |
| claims | (`item_id`, `claimant_id`) | One claim per user per item |
| item_returns | `claim_id`, `item_id` | One return per claim and per item |

**Indexes for speed** (besides the automatic ones on keys)

| Index | Columns | Used by |
|---|---|---|
| items_search_idx | items(status, item_type, created_at) | The search page (listed items, newest first) |
| items_date_idx | items(date) | Date filter |
| claims_status_idx | claims(status, created_at) | Staff "Verify claims" tabs |
| notifications_user_idx | notifications(user_id, is_read, created_at) | The bell counter and notification list |
| users_role_idx | users(role) | Listing admins |
| admin_logs_created_idx, admin_logs_action_idx, admin_logs_target_idx | admin_activity_logs | Filtering the log |

**CHECK rules** (MySQL refuses rows that break them)

| Rule | Meaning |
|---|---|
| items_item_type_valid | `item_type` is `lost` or `found` |
| items_status_valid | item `status` is `pending`, `listed` or `closed` |
| claims_status_valid | claim `status` is one of the five values |
| claims_decided_has_review_time | an approved / rejected / completed claim has `reviewed_at` |
| item_returns_status_valid | return `status` is `pending` or `completed` |
| item_returns_completed_has_date | a completed return has `return_date` |
| users_role_matches_is_staff | `role = 'admin'` exactly when `is_staff = 1` |

**Timestamps:** every main table has `created_at` (or `date_joined` / `uploaded_at`) and `updated_at`, filled automatically by Django.

---

## 10. What happens when something is deleted

Important records must not disappear by accident, so most links are **protected**:

| If you delete... | Rule | Result |
|---|---|---|
| a user who has reports, claims or returns | PROTECT | **Refused.** Deactivate the account instead (admin panel → user → untick *Active*) |
| a user with no history | CASCADE | Deleted together with their notifications and login token |
| an admin who reviewed claims / handed over items / appears in the log | SET NULL | The admin link is emptied; the claim, return and log row stay (the log keeps `admin_email`) |
| an item that has claims or a return | PROTECT | **Refused.** Close the report instead |
| an item without claims | CASCADE | Deleted with its photos (the photo files too) |
| a claim that has a return record | PROTECT | **Refused** |
| a category or location still used by an item | PROTECT | **Refused** |
| an item or claim mentioned in a notification | SET NULL | The notification stays; its link is emptied |

These rules are applied by Django (`on_delete=` in the models) whenever data is deleted through the website, the API or the admin panel. In addition, MySQL's own foreign keys use the safe default (*RESTRICT*): if someone deletes a row directly with SQL while other rows still point to it, **MySQL refuses** with error 1451 *"Cannot delete or update a parent row"*. So history is protected at both levels.

---

## 11. The views lost_items and found_items

A **view** is a saved `SELECT` that you can use like a read-only table. Lost and found reports share the `items` table; these views show each kind separately, already joined with the category, location and reporter names:

```sql
SELECT item_id, item_name, category_name, location_name, found_date, status, reporter_email
FROM found_items
WHERE status = 'listed';

SELECT * FROM lost_items ORDER BY lost_date DESC;
```

Columns: `item_id, user_id, reporter_name, reporter_email, item_name, category_id, category_name, description, location_id, location_name, lost_date` (or `found_date`)`, identifying_features, status, created_at, updated_at`.

They are created by migration `items/0005_lost_found_views.py`. Migration `0006` sets them to `SQL SECURITY INVOKER`: a view then checks the rights of the person reading it, not of the MySQL account that created it. Without this, a backup restored on another computer (where that account may not exist) would have broken views. Use them for reports, Workbench and SQL exercises; the application itself reads `items` through the ORM.

---

## 12. Backup and restore

`mysqldump` comes with MySQL and writes the whole database into one `.sql` file.

> **Windows PowerShell:** do not use `>` to save a dump. PowerShell 5 changes the file's encoding and the file cannot be restored. Use `--result-file` as below (it works in every terminal).

### Make a backup

```powershell
mysqldump -u root -p --single-transaction --routines --default-character-set=utf8mb4 --result-file=backup_2026-12-08.sql university_lost_and_found
```

* `--single-transaction` takes a consistent copy without stopping the website.
* Also copy the **`backend/media/`** folder: the photos are files, not part of the database.
* Keep backups somewhere else too (USB drive, cloud). They contain personal data, so do not share them publicly.

### Restore a backup

Into an **empty** database (the backup replaces the tables it contains):

```powershell
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS university_lost_and_found CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
mysql -u root -p --default-character-set=utf8mb4 university_lost_and_found -e "source backup_2026-12-08.sql"
```

Then put the `media` folder back, and run `python manage.py migrate` (it applies any migration newer than the backup).

### Backup with MySQL Workbench

*Server → Data Export* → tick `university_lost_and_found` → *Export to Self-Contained File* → *Start Export*. Restore with *Server → Data Import*.

---

## 13. Moving data from lostfound_db (older versions)

Older versions of the project used the database name `lostfound_db`. You have two choices; **neither loses data**.

**A – keep the old database.** In `backend/.env` set `DB_NAME=lostfound_db` (and your old `DB_USER` / `DB_PASSWORD`), then run `python manage.py migrate`. The new migrations upgrade the tables in place.

**B – move to the new name** (recommended, matches the documentation):

1. Make a backup of the old database:

   ```powershell
   mysqldump -u root -p --single-transaction --default-character-set=utf8mb4 --result-file=lostfound_db_backup.sql lostfound_db
   ```

2. Run `database_setup.sql` (section 3) to create the new, empty database and user.
3. Load the backup into the new database **before** running `migrate` there:

   ```powershell
   mysql -u root -p --default-character-set=utf8mb4 university_lost_and_found -e "source lostfound_db_backup.sql"
   ```

4. Update `backend/.env` (`DB_NAME=university_lost_and_found`, `DB_USER=lostfound_user`, the new password) and run `python manage.py migrate`. The old tables are renamed and upgraded: approved claims become *completed* with a return record, old e-mail logs become notifications, duplicate categories that differ only in capital letters are merged.
5. Check the website. Keep `lostfound_db` until you are sure, then you may remove it with `DROP DATABASE lostfound_db;` (this deletes it permanently).

---

## 14. Useful SQL queries

```sql
-- Found items waiting for an admin
SELECT item_id, item_name, category_name, location_name, found_date, reporter_email
FROM found_items WHERE status = 'pending';

-- Claims per status
SELECT status, COUNT(*) FROM claims GROUP BY status;

-- Claims waiting for a decision, oldest first
SELECT c.id, i.title, u.email, c.status, c.created_at
FROM claims c JOIN items i ON i.id = c.item_id JOIN users u ON u.id = c.claimant_id
WHERE c.status IN ('pending', 'under_review') ORDER BY c.created_at;

-- Items handed over this month
SELECT r.return_date, i.title, u.full_name AS owner, a.email AS handed_over_by
FROM item_returns r
JOIN items i ON i.id = r.item_id
JOIN users u ON u.id = r.claimant_id
LEFT JOIN users a ON a.id = r.verified_by_id
WHERE r.status = 'completed' AND r.return_date >= DATE_FORMAT(NOW(), '%Y-%m-01');

-- Most common categories of lost items
SELECT category_name, COUNT(*) AS reports FROM lost_items GROUP BY category_name ORDER BY reports DESC;

-- Unread notifications per user
SELECT u.email, COUNT(*) AS unread
FROM notifications n JOIN users u ON u.id = n.user_id
WHERE n.is_read = 0 GROUP BY u.email;

-- The last 20 admin actions
SELECT created_at, admin_email, action, description FROM admin_activity_logs ORDER BY id DESC LIMIT 20;
```

Change data through the website or the admin panel, not with `UPDATE` / `DELETE` in SQL: the application also sends notifications, writes the log and keeps related tables consistent.

---

## 15. Security

* **Passwords** are stored as salted PBKDF2 hashes; nobody, not even an admin, can read them.
* **Database credentials** live only in `backend/.env`, which is excluded from Git by `.gitignore`. The React code contains no database details. `.env.example` has placeholders only.
* The application connects as **`lostfound_user`**, which has rights only on this database and can connect only from the same computer. Do not use `root` for the website.
* **SQL injection** is prevented because all queries go through the Django ORM, which sends values separately from the SQL.
* **Strict mode** and CHECK rules stop invalid data at the database level; foreign keys stop broken links.
* Private item details (`identifying_features`) are hidden by the API from everyone except the reporter and admins.
* On a real server: remove the `test_...` grant from `database_setup.sql`, use a long random password, keep MySQL's port 3306 closed to the internet, and make regular backups (section 12).

---

## 16. Troubleshooting

| Problem | Solution |
|---|---|
| `'mysql' is not recognized` | Add MySQL's `bin` folder to Path (section 2, step 6), or use *MySQL Command Line Client* / Workbench |
| `Access denied for user 'root'@'localhost'` | Wrong root password. On Ubuntu use `sudo mysql` |
| `Access denied for user 'lostfound_user'@'localhost'` | `DB_PASSWORD` in `.env` differs from the password in `database_setup.sql`. Fix it in `.env`, or set a new one: `ALTER USER 'lostfound_user'@'localhost' IDENTIFIED BY 'new'; ALTER USER 'lostfound_user'@'127.0.0.1' IDENTIFIED BY 'new';` |
| `Unknown database 'university_lost_and_found'` | Run `database_setup.sql` (section 3) |
| `Can't connect to MySQL server on '127.0.0.1:3306'` | MySQL is not running. Windows: Start → *Services* → start **MySQL80** / **MySQL84**. macOS: `brew services start mysql`. Linux: `sudo systemctl start mysql` |
| `Table '...' already exists` during `migrate` | The tables were created another way (e.g. `database_schema.sql` loaded into a database that already had tables). Start again with an empty database, or ask for help before deleting anything |
| `Cannot delete or update a parent row: a foreign key constraint fails` | On purpose – the row still has history (section 10) |
| `Cannot delete ... because they are referenced through protected foreign keys` (admin panel) | Same reason. Deactivate the user / close the report instead |
| `Data too long for column` | A value is longer than allowed (section 8). The website normally shows a friendly message first |
| `Incorrect string value: '\xF0\x9F...'` | The database is not utf8mb4. Create it with `database_setup.sql` |
| Tests: `Got an error creating the test database: access denied` | Run `database_setup.sql` again (it grants the test database), or run the tests with `DB_ENGINE=sqlite` |
| `mysqlclient` fails to install | See the backend README, "Troubleshooting" |

---

## 17. How this database was tested

On **MySQL 8.4.13** (Windows), with this project's code:

1. `database_setup.sql` was run as root: database created as utf8mb4 / utf8mb4_unicode_ci, user `lostfound_user` created.
2. `python manage.py migrate` applied every migration; `makemigrations --check` reported *No changes detected*.
3. All automated tests passed on MySQL. They include CHECK rules, unique rules, deletion protection, the whole claim workflow, notifications, the activity log, the views, and upgrade tests that migrate old-style data and check nothing is lost. (After the e-mail verification step was removed – migration `accounts/0005` – the suite has **211 tests**, all passing on MySQL 8.4.9, and a test checks that 0005 keeps every user and lets unverified accounts log in.)
4. A full run through the real website and API, with the data checked directly in MySQL afterwards:
   * a student registered (with student ID and phone) and reported a found phone with a photo and private details → row in `users` (password hashed, role `user`), `items`, `item_photos`;
   * the admin added a location and approved the report in the admin panel → `admin_activity_logs` rows `record_created`, `report_approved`, and a notification to the reporter;
   * a second student claimed it (a second claim by the same student was refused) and could **not** see the private details;
   * the admin started the review, approved with a note and marked it handed over on the website → claim `completed` with remarks, reviewer and time; `item_returns` row `completed` with date and admin; item `closed`; 10 notifications with correct types, read status and `email_sent`; 5 log rows; the view `found_items` showed the item with names joined;
   * deleting the claimant directly in MySQL was refused by the foreign keys.
5. `database_schema.sql` was loaded twice into a fresh database without errors, and its columns, indexes, CHECK rules, foreign keys, view definitions and recorded migrations were compared with the migrated database: **no differences** (311 rows of structure compared after migration `items/0007`).
6. After the e-mail verification step was removed (9 December 2026, MySQL 8.4.9), the whole website was run again in a browser against a separate MySQL database: register (straight to the dashboard, only `register` and `login` requests), wrong password refused, logout, protected pages, a student refused on staff pages and staff API (`403`), report with photo, admin approval, search with every filter, two claims (one rejected with a note, one reviewed, approved and handed over). MySQL then showed the expected rows in every table (hashed passwords, `completed` / `rejected` claims, a completed `item_returns` row, 11 notifications, 5 activity-log rows, the `found_items` view), and deleting the claimant was refused by the foreign keys.
7. After the location, search and layout fixes (9 December 2026), a browser run against a separate MySQL database: the 8 starter locations loaded in both report forms; an admin added "Engineering Block" in the admin panel and it appeared in the forms without a restart; a lost report (with photo) and a found report were sent through the forms, appeared under My Reports and were stored with the right category, location, reporter and photo reference; after approval, Search Items showed only the lost report (every filter and Clear checked, the found report never appeared) and Found Items only the found one; a second student claimed it and the admin approved the claim from the dashboard's Verify Claims button; the activity log recorded the new location and each approval.
8. The backup and restore commands of section 12 were run: a backup made with `--result-file` was restored into a second database under another name; all rows and both views worked there.

Not tested: sending real e-mails through an SMTP server (the console e-mail backend was used), and your own MySQL installation – run section 6 on your computer to confirm it.
