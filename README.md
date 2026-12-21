# University Lost & Found Management System – The University of Lahore

A web application where students and staff report lost and found items on campus, search the approved reports, and claim items back. University staff approve reports and verify every claim before an item is returned.

| Part | Folder | Technology |
|---|---|---|
| Website (what users see) | `frontend/` | React 19, Vite, React Router |
| API (the server) | `backend/` | Python, Django 5.2, Django REST Framework |
| Database | `database/` | MySQL 8 (`university_lost_and_found`), built by Django migrations |
| Documentation | `documentation/` | API, database and frontend–backend integration guides |

The instructions below are written for **Windows** with **VS Code**. No real passwords are written anywhere in this project: you choose them yourself during setup.

---

## Contents

1. [Project overview](#1-project-overview)
2. [Technologies used](#2-technologies-used)
3. [Prerequisites](#3-prerequisites)
4. [MySQL installation and configuration](#4-mysql-installation-and-configuration)
5. [Database creation](#5-database-creation)
6. [Backend installation](#6-backend-installation)
7. [Python virtual environment setup](#7-python-virtual-environment-setup)
8. [Dependency installation](#8-dependency-installation)
9. [Environment variable configuration](#9-environment-variable-configuration)
10. [Database migration commands](#10-database-migration-commands)
11. [Django server startup](#11-django-server-startup)
12. [React frontend installation](#12-react-frontend-installation)
13. [React development server startup](#13-react-development-server-startup)
14. [Login and authentication process](#14-login-and-authentication-process)
15. [Default admin setup instructions](#15-default-admin-setup-instructions)
16. [Common errors and solutions](#16-common-errors-and-solutions)

Also in this file: [Folder structure](#folder-structure) · [Running everything from VS Code](#running-everything-from-vs-code) · [Quick walkthrough](#quick-walkthrough) · [API endpoints](#api-endpoints) · [Testing](#testing) · [More documentation](#more-documentation)

---

## 1. Project overview

**For students and staff**

* Create an account with a **university e-mail address** (`@student.uol.edu.pk`), optionally with a student ID and phone number. The account can be used **immediately** – there is no verification code or e-mail link.
* **Report a lost item** or a **found item**: item name, category, location, date, description, private identifying details (only the reporter and admins see them) and up to 5 photos.
* **Search Items** lists the approved **lost** reports, filtered by keyword, category, location and date.
* **Search Items** lists the approved lost **and** found reports together, with a **Type** filter (Lost and found / Lost items / Found items). Open a found item that is yours and **claim** it: describe why it is yours and add a photo as proof.
* Follow everything on **My Reports**, **My Claims**, the **Dashboard** and the **Notifications** page (bell icon with an unread counter).
* **Get an e-mail when your lost item is found.** When an admin approves a *found* report, the backend compares it with the approved *lost* reports (same category, lost on the day it was found or up to 30 days before, and a shared word in the item name or the same location; the description adds to the score). The owner of the best match gets a website notification and the e-mail "Good News! Your Lost Item Has Been Found", telling them the item is at the University Administration Office. The finder is never told. If two owners match equally well, nobody is e-mailed and the admins get a notification to check. Each owner is told about a found item once; e-mails that failed can be sent again with `python manage.py retry_match_emails`. Details are in `backend/items/matching.py`.
* Reset a forgotten password by e-mail.

**For university staff (admins)**

* Approve new reports before they appear in the search; unlist, close or delete incorrect ones.
* On the website (**Verify Claims**) or in the Django admin panel: **start the review** of a claim, **approve** or **reject** it with an optional note, then **mark the item as handed over** when the owner collects it.
* Approving a claim closes the item, creates a return record, rejects other waiting claims for the same item and notifies everyone involved.
* **Mark as Found.** When a lost item is handed in at the Administration Office, open its approved lost report under **Approve Reports → Listed** and click **Mark as Found**. The report becomes `found` and its reporter is e-mailed "Good News! Your Lost Item Has Been Found" with the item details. The e-mail's own status (sent / failed) is shown on the **Found** tab. If sending failed, **Retry Email** sends it again without changing the report. The same two actions are in the admin panel. Details are in `backend/items/found_email.py`.
* Manage users, categories, locations, reports, claims and returns in the admin panel. Every admin action is written to the **admin activity log**.

**Item status:** `pending` (waiting for approval) → `listed` (searchable) → `closed` (returned). A lost report can also go `listed` → `found` (handed in at the Administration Office) and later be closed.
**Claim status:** `pending` → `under_review` → `approved` (awaiting hand-over) → `completed`, or `rejected`.

---

## 2. Technologies used

| Area | Used |
|---|---|
| Frontend | React 19, Vite 8, React Router 7, plain CSS (no UI framework) |
| Backend | Python 3.12 or newer, Django 5.2, Django REST Framework 3.18 |
| Authentication | Single-step e-mail + password login, DRF token authentication (`Authorization: Token <key>`), Django's salted PBKDF2 password hashing, role-based permissions |
| Database | MySQL 8 through `mysqlclient` (Django ORM and migrations) |
| Images | Pillow (checks that every upload is a real picture) |
| Other | `django-cors-headers` (lets only the React app call the API), `python-dotenv` (reads `.env`) |

---

## Folder structure

```
University_Lost_and_Found_Management_System/
├── README.md                     ← this file
├── .vscode/tasks.json            VS Code tasks: start the website, migrations, tests, admin
├── frontend/                     ← React website
│   ├── src/
│   │   ├── api.js                the one place that calls the backend (API configuration)
│   │   ├── auth.jsx              login state, login / logout
│   │   ├── config.js             API address, limits, e-mail domain
│   │   ├── components/           menu, form fields, guards (protected routes), photo picker…
│   │   └── pages/                one file per page
│   ├── package.json              JavaScript packages
│   ├── .env.example              optional frontend settings (no secrets)
│   └── README.md
├── backend/                      ← Django REST API
│   ├── config/                   settings.py (MySQL, CORS, e-mail, security), urls.py
│   ├── accounts/                 users, register, login, logout, password reset
│   ├── items/                    lost & found reports, photos, categories, locations, search
│   ├── claims/                   claims, review / approve / reject, returns, notifications
│   ├── audit/                    admin activity log
│   ├── */models.py, serializers.py, views.py, urls.py, migrations/
│   ├── requirements.txt          Python packages
│   ├── .env.example              settings template with placeholders (copy to .env)
│   └── README.md                 detailed backend guide
├── database/
│   ├── database_setup.sql        creates the database and its MySQL user (run once)
│   ├── setup_database.ps1        Windows helper that runs database_setup.sql and fills backend\.env
│   ├── database_schema.sql       the complete schema (migrate builds exactly the same)
│   └── ERD.png / ERD.svg         entity relationship diagram
└── documentation/
    ├── API_DOCUMENTATION.md      every endpoint with request / response examples
    ├── DATABASE_DOCUMENTATION.md every table and column, keys, deletion rules, backup / restore
    └── FRONTEND_BACKEND_INTEGRATION.md   how the React code talks to the API
```

The settings template is `backend/.env.example` (next to the code that reads it); the real `backend/.env` is created by you and is never shared.

---

## 3. Prerequisites

| Program | Version | Download |
|---|---|---|
| VS Code | any recent | https://code.visualstudio.com/ |
| Python | 3.12 or newer | https://www.python.org/downloads/ – tick **"Add python.exe to PATH"** during setup |
| Node.js | 20.19+ or 22.12+ (LTS) | https://nodejs.org/ |
| MySQL Server | 8.0 or newer | see section 4 |

In VS Code choose **File → Open Folder…** and open the `University_Lost_and_Found_Management_System` folder. Open a terminal with **Terminal → New Terminal** (it is PowerShell) and check:

```powershell
python --version
node -v
```

---

## 4. MySQL installation and configuration

1. Install MySQL Server 8.x, either from https://dev.mysql.com/downloads/installer/ or in PowerShell:

   ```powershell
   winget install Oracle.MySQL
   ```

2. In the **MySQL Configurator** that opens: keep the type *Development Computer*, port **3306**, choose a **root password** (write it down – you need it once in section 5), keep **"Configure MySQL Server as a Windows Service"** and **"Start the MySQL Server at System Startup"** ticked, then **Next → Execute → Finish**.
3. MySQL now runs as a Windows service (`MySQL84` or `MySQL80`) and starts with Windows.

Check it (the path depends on your version):

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" --version
Get-Service MySQL*
```

---

## 5. Database creation

The database is **`university_lost_and_found`** (utf8mb4). The project uses its own MySQL user **`lostfound_user`**, which can only use this database (and the temporary test database).

**Easiest (Windows):** first create `backend\.env` (section 9, step 1), then run from the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File database\setup_database.ps1
```

It asks for the MySQL **root password** and a **new password for `lostfound_user`** (typed twice; nothing shows while you type), creates the database and the user, checks that the login works and writes `DB_NAME`, `DB_USER` and `DB_PASSWORD` into `backend\.env`. In VS Code you can also use **Terminal → Run Task → Database: set up MySQL database and .env**.

**By hand (any system):** open `database/database_setup.sql`, replace every `CHANGE_ME_TO_A_STRONG_PASSWORD` with your own password, save, and run it as root from the project folder:

```powershell
mysql -u root -p -e "source database/database_setup.sql"
```

Then put the same password in `backend/.env` as `DB_PASSWORD`. (Do not commit the edited SQL file.)

The tables are **not** created by this step: Django creates them in section 10.

---

## 6. Backend installation

The backend is the `backend` folder. All backend commands are run **inside it**:

```powershell
cd backend
```

Sections 7–11 set it up: virtual environment → packages → `.env` → migrations → server.

---

## 7. Python virtual environment setup

A virtual environment keeps this project's Python packages separate from the rest of your computer.

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

The prompt now starts with `(venv)`. Activate it **every time** you open a new terminal for the backend. (VS Code usually offers to use `venv` automatically: accept it.)

> **"Running scripts is disabled on this system"?** Run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.

---

## 8. Dependency installation

With the virtual environment active, in `backend`:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

This installs Django, Django REST Framework, `mysqlclient` (the MySQL driver), Pillow, `django-cors-headers` and `python-dotenv`.

---

## 9. Environment variable configuration

Secrets (secret key, database password, e-mail password) are **never written in the code**. They live in `backend/.env`, which Git ignores.

1. Create it from the template (in `backend`):

   ```powershell
   copy .env.example .env
   ```

2. Open `backend/.env` in VS Code and set:

| Setting | What to put |
|---|---|
| `SECRET_KEY` | A long random value. Make one with: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"` |
| `DB_NAME` | `university_lost_and_found` |
| `DB_USER` | `lostfound_user` |
| `DB_PASSWORD` | The password you chose for `lostfound_user` in section 5 (`setup_database.ps1` writes it for you) |
| `DB_HOST`, `DB_PORT` | `127.0.0.1` and `3306` |

Everything else already works on your own computer:

| Setting | Default | Meaning |
|---|---|---|
| `DEBUG` | `True` | Detailed errors and serving uploaded photos. Use `False` on a real server |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | The only websites allowed to call the API (the React app) |
| `FRONTEND_URL` | `http://localhost:3000` | Start of the link in the password reset e-mail |
| `UNIVERSITY_EMAIL_DOMAIN` | `student.uol.edu.pk` | Only these addresses can register |
| `EMAIL_BACKEND` | console | E-mails are **printed in the Django terminal** instead of being sent |
| `EMAIL_TIMEOUT` | `20` | Seconds to wait for the mail server before an e-mail counts as failed |
| `AUTH_THROTTLE_RATE` | `20/minute` | Limit on login / register / password requests per computer |
| `PAGE_SIZE`, `MAX_PHOTO_SIZE_MB`, `MAX_PHOTOS_PER_ITEM` | 10, 5, 5 | Limits |

**E-mail (optional).** Registration and login need **no e-mail**. E-mail is only used for the password reset link, the claim decisions and the "your lost item has been found" messages. While developing they are printed in the Django terminal. To really send them through Gmail, create an **App Password** for the Gmail account that sends the mail (Google Account → Security → App passwords) and set in `.env`:

```
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your_email@gmail.com
EMAIL_HOST_PASSWORD=your_16_character_app_password
DEFAULT_FROM_EMAIL=your_email@gmail.com
```

The frontend has its own optional `frontend/.env.example` (no secrets). You only need it if the API does not run at `http://127.0.0.1:8000`.

---

## 10. Database migration commands

Migrations create every table, index, constraint and the two views (`lost_items`, `found_items`) in MySQL, and add the 8 default categories (Electronics, Bags, Documents, Books, Accessories, Clothing, Keys, Other). With the virtual environment active, in `backend`:

```powershell
python manage.py migrate
```

Useful checks:

```powershell
python manage.py showmigrations          # [X] = applied
python manage.py check                   # configuration problems
python manage.py makemigrations --check --dry-run   # "No changes detected" = models and migrations match
```

Run `migrate` again whenever you get an updated version of the project. Existing data is kept. (Migration `accounts/0005` removes the old e-mail verification column; every existing account keeps its data and can log in. Migration `items/0007` adds 8 starter campus locations, but only when the locations table is empty.)

---

## 11. Django server startup

```powershell
cd backend
venv\Scripts\Activate.ps1
python manage.py runserver
```

The API runs at **http://127.0.0.1:8000/api/** and the admin panel at **http://127.0.0.1:8000/admin/**. Keep this terminal open. Stop it with **Ctrl + C**.

---

## 12. React frontend installation

Open a **second** terminal (**Terminal → New Terminal**):

```powershell
cd frontend
npm install
```

`npm install` is needed only the first time (and after `package.json` changes).

---

## 13. React development server startup

```powershell
cd frontend
npm run dev
```

Open **http://localhost:3000**. Keep this terminal open too.

> The website always uses port 3000, because the backend's CORS list expects it. If port 3000 is busy, `npm run dev` stops with "Port 3000 is already in use": close the other program (often an older `npm run dev`) and try again.

To build the website for a real server: `npm run build` (the result is in `frontend/dist`).

---

## Running everything from VS Code

The project includes VS Code tasks (`.vscode/tasks.json`). After the first setup:

1. **Terminal → Run Task… → Start website (backend + frontend)** – starts Django and React, each in its own terminal.
2. Open **http://localhost:3000**.

Other tasks in the same menu: *Backend: apply database migrations*, *Backend: create admin account*, *Backend: run automated tests*, *Database: set up MySQL database and .env*.

---

## 14. Login and authentication process

Login is a **single step**: e-mail and password, or **Continue with Google**.

1. **Register** on `/register`. Step 1: enter your `@student.uol.edu.pk` address and press **Continue** (the backend checks the domain and that it is not registered yet). Step 2: your name and a password (student ID and phone are optional). After **Create Account** you are logged in and taken to your dashboard straight away. Or press **Continue with Google** and choose your university Google account.
2. **Log in** on `/login`: enter your e-mail and password → the frontend sends them to `POST /api/auth/login/` → the backend checks them → if they are correct it returns a **token** and your user details → you go directly to the dashboard.
3. The menu and dashboard depend on your **role**. Normal users see Search Items, Report Item (one page where you choose **Report Lost** or **Report Found**), My Reports and My Claims. **Admins** get their own menu (**Dashboard, Approve Reports, Verify Claims, Search Items, Activity Log**) and an admin dashboard with the numbers that need attention.
4. **Log out** with the menu: the token is deleted on the server, so it can never be used again.

What keeps it secure:

* Passwords are stored only as **salted PBKDF2 hashes** and must pass Django's password rules (8+ characters, not common, not only digits, not similar to the name / e-mail).
* Every page and API endpoint except register, login and password reset requires a valid token (**protected routes**). Visitors are sent to the login page.
* **Role-based access:** staff endpoints and pages (claims review, returns, activity log, admin panel) answer `403` to normal users.
* A wrong password and an unknown e-mail get the same message, and login attempts are **rate-limited**.
* Disabled accounts (*Active* unticked in the admin panel) cannot log in.
* CORS allows only the React app's address; uploads are checked to be real images within the size limit.

Forgot the password? **Forgot Password?** on the login page opens **Forgot Your Password?**. Enter your e-mail and press **Send Reset Link**. The answer is always the same neutral message, so nobody can find out which addresses have an account. If the account exists, an e-mail with a link to `FRONTEND_URL/reset-password?uid=…&token=…` is sent (printed in the Django terminal while developing). The link opens **Reset Your Password**: the page first checks the link, then you type the new password twice and press **Reset Password**. The password is saved with Django's normal hashing, every login token of the account is deleted, and you are taken to the login page. The link works for `PASSWORD_RESET_TIMEOUT` seconds (1 hour by default) and **only once**: the token is built from the current password hash, so it stops working the moment the password changes. Google-only accounts can use the same page to set a password.

### Google sign-in setup

"Continue with Google" uses Google Identity Services: Google gives the browser a signed **ID token**, the frontend sends it to `POST /api/auth/google/`, and the backend checks its signature, audience (your Client ID), issuer and that the e-mail is verified. A known e-mail logs in; a new `@student.uol.edu.pk` e-mail gets an account (without a password); any other e-mail is refused.

1. Open https://console.cloud.google.com/ and create (or choose) a project.
2. **APIs & Services → OAuth consent screen**: choose *External* (or *Internal* if the project belongs to the university's Google Workspace), fill in the app name and support e-mail, and save. While the app is in *Testing*, add the Google accounts that may sign in as **test users**.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID**, type **Web application**.
4. Under **Authorized JavaScript origins** add `http://localhost`, `http://localhost:3000` and `http://127.0.0.1:3000` (and your real address later). Google needs the plain `http://localhost` entry as well as the one with the port for local testing. No redirect URI is needed, because the button uses Google's pop-up.
5. Copy the **Client ID** (it ends with `.apps.googleusercontent.com`). Put it in `backend/.env` as `GOOGLE_CLIENT_ID=` and in `frontend/.env` as `VITE_GOOGLE_CLIENT_ID=`. No client secret is needed.
6. Restart both servers.

Google sign-in only works for e-mails Google knows: the university address must be a Google (Workspace) account. If it is not, students simply register with e-mail and password.

---

## 15. Default admin setup instructions

There is **no built-in default admin account and no default password** (that would be insecure). Create your own once, in `backend` with the virtual environment active:

```powershell
python manage.py createsuperuser
```

Enter an e-mail (for example `admin@uol.edu.pk` – the admin does not need a student address), a full name and a password (typed twice; nothing shows while you type). It ends with `Superuser created successfully.` In VS Code you can use **Terminal → Run Task → Backend: create admin account**.

Then:

1. Open http://127.0.0.1:8000/admin/ and log in with that account.
2. Check the campus **Locations**: on the website, admin dashboard → **Locations** (or admin panel → **Items → Locations**). The migrations add 8 starter locations (Main Library, Cafeteria, Main Gate, Auditorium, Mosque, Sports Complex, Parking Area, Other) and 8 categories; rename, add or delete them to match your campus. A new location appears in the Report Lost / Report Found forms the next time they are opened, with no restart.
3. Log in on the website (http://localhost:3000) with the same e-mail and password to get the staff pages.

To make another user an admin: admin panel → **Users** → open the user → tick **Staff status** (and **Superuser status** for full admin-panel access) → **Save**.

---

## Quick walkthrough

1. On the website click **Create Account** and register with an `@student.uol.edu.pk` address. You land on your dashboard.
2. **Report Found**: fill in the form, add a photo, send. It shows as *Waiting for approval* in **My Reports**.
3. Log in on the website as the admin → **Approve Reports** → **Approve**. (The admin panel can do it too: **Items** → tick the report → choose *Approve selected reports* → **Go**.)
4. Log out, register a second student. **Search Items** shows the report (choose *Found items* in **Type** to see only found reports). Open it and click **This is mine, claim it**; write the proof and add a photo.
5. Log in on the website with the admin account. **Verify Claims** → **Start review** → **Approve** (add a note such as where to collect the item).
6. The item is now closed; the second student's **My Claims** shows *Approved* with your note, and the bell shows a new notification.
7. When the student collects the item: **Verify Claims** → **Mark as handed over**. The claim becomes *Completed* and the return record gets its date.
8. Admin panel → **Admin activity logs** lists everything the admin did.

---

## API endpoints

All addresses start with `http://127.0.0.1:8000`. "User" means a logged-in user (header `Authorization: Token <token>`).

| Method | Address | Who | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Anyone | Create an account (can log in at once) |
| POST | `/api/auth/login/` | Anyone | Log in with e-mail + password → `{ token, user }` |
| POST | `/api/auth/logout/` | User | Log out (deletes the token) |
| POST | `/api/auth/password-reset/` | Anyone | E-mail a password reset link |
| POST | `/api/auth/register/check-email/` | Anyone | Step 1 of registration: is this e-mail allowed and free? |
| POST | `/api/auth/google/` | Anyone | "Continue with Google": `{ credential }` (Google ID token) → `{ token, user, created }` |
| POST | `/api/auth/password-reset/validate/` | Anyone | Is this reset link (`uid`, `token`) still usable? |
| POST | `/api/auth/password-reset/confirm/` | Anyone | Set the new password (the link then stops working) |
| GET | `/api/categories/`, `/api/locations/` | User | Drop-down lists (staff: `?details=true` adds the number of reports) |
| GET | `/api/items/` | User | Approved reports for Search Items (`item_type` = `lost` (default), `found` or `all`; `keyword`, `category`, `location`, `date`, `page`) |
| POST | `/api/items/` | User | Report an item (multipart, photos in `uploaded_photos`) |
| GET | `/api/items/mine/` | User | My reports with status |
| GET | `/api/items/<id>/` | User | One item |
| PATCH / PUT | `/api/items/<id>/` | Reporter | Change my report (`remove_photos`, `uploaded_photos`) |
| DELETE | `/api/items/<id>/` | Reporter | Delete my report |
| GET | `/api/items/moderation/` | Staff | Reports by status for the Approve Reports page (`status`, default `pending`; `item_type`, `keyword`) |
| GET | `/api/claims/mine/` | User | My claims with status |
| GET | `/api/claims/<id>/` | Claimant or staff | One claim |
| GET | `/api/claims/` | Staff | All claims (`?status=`) |
| POST | `/api/claims/<id>/review/` | Staff | Start checking a claim (`remarks` optional) |
| POST | `/api/claims/<id>/approve/` | Staff | Approve: item closed, return record created, other claims rejected |
| POST | `/api/claims/<id>/reject/` | Staff | Reject the claim (`remarks` optional) |
| POST | `/api/claims/<id>/complete/` | Staff | Record that the item was handed over |
| GET | `/api/returns/` | Staff | Item return records (`?status=`) |
| GET | `/api/notifications/` | User | My notifications (`?unread=true`) |
| GET | `/api/notifications/unread-count/` | User | Number for the bell |
| POST | `/api/notifications/<id>/read/`, `/api/notifications/read-all/` | User | Mark as read |
| GET | `/api/activity-logs/` | Staff | Admin activity log (`?action=`, `?target_type=`) |

Full request and response examples: **`documentation/API_DOCUMENTATION.md`**.

---

## Testing

### Automated backend tests (227 tests)

With the virtual environment active, in `backend` (or **Run Task → Backend: run automated tests**):

```powershell
python manage.py test
```

Django creates a temporary MySQL database `test_university_lost_and_found` (your real data is not touched) and the run must end with `OK`. The tests cover registration (both steps), single-step login, Google sign-in (with Google's check replaced by a stand-in), the password reset link (valid, wrong user, expired, used twice), permissions, reports and photos, search and filters, the whole claim workflow, notifications, the admin panel, database constraints, deletion protection and the migrations.

### Frontend build check

```powershell
cd frontend
npm run build
```

---

## 16. Common errors and solutions

| Problem | Solution |
|---|---|
| `'vite' is not recognized` | Run `npm install` in the `frontend` folder first. |
| `Port 3000 is already in use` | Another `npm run dev` is still running. Close it (Ctrl + C in its terminal) and try again. |
| `python` is not recognized | Reinstall Python with **"Add python.exe to PATH"** ticked, or use `py` instead of `python`. |
| `No module named 'django'` / `dotenv` | The virtual environment is not active. Run `venv\Scripts\Activate.ps1`, then `pip install -r requirements.txt`. |
| Running scripts is disabled (PowerShell) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again. |
| `SECRET_KEY is missing` | You have no `backend/.env` file. Copy `.env.example` to `.env` (section 9). |
| `SECRET_KEY still has the example value` | You set `DEBUG=False`. Put a real random key in `.env`. |
| `Unknown database 'university_lost_and_found'` | Do section 5. |
| `Access denied for user 'lostfound_user'` | `DB_PASSWORD` in `backend/.env` is not the password set in section 5. Run `setup_database.ps1` again to set a new one. |
| `Can't connect to MySQL server on '127.0.0.1'` | The MySQL service is not running: Start menu → **Services** → start **MySQL84** (or MySQL80). |
| `pip install` fails on `mysqlclient` | Update pip (`python -m pip install --upgrade pip`) and try again; if it still fails, use Python 3.12 or 3.13. |
| `Table ... doesn't exist` | Run `python manage.py migrate`. |
| Website says "Cannot reach the server" | The Django server is not running (section 11), or `frontend/.env` points to a wrong address. |
| Browser console: "blocked by CORS policy" | Open the website as `http://localhost:3000`. For another address, add it to `CORS_ALLOWED_ORIGINS` in `backend/.env` and restart Django. |
| Login says "Incorrect email or password." | Check both, or use **Forgot Password?**. An admin may also have disabled the account. |
| Login keeps sending you back to the login page | An old login is stored in the browser. Log out, or clear the site data for `localhost:3000`, and log in again. |
| "Request was throttled" | Too many attempts in a minute. Wait, or raise `AUTH_THROTTLE_RATE` in `.env`. |
| Report form says "There are no locations yet" | All locations were deleted. Add some in the admin panel → **Items → Locations → Add** (section 15), then open the form again. |
| "Staff only" / `403` | That page or action is for admins. Tick **Staff status** for the user in the admin panel. |
| Photos do not show | `DEBUG` must be `True` for Django to serve photos while developing. |
| No e-mail arrives (password reset) | With the default console setting it is printed in the Django terminal. For real e-mails see section 9. |

---

## More documentation

* **`documentation/API_DOCUMENTATION.md`** – every endpoint with request and response examples and error messages.
* **`documentation/DATABASE_DOCUMENTATION.md`** – the MySQL database: every table and column, keys and relationships, the ERD, deletion rules, backup and restore.
* **`documentation/FRONTEND_BACKEND_INTEGRATION.md`** – how the React code talks to the API.
* **`backend/README.md`** – detailed backend guide: statuses, data model, admin panel, design choices.
* **`frontend/README.md`** – the website's pages, settings and troubleshooting.
