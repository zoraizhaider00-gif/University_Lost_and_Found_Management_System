# University Lost and Found – Django Backend

The backend of the **University Found and Lost Items Management System**. It is a REST API built with **Django**, **Django REST Framework** and **MySQL**. Your React.js front end talks to it over HTTP. This folder contains the backend only.

Written for Python 3.12+, Django 5.2 and MySQL 8.0+. All 211 automated tests pass on MySQL 8.4 (checked with Python 3.15; see section 8). The database itself (every table, the ERD, backups) is explained in **`../documentation/DATABASE_DOCUMENTATION.md`**.

| File | What is inside |
|---|---|
| `README.md` (this file) | Setup, how the system works, database models, admin panel, testing |
| `../documentation/API_DOCUMENTATION.md` | Every endpoint with request and response examples |
| `../documentation/FRONTEND_BACKEND_INTEGRATION.md` | How React talks to this backend |

**Updating from an earlier version?** Replace the files, run `pip install -r requirements.txt` and `python manage.py migrate`, add any new lines of `.env.example` to your `.env`, and restart. Your data stays. Migration `accounts/0005` removes the old e-mail verification step: every account, including ones that never opened a verification link, can log in with e-mail and password.

---

## 1. What the system does

1. A student or staff member **registers** with their university e-mail and can **log in** straight away with e-mail and password (one step, no code or verification link). A forgotten password is replaced through an e-mailed **reset link**.
2. They **report a lost item** or a **found item**: description, date, category, location and photos. They can **change or delete** their own report.
3. Every new report waits as **Pending**. An **admin approves it** in the admin panel and it becomes **Listed**. Only listed items can be searched.
4. Users **search** the listed items by category, location, date, lost/found type and keyword. The lists come in pages.
5. An owner who finds a match **submits a claim** with a written proof and a proof photo.
6. An admin **verifies the claim**:
   * **Start review** – the claim becomes **Under review** and the claimant is told.
   * **Approve** – the item becomes **Closed**, a **return record** is created and the claimant gets an e-mail.
   * **Reject** – the claimant gets an e-mail and the item stays **Listed**.
   * **Mark as handed over** – when the owner collects the item, the claim becomes **Completed** and the return record gets its date.
7. Every step creates a **notification** (bell icon on the website), and every admin action is saved in the **admin activity log**.

---

## 2. What you need

* **Python 3.11 or newer** (tested with 3.12)
* **MySQL Server 8.0 or newer** (tested with MySQL 8.0)
* About 100 MB of free disk space and an internet connection for `pip`
* Optional: a way to send e-mail (see "E-mail notifications"), for the password reset link and the claim decisions. Registration and login do not need e-mail. While developing, the e-mails are simply printed in your terminal.

---

## 3. Project structure

```
lost_and_found_backend/
├── manage.py                 Django's command-line tool
├── requirements.txt          The Python packages to install
├── .env.example              Template for your settings (copy it to .env)
├── README.md                 This guide (API docs are in ../documentation/)
├── testing_utils.py          Small helpers used by the tests
│
├── config/                   Project configuration
│   ├── settings.py           All settings: database, e-mail, CORS, limits, REST framework
│   ├── urls.py               Main URL routes
│   ├── pagination.py         The page format of the long lists
│   └── wsgi.py               Entry point used when the project is deployed
│
├── accounts/                 Registration, login, logout, e-mail verification, password reset
│   ├── models.py             The User model
│   ├── emails.py             The verification and password reset e-mails
│   └── tokens.py             The tokens inside the e-mail links
├── items/                    Category, Location, Item, ItemPhoto - reporting, changing and search
│   ├── fields.py             The photo size limit
│   └── signals.py            Deletes photo files when a photo is deleted
├── claims/                   Claim, ItemReturn, Notification - claim verification, returns, notifications
│   ├── services.py           The review / approve / reject / hand-over rules (used by the API and the admin panel)
│   ├── notifications.py      Saves a notification and, when asked, sends it by e-mail
│   └── signals.py            Deletes proof photo files when a claim is deleted
└── audit/                    AdminActivityLog - the record of what admins did
    ├── models.py             The table and the log_admin_action() helper
    ├── admin.py              Logs every add / change / delete made in the admin panel
    └── views.py              GET /api/activity-logs/ (staff only)
```

The SQL files and the ERD are in the `database/` folder next to this one.

Each app has the same main files: `models.py` (database tables), `serializers.py` (checks and shapes the JSON), `views.py` (the API), `urls.py` (the routes), `admin.py` (the admin panel), `tests.py` and `migrations/`.

---

## 4. Setup and installation

Do these steps once. Commands that differ by computer are shown for Windows and for macOS/Linux.

### Step 1 – Open a terminal in the project folder

Open a terminal (Command Prompt, PowerShell or Terminal) in the folder that contains `manage.py`.

### Step 2 – Create a virtual environment

A virtual environment keeps this project's packages separate from the rest of your computer.

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

You should now see `(venv)` at the start of the terminal line.

### Step 3 – Install the packages

```bash
pip install -r requirements.txt
```

The packages are Django, Django REST Framework, `mysqlclient` (talks to MySQL), Pillow (needed for photo uploads), `django-cors-headers` (lets React call the API) and `python-dotenv` (reads the `.env` file).

If `mysqlclient` fails to install, see "Troubleshooting" at the end.

### Step 4 – Create the MySQL database

Open `../database/database_setup.sql`, replace every `CHANGE_ME_TO_A_STRONG_PASSWORD` with your own password, and run it as the MySQL root user from the project folder:

```bash
mysql -u root -p -e "source database/database_setup.sql"
```

It creates the database **`university_lost_and_found`** (utf8mb4) and the user **`lostfound_user`**, with rights on this database and on `test_university_lost_and_found` (the temporary database of the automated tests; your real data is never touched by the tests). Details: `../documentation/DATABASE_DOCUMENTATION.md`.

### Step 5 – Create your `.env` file

Copy the template and edit the copy:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Open `.env` in any editor and set:

| Setting | What to put |
|---|---|
| `SECRET_KEY` | A long random text. Make one with: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` |
| `DB_PASSWORD` | The password you wrote in `database_setup.sql` (Step 4). `DB_NAME` and `DB_USER` already match it |
| `DB_HOST`, `DB_PORT` | Leave `127.0.0.1` and `3306` unless MySQL runs elsewhere |
| `CORS_ALLOWED_ORIGINS` | The address(es) of your React app (already has `http://localhost:3000` and `http://127.0.0.1:3000`) |
| `AUTH_THROTTLE_RATE` | How often one computer may call login / register / password endpoints (default `20/minute`; empty = no limit) |
| `USE_HTTPS` | `False` on your computer. Set `True` only on a real server that uses HTTPS |
| `DB_ENGINE` | `mysql` (default). `sqlite` only to run the automated tests without MySQL |
| `UNIVERSITY_EMAIL_DOMAIN` | `student.uol.edu.pk` (only these e-mails can register) |
| `FRONTEND_URL` | The address of your React app, for example `http://localhost:3000`. The links in the verification and password reset e-mails start with it |
| `PAGE_SIZE` | Items per page in the lists (10) |
| `MAX_PHOTO_SIZE_MB` | Biggest size of one photo in megabytes (5) |
| `MAX_PHOTOS_PER_ITEM` | Most photos one report can have (5) |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | See "E-mail notifications" below. You can leave the defaults while developing |

If your password contains spaces, put it in quotes (`DB_PASSWORD="my pass word"`). Never upload `.env` to Git (the included `.gitignore` already blocks it).

### Step 6 – Create the tables

```bash
python manage.py migrate
```

The migration files are already included, so you do **not** run `makemigrations`. They create every table, index and constraint, the views `lost_items` and `found_items`, and the 8 default categories. Use the new, empty database (or the database of an older version: `migrate` upgrades it and keeps all rows).

### Step 7 – Create the first admin account

```bash
python manage.py createsuperuser
```

It asks for an **Email**, a **Full name** and a **Password**. The admin's e-mail does not have to be a university address, and it counts as verified at once.

### Step 8 – Start the server

```bash
python manage.py runserver
```

| Address | What it is |
|---|---|
| `http://127.0.0.1:8000/api/` | The API (see `API_DOCUMENTATION.md`) |
| `http://127.0.0.1:8000/admin/` | The admin panel. Log in with the admin e-mail and password from Step 7 |

### Step 9 – Check the locations

The migrations add the categories (Electronics, Bags, Documents, Books, Accessories, Clothing, Keys, Other) and, when the locations table is empty, 8 starter locations (Main Library, Cafeteria, Main Gate, Auditorium, Mosque, Sports Complex, Parking Area, Other; migration `items/0007`). In the admin panel open **Items → Locations** to rename, add or delete them so they match your campus. A report needs a category and a location, so keep at least one of each. The website reads both lists from MySQL every time a report form opens, so a new location appears without a restart.

### E-mail notifications

The system sends four kinds of e-mail: **reset your password**, **claim approved**, **claim not approved** and **item returned**. (Other events, such as a report being approved, only create a notification on the website.) Registration sends no e-mail.

* **While developing**, `.env.example` uses the *console* e-mail backend: the e-mails are printed in the terminal where `runserver` is running, and nothing is sent. For a password reset, copy the link from the terminal into the browser (it leads to your React app).
* **To send real e-mails**, set these values in `.env`:

  ```
  EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
  EMAIL_HOST=smtp.gmail.com
  EMAIL_PORT=587
  EMAIL_USE_TLS=True
  EMAIL_HOST_USER=your_email@gmail.com
  EMAIL_HOST_PASSWORD=your_app_password
  DEFAULT_FROM_EMAIL=your_email@gmail.com
  ```

  For Gmail, create an **App password** in the Google account that sends the mail (Google requires its own 2-Step Verification to be on for that account before it offers App passwords; this has nothing to do with logging in to this website). Use it as `EMAIL_HOST_PASSWORD` (your normal password does not work). Restart the server after changing `.env`.

If e-mail fails, nothing else breaks: the decision or reset is still saved and the error is written to the server log.

---

## 5. How the system works

### Item status

| Status | Meaning | How an item gets there |
|---|---|---|
| **Pending** | Waiting for an admin | Automatically, when a user reports it (or changes a listed report) |
| **Listed** | Approved and searchable | An admin approves it (website page **Approve Reports**, or the admin panel action *Approve selected reports*) |
| **Closed** | Finished | A claim on it is approved, or an admin closes it by hand |

### Claim status

| Status | Meaning |
|---|---|
| **Pending** | Just submitted |
| **Under review** | An admin is checking it (optional step) |
| **Approved** | Ownership confirmed; the item is closed and waits to be handed over |
| **Rejected** | Not accepted (also given automatically to other open claims when one claim on the item is approved) |
| **Completed** | The owner collected the item |

`Pending` / `Under review` can go to `Approved` or `Rejected`; only `Approved` can go to `Completed`. A decided claim cannot be decided again.

### Accounts

* **Registration** accepts only e-mails that end with `@student.uol.edu.pk` (for example `12345678@student.uol.edu.pk`). The check looks only at the domain, not at the digits. The e-mail is used to log in.
* **Single-step login.** A new account can log in at once. Login checks the e-mail and password and returns the token; there is no one-time code, SMS or verification link. A disabled account (*Active* unticked) cannot log in. A wrong password and an unknown e-mail get the same answer, so nobody can find out which addresses have accounts. Login, register and password-reset requests are rate-limited (`AUTH_THROTTLE_RATE`).
* **Passwords** are stored only as salted PBKDF2 hashes and follow Django's standard rules: at least 8 characters, not too common, not only digits, not too similar to the name or e-mail.
* **Password reset.** The user asks for a link (`password-reset`), opens the page it leads to, and sends the new password (`password-reset/confirm`). A link can be used once. Afterwards everyone who was logged in with the old password is logged out. The answer to "send me a link" is the same whether or not the address has an account.
* **Login and tokens.** Login returns a **token**. React sends it in the header `Authorization: Token <token>` with every request (Django REST Framework's built-in token authentication). A user has one token, shared by all their devices.
* **Logout** deletes that token. It stops working everywhere, and the next login makes a new one.

### Reports

* Every API URL needs a logged-in user, except register, login and the two password reset endpoints.
* The list shows **only Listed** items, and **one kind at a time**: `GET /api/items/` gives the approved **lost** reports (the Search Items page), `GET /api/items/?item_type=found` the approved **found** reports (the Found Items page, where owners claim them). A Pending or Closed item can be opened only by the person who reported it and by staff.
* **Filters:** `category`, `location`, `date` (one exact day) and `keyword`, plus `item_type` (`lost`, the default, or `found`). For the keyword, every word must appear in the description, the category name or the location name; capital letters do not matter.
* **Pages.** Item lists and claim lists come in pages of `PAGE_SIZE` (10) items: `?page=2`. The category and location lists are never in pages.
* **Photos:** at most `MAX_PHOTO_SIZE_MB` (5 MB) each and at most `MAX_PHOTOS_PER_ITEM` (5) per report. The same size limit applies to a claim's proof photo.
* **Changing and deleting** (`PUT`/`PATCH`/`DELETE /api/items/<id>/`): only the **reporter** can do it, only while the report is Pending or Listed, and only when **nobody has claimed it**. Changing a Listed report sends it back to **Pending** so an admin checks the new version. The type (lost/found) cannot be changed. Photos can be added and removed, and the files of removed photos are deleted from the server. Staff change reports in the admin panel.
* A report is never "rejected". An admin deletes a bad report in the admin panel.

### Claims

* A claim can be made only on a **Listed found** item. It needs a written **proof** and a **proof photo**.
* A user can claim an item **once**. Several different users can claim the same item.
* An admin verifies claims on the website (**Verify Claims**), in the admin panel (*Claims → select → action*) or through the staff-only API endpoints. All three use the same code (`claims/services.py`), and every step can carry a note (`admin_remarks`) that the claimant sees.
* **Approving** a claim: the claim becomes Approved, the item becomes Closed, an `ItemReturn` row is created with status *Awaiting hand-over*, every other waiting claim for that item becomes Rejected, and everyone involved is notified.
* **Rejecting** a claim: the claim becomes Rejected and the item stays Listed.
* **Handing over** (`complete`): the claim becomes Completed, the return record becomes *Returned* with the date and the admin who handed it over (`verified_by`).
* A **lost** report has no claim, so an admin closes it by hand when needed (admin panel action *Close selected reports*). The reporter can also delete it.
* The admin who decided and the time are saved on the claim (`reviewed_by`, `reviewed_at`).

### Notifications and e-mails

Every event creates a row in the `notifications` table, shown on the website's **Notifications** page with an unread counter on the bell: account e-mails sent, claim received (to the claimant and to the reporter), claim under review, approved, rejected, report approved / unlisted / closed, item returned. Users mark them as read.

Some of them are also e-mailed (verification, password reset, claim decision, item returned). `email_sent` says whether the e-mail went out. For the two e-mails with a private link, the table keeps only a note, never the link.

If an e-mail cannot be sent (for example the SMTP password is wrong), the action it belongs to is still saved, the notification is still created with `email_sent = false`, and the problem is written in the server log.

### Admin activity log

Every admin action is saved in `admin_activity_logs`: approving / unlisting / closing reports, each claim step, and every add / change / delete made in the admin panel. The row keeps the admin's e-mail as text, so it stays readable even if that admin account is deleted later. Nobody can edit or delete these rows in the admin panel.

---

## 6. Database models and relationships

The project creates nine tables of its own and two views. Column-by-column descriptions, the ERD and all keys are in **`../documentation/DATABASE_DOCUMENTATION.md`**; in short:

| Model (table) | What one row is |
|---|---|
| **User** (`users`) | A person with an account: e-mail, name, student ID, phone, role (user / admin), account status |
| **Category** (`categories`) | A kind of item, e.g. Electronics |
| **Location** (`locations`) | A place on campus, e.g. Main Library |
| **Item** (`items`) | One lost report or one found report (`item_type`), with item name, private identifying details and status |
| **ItemPhoto** (`item_photos`) | One photo of an item |
| **Claim** (`claims`) | A request to get a found item back, with its status, admin remarks, reviewer and review time |
| **ItemReturn** (`item_returns`) | The hand-over of an item to its owner (one per approved claim) |
| **Notification** (`notifications`) | One message to a user, read or unread |
| **AdminActivityLog** (`admin_activity_logs`) | One thing an admin did |
| views `lost_items`, `found_items` | Read-only: the lost (or found) reports with category, location and reporter names |

Django and Django REST Framework also create their own standard tables (permissions, sessions, the admin log, and `authtoken_token` which stores each user's login token).

### How the tables are connected

`1 ──< N` means "one on the left has many on the right", `1 ── 1` one-to-one.

```
User      1 ──< N  Item               a user reports many items            (Item.reporter)
User      1 ──< N  Claim              a user submits many claims           (Claim.claimant)
User      1 ──< N  Claim              an admin reviews many claims         (Claim.reviewed_by, optional)
User      1 ──< N  ItemReturn         a user receives many returned items  (ItemReturn.claimant)
User      1 ──< N  ItemReturn         an admin hands over many items       (ItemReturn.verified_by, optional)
User      1 ──< N  Notification       a user receives many notifications   (Notification.user)
User      1 ──< N  AdminActivityLog   an admin does many actions           (AdminActivityLog.admin, optional)
Category  1 ──< N  Item               a category has many items
Location  1 ──< N  Item               a location has many items
Item      1 ──< N  ItemPhoto          an item has several photos
Item      1 ──< N  Claim              an item can have several claims (one per user)
Claim     1 ── 1   ItemReturn         an approved claim has one return record
Item      1 ── 1   ItemReturn         an item is returned at most once
Item / Claim 1 ──< N Notification     a notification may point to an item or claim (optional)
```

### What happens when something is deleted

History is protected:

* A **user** who has reports, claims or return records **cannot be deleted** (Django shows a message). Deactivate the account instead (untick *Active*). A user with no history can be deleted; their notifications go with them.
* An **item** that has claims or a return record cannot be deleted. Deleting an item without claims also deletes its photos.
* A **claim** that has a return record cannot be deleted.
* A **category or location that is still used by an item cannot be deleted**.
* When the admin who reviewed a claim, handed over an item or appears in the activity log is deleted, only that link is cleared (`SET NULL`); the record stays.
* The **photo files** (item photos and claim proof photos) are removed from the `media/` folder when their rows are deleted.

---

## 7. The Django admin panel

Open `http://127.0.0.1:8000/admin/`. For an admin account, tick both **Staff status** and **Superuser status** on the user. (A user with only *Staff status* can use the staff API endpoints, but the admin panel shows only what you give them permission for.)

| Section | What you can do |
|---|---|
| **Users** | Add and edit users, deactivate an account (untick *Active*), make someone an admin. Users you add here can use any e-mail and can log in at once; the university-email rule applies to registration through the API. |
| **Categories**, **Locations** | Add, rename and remove the drop-down lists |
| **Items** | Filter by status, type, category and location, and search the text. Open an item to see its photos. Select reports and run **Approve selected reports** to make them Listed, **Unlist selected reports** to hide an incorrect or inappropriate report from the search again, or **Close selected reports**. Photos show as previews. Status can also be changed by hand. |
| **Claims** | Read the proof and its photo (shown as a preview) and write **Admin remarks**. Select claims and run **Start review**, **Approve**, **Reject** or **Mark as handed over**. The status cannot be edited by hand, so the item, the return record and the notifications always stay correct. The claim page also shows its return record. |
| **Item returns** | Read-only list of hand-overs: item, owner, status (awaiting hand-over / returned), date and the admin who handed it over |
| **Notifications** | Read-only list of all notifications, with read status and whether an e-mail was sent |
| **Admin activity logs** | Read-only record of everything admins did (filter by action and type) |

---

## 8. Running and testing

### Automated tests

```bash
python manage.py test
```

The tests need a database server. Without MySQL running you can still run them on SQLite:

```bash
# Windows PowerShell
$env:DB_ENGINE="sqlite"; python manage.py test
# macOS / Linux
DB_ENGINE=sqlite python manage.py test
```

(SQLite is only a fallback for running the tests. The application itself uses MySQL.)

It takes well under a minute. It creates a temporary database, uses a temporary folder for photos and sends no real e-mails. (While tests run, a fast password hasher is used so they finish quickly; the real server always uses Django's strong default.) It should end with `OK`. The 211 tests cover:

* **Accounts** – registration (university e-mail rule, duplicates, password rules), logging in right after registering with no extra step, the removed verification endpoints answering 404, wrong passwords, tokens, logout, password reset (single-use links, expired and broken links)
* **Items** – reporting with several photos, validation, the photo size and count limits, search by category / location / date / keyword (lost reports only; found reports only on the Found Items list), pages, who can see which item, my reports, changing and deleting reports (and when they are locked), photo add and remove with file clean-up, the drop-down lists
* **Claims** – submitting claims and all their rules, who can see which claim, approve and reject (item closed, other claims rejected, e-mails and the Notification log, an e-mail failure not undoing the decision), proof photo size limit, file clean-up
* **Admin panel** – every admin page opens, the approve / reject actions, read-only status fields, admin-created users can log in at once
* **Database** (`claims/test_database.py`) – table names, the role / student ID / phone rules, status CHECK rules, the full claim workflow (review, approve, reject, hand-over, return records), deletion protection, notifications (read / unread / counts), the admin activity log, the default categories and starter locations, a location added in the admin panel being listed at once, the views, an upgrade test that migrates old data and checks nothing is lost, and a test that migration `accounts/0005` keeps every user (and lets unverified ones log in)
* **Audit additions** – nobody can claim their own report, text limits (2000 characters), random photo file names, the unlist / close moderation actions, normal users kept out of the admin panel, the login rate limit, the CORS rules (React allowed, other sites refused)

Run one app only: `python manage.py test claims`. Other useful checks:

```bash
python manage.py check                              # finds configuration mistakes
python manage.py makemigrations --check --dry-run   # says "No changes detected" when the migrations are complete
```

### A manual test from start to finish

Use `curl` (examples in `../documentation/API_DOCUMENTATION.md`), Postman, or your React app. In Postman, send photos with **Body → form-data** and choose *File* for the photo fields.

1. Start the server (the starter locations are already there; add more in the admin panel if you like).
2. Register two users (`POST /api/auth/register/`).
3. Log in as both with `POST /api/auth/login/`. Keep the two tokens.
4. User A reports a **found** item with two photos (`POST /api/items/`). The status is `pending`.
5. `GET /api/items/?item_type=found` as user B shows no items, because the report is not approved yet.
6. As staff, `POST /api/items/<id>/approve/` (or in the admin panel open **Items**, tick the report and run **Approve selected reports**).
7. `GET /api/items/?item_type=found` as user B now shows the item (plain `GET /api/items/` lists lost reports only). Try the filters: `category`, `location`, `date`, `keyword`.
8. User B submits a claim with a proof text and a proof photo (`POST /api/claims/`). Now user A can no longer change or delete the report.
9. As staff: `POST /api/claims/<id>/review/`, then `POST /api/claims/<id>/approve/` with `{"remarks": "..."}` (or use the admin panel actions).
10. Check: the item is `closed` and gone from search, the claim is `approved`, `GET /api/returns/` shows a return awaiting hand-over, the e-mail is printed in the terminal, and `GET /api/notifications/` as user B lists the updates.
11. `POST /api/claims/<id>/complete/`: the claim becomes `completed`, the return `completed` with a date. `GET /api/activity-logs/` shows each admin step.
12. Try the extras: `POST /api/auth/password-reset/` and then `.../confirm/` with the link from the terminal, and `POST /api/auth/logout/`.

---

## 9. Connecting React and API documentation

* How to connect React (CORS, the token header, the password reset page, uploading photos, search and pages): **`../documentation/FRONTEND_BACKEND_INTEGRATION.md`**
* Every endpoint with its URL, method, purpose, request data, response and authentication: **`../documentation/API_DOCUMENTATION.md`**

---

## 10. Choices and additions to check

**Your approved design was followed.** These are the points where something had to be decided, or where a small addition was needed to make the approved features work. Tell me if you want any of them changed or removed.

*Decided where nothing was specified*

* The **date** filter is one exact day (`?date=2026-11-28`). A from–to range is not included.
* The **proof photo** is required on every claim. **Item photos** are optional (none up to 5).
* **Photo limits:** 5 MB per photo and 5 photos per report. Change them in `.env`.
* **Pages:** 10 items per page (`PAGE_SIZE`). Only the item and claim lists are in pages.
* **Keyword:** every word must appear somewhere in the description, the category name or the location name (maximum 100 characters).
* **Login is one step** (e-mail and password). The earlier e-mail verification step was removed on request (migration `accounts/0005`).
* The **password reset link** opens a page of your React app (`FRONTEND_URL` + `/reset-password`) and works for 3 days (Django's default, `PASSWORD_RESET_TIMEOUT`).
* **Logout** deletes the single token of the user, so it logs the user out of every device.
* **Changing or deleting a report:** only the reporter, only while Pending or Listed, and only if nobody has claimed it. Changing a Listed report sends it back to Pending. The type cannot be changed.
* Only **one** e-mail domain is accepted (`UNIVERSITY_EMAIL_DOMAIN`). Accepting several domains, for example a separate staff domain, needs a small change in `accounts/serializers.py`.
* Reports are approved in the **admin panel only**. Only claims have staff API endpoints (`review`, `approve`, `reject`, `complete`), plus the read-only `returns` and `activity-logs` lists.
* Time zone is `Asia/Karachi` (`config/settings.py`).

*Small additions needed to make the approved features work*

* `GET /api/categories/` and `GET /api/locations/` – React needs them to fill the drop-downs.
* The login response includes `is_staff`, and items include the `reporter` id – so React can decide which screens and buttons to show.
* A report's date cannot be in the future.
* Django's standard password rules at registration and password reset.
* Photo files are deleted from the `media/` folder when their database rows are deleted.
* The new settings `FRONTEND_URL`, `PAGE_SIZE`, `MAX_PHOTO_SIZE_MB` and `MAX_PHOTOS_PER_ITEM` in `.env`.
* A faster password hasher while the tests run (never on the real server).
* A `.gitignore` file, so your `.env` (with passwords) and the `media/` folder are not uploaded to Git.

---

## 11. Not included

These are outside what was asked, so they were **not** built:

* **Token expiry.** A login token stays valid until the user logs out or changes the password.
* Changing the password while logged in (only the e-mail reset exists)
* Editing or deleting a **claim** through the API
* Staff editing or deleting reports through the API (they use the admin panel)
* A page-size option in the URL (`?page_size=`), other sort orders, a from–to date range
* Logging out one device only
* A size limit enforced by the web server before the upload arrives (Django checks the size after receiving the file; in production also set the limit in your web server)
* Any e-mail other than the four listed
* Two-step login (one-time codes, SMS) or e-mail address verification – removed on request; login is e-mail and password
* Production settings (HTTPS, serving photos with a web server, a production secret key)

---

## 12. Troubleshooting

| Message or problem | Fix |
|---|---|
| `ImproperlyConfigured: SECRET_KEY is missing` | You have no `.env` file. Do Step 5. |
| `Can't connect to MySQL server on '127.0.0.1'` | MySQL is not running, or `DB_HOST` / `DB_PORT` are wrong. Start MySQL. |
| `Access denied for user ...` | `DB_USER` or `DB_PASSWORD` in `.env` is wrong, or the user has no rights on the database (Step 4). |
| `Unknown database 'university_lost_and_found'` | Run `database_setup.sql` (Step 4). |
| `Access denied ... to database 'test_university_lost_and_found'` when running tests | Run `database_setup.sql` again (it grants this), or use the `root` user. |
| `Cannot delete ... because they are referenced through protected foreign keys` | On purpose: the row still has history (claims, returns, reports). Deactivate the user, or close the report, instead of deleting. |
| `pip install mysqlclient` fails | **Windows:** upgrade pip (`python -m pip install --upgrade pip`) and use Python 3.11 to 3.13 so a ready-made file is downloaded. **Ubuntu/Debian:** `sudo apt install python3-dev default-libmysqlclient-dev build-essential pkg-config`. **macOS:** `brew install mysql-client pkg-config`, then `export PKG_CONFIG_PATH="$(brew --prefix mysql-client)/lib/pkgconfig"` and install again. |
| `MySQL 8.0.11 or later is required` or `MariaDB 10.5 or later is required` | Your database server is too old for Django 5.2. Install MySQL 8.0 or newer. (XAMPP's older MariaDB does not work.) |
| PowerShell says running scripts is disabled when activating `venv` | Use Command Prompt, or run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again. |
| No e-mail arrives (password reset, claim decision) | With the console backend the e-mail is printed in the terminal of `runserver`. With SMTP, check the `EMAIL_*` values (Gmail needs an App password), the spam folder, and the server log (the error is written there). |
| Login answers `400` "Incorrect email or password." | The e-mail or password is wrong, or the account was disabled in the admin panel. |
| The link in the e-mail opens a page that does not exist | Your React app needs the route `/reset-password`, and `FRONTEND_URL` in `.env` must be your React address. |
| "This password reset link is invalid or has expired" | Links last 3 days, work once, and the whole address must be used. Ask for a new link. |
| `404 Invalid page.` | The `?page=` number is past the last page. Start again from page 1. |
| `results` is missing in the answer of a list | Item and claim lists come in pages; the items are in `results`. |
| React gets a CORS error | Add React's address to `CORS_ALLOWED_ORIGINS` in `.env` and restart the backend. |
| `401 Authentication credentials were not provided` | Send the header `Authorization: Token <token>`. |
| A POST request to the API fails or is redirected | The URL is missing its final `/`. |
| Uploaded photos do not open | The backend serves photos only while `DEBUG=True`. In production a web server must serve the `media/` folder. |
| Registration says "Only university email addresses..." | The e-mail must end with the domain in `UNIVERSITY_EMAIL_DOMAIN`. |

---

## 13. Where to find each deliverable

| # | Deliverable | Where |
|---|---|---|
| 1 | Complete Django backend source code | This whole folder |
| 2 | Django project configuration | `config/settings.py`, `config/urls.py`, `config/pagination.py`, `config/wsgi.py` |
| 3 | Django applications and models | `accounts/`, `items/`, `claims/` (`models.py`) |
| 4 | MySQL database configuration | `DATABASES` in `config/settings.py`, values in `.env`; SQL files and ERD in `../database/` |
| 5 | Django REST Framework serializers | `*/serializers.py` |
| 6 | API views and URL routes | `*/views.py`, `*/urls.py`, `config/urls.py` |
| 7 | Authentication (register, single-step login, logout, password reset) | `accounts/` and `REST_FRAMEWORK` in `config/settings.py` |
| 8 | Item reporting, changing and deleting | `items/` |
| 9 | Search, filtering and pages | `ItemViewSet.list` in `items/views.py`, `ItemSearchSerializer` in `items/serializers.py`, `config/pagination.py` |
| 10 | Claim and verification | `claims/` (`services.py`, `views.py`, `serializers.py`) |
| 11 | Item status tracking | `Item.status`, `Claim.status`, `/api/items/mine/`, `/api/claims/mine/` |
| 12 | E-mail notifications | `claims/services.py` (claim e-mails), `accounts/emails.py` (password reset), `claims/notifications.py` (sending and logging), `EMAIL_*` in `config/settings.py` |
| 13 | Django admin configuration | `*/admin.py` |
| 14 | Database migration files | `*/migrations/` (`accounts` 0001–0005, `items` 0001–0007, `claims` 0001–0003, `audit` 0001) |
| 15 | `requirements.txt` | Project root |
| 16 | `.env.example` | Project root |
| 17 | Setup and installation instructions | Section 4 of this file |
| 18 | Connecting the backend with React.js | `../documentation/FRONTEND_BACKEND_INTEGRATION.md` |
| 19 | API documentation with examples | `../documentation/API_DOCUMENTATION.md` |
| 20 | Running and testing instructions | Section 8 of this file |
| 21 | Photo size and count limits | `items/fields.py`, `ItemSerializer.validate` in `items/serializers.py`, `.env` |
