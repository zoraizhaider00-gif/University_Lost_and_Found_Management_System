# University Lost and Found – React Front End

The website of the **University Found and Lost Items Management System**, built with **React** and **React Router**. It talks to the Django backend (the `backend` folder next to this one) through its REST API. It has no other libraries: the look is one plain stylesheet.

Works on desktop and phone screens. Tested in a real browser (Chromium) against the real backend with a MySQL database.

---

## 1. What you need

* **Node.js 20.19 or newer, or 22.12 or newer** (22 LTS is a good choice). Check with `node --version`. Download it from nodejs.org.
* The **backend running** (see its `README.md`): `python manage.py runserver` at `http://127.0.0.1:8000`.

---

## 2. Start it

Open a terminal in this folder (the one with `package.json`) and run:

```bash
npm install
npm run dev
```

Open **http://localhost:3000** in your browser. (Prefer `localhost`: the backend's e-mail links use it. `http://127.0.0.1:3000` is also allowed by the backend's CORS list.)

That is all. No settings file is needed when the backend runs at `http://127.0.0.1:8000`. Otherwise copy `.env.example` to `.env` and set `VITE_API_URL` (see section 6), then restart `npm run dev`.

### Why port 3000?

The backend's `.env.example` already allows `http://localhost:3000` (`CORS_ALLOWED_ORIGINS`) and uses it in the e-mail links (`FRONTEND_URL`). This project is set to port 3000 (`vite.config.js`), so the two work together without any change. If port 3000 is busy, `npm run dev` stops with an error instead of silently using another port, because another port would break the backend's CORS list and the e-mail links. Close the other program, or change the port in `vite.config.js` **and** in the backend's `.env` (`CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`).

---

## 3. Try the whole website (a 10-minute walkthrough)

1. Start the backend and this front end.
2. Log in on the website with the admin account. The categories and 8 starter locations are added by the migrations; on the admin dashboard press **Locations** to rename or add locations so they match your campus. The report forms read both lists from the backend every time they open.
3. On the website choose **Create an account**. Use an e-mail that ends with `@student.uol.edu.pk` (for example `70123456@student.uol.edu.pk`).
4. After **Create Account** you are logged in and on your dashboard straight away. (Next time, log in with the same e-mail and password: one step, no code.)
5. Press **I found something**, fill in the form, add photos and send it. The report waits as *Waiting for approval*.
6. Log in with the **admin account**: the admin menu opens. Go to **Approve Reports** and press **Approve** on the report. Log out again.
7. Make a second account (as in steps 3 and 4), log in with it, go to **Found Items** and find the item. Press **This is mine, claim it**, describe the proof and add a photo. (**Search Items** lists only approved *lost* reports.)
8. Log in with the **admin account** on the website. The admin dashboard shows the new claims; open **Verify Claims**, read the proof, press **Start review**, then **Approve** (add a note such as where to collect the item).
9. Log in as the second user again: **My claims** shows *Approved* with the note, and the bell in the menu shows new notifications. The e-mail about the decision was printed in the backend terminal.
10. As the admin, press **Mark as handed over** once the item is collected. The claim becomes *Completed*.

---

## 4. The pages

| Address | Who | What it does |
|---|---|---|
| `/` | Visitors | Start page: what the site is for and how it works |
| `/register` | Visitors | Create an account (university e-mail only; student ID and phone optional). Logs the new user in and opens the dashboard |
| `/login` | Visitors | Log in with e-mail and password (one step) and go to the dashboard |
| `/forgot-password` | Everyone | Ask for a link to choose a new password |
| `/reset-password?uid=…&token=…` | Everyone | The page the link in the "Reset your password" e-mail opens |
| `/dashboard` | Logged in | Choose an action; your newest reports and claims |
| `/items` | Logged in | **Search Items**: approved **lost** reports; keyword, category, location, date; results in pages |
| `/found` | Logged in | **Found Items**: approved **found** reports with the same filters; owners open theirs and claim it |
| `/items/:id` | Logged in | One item with its photos. The owner can change or delete it; others can claim a found item |
| `/report`, `/report/lost`, `/report/found` | Logged in | Report a lost or found item: item name, details, private identifying details, photos |
| `/items/:id/edit` | The reporter | Change your own report, add and remove photos |
| `/items/:id/claim` | Logged in | Send a claim with a description and a photo as proof |
| `/my/reports` | Logged in | Your reports and their status; change or delete them |
| `/my/claims` | Logged in | Your claims, their status, the admin's note and the hand-over date |
| `/notifications` | Logged in | Your notifications (all / unread), mark as read. The bell in the menu shows the unread count |
| `/staff/reports` | Staff | **Approve Reports**: new reports (oldest first) with photo, private details and reporter; approve or reject; hide or close listed reports |
| `/staff/claims` | Staff | **Verify Claims**: claims by status (tabs); start review, approve or reject with a note, mark as handed over |
| `/staff/activity` | Staff | **Activity Log**: every action an administrator took, newest first |
| `/staff/users` | Staff | **Users**: search every account; disable / enable it; superusers can give or remove admin rights |
| `/staff/categories`, `/staff/locations` | Staff | **Categories / Locations**: add, rename and delete (a value used by reports cannot be deleted) |

Visitors who open a page for logged-in users are sent to the login page and come back to the same page afterwards. If a login stops working (for example the password was reset), the user is sent to the login page with a short explanation.

**Administrators get their own menu and dashboard.** Their menu is Dashboard, Approve Reports, Verify Claims, Search Items and Activity Log (the student pages are hidden). The admin dashboard shows reports to approve, new claims, claims under review and items awaiting hand-over, with buttons for the Activity Log, Users, Categories and Locations pages (all inside the website; the Django admin panel is only needed for superuser accounts).

---

## 5. How it is built

```
lost_and_found_frontend/
├── index.html            The page the browser loads
├── package.json          The project and its three libraries (react, react-dom, react-router-dom)
├── vite.config.js        Build tool settings (port 3000)
├── .env.example          Optional settings (copy to .env)
└── src/
    ├── main.jsx          Starts the app (router, login state, error screen)
    ├── App.jsx           The list of pages (routes)
    ├── config.js         Settings: API address, photo limits, e-mail domain
    ├── api.js            The one place that talks to the backend (adds the token, turns errors into messages)
    ├── auth.jsx          Who is logged in (token and user kept in the browser), login and logout
    ├── hooks.js          Small helpers: loading data, form values and errors, page title, messages
    ├── utils.js          Date formats and small helpers
    ├── styles.css        The whole look of the website (colours and sizes are variables at the top)
    ├── components/       Pieces used on many pages: menu bar, messages, form fields, photo picker,
    │                     item card, confirm window, pagination, page guards
    └── pages/            One file per page
```

Things done on purpose:

* **No extra libraries.** Only React, React Router and Vite (the tool that runs and builds the project). Requests use the browser's own `fetch`.
* **The backend always decides.** The front end repeats some checks (e-mail domain, photo size, required fields) only to answer faster. Every message from the backend is shown, next to the field it belongs to.
* **Accessible and phone-friendly.** Labels on every field, errors announced to screen readers, keyboard-friendly menu and confirm windows, a "skip to the content" link, one main heading per page, and no page is wider than the screen on a phone.
* **The address bar is part of the search.** Filters and the page number are in the address (`/items?keyword=wallet&page=2`), so the back button works and a search can be shared.
* **Login is kept in the browser** (`localStorage`: the token and the user's name). Logging out deletes the token on the server too.

### Logo, favicon and the top menu

* The logo is `src/assets/uol-logo.png` (the University of Lahore logo, shown at a fixed height so its proportions never change). The browser tab icon is `public/favicon.ico`, `public/favicon-32x32.png` and `public/apple-touch-icon.png`, made from the emblem of the same logo.
* The top menu measures whether all its links fit next to the logo (`Layout.jsx`). If they do not (narrow windows, phones), it switches to the ☰ menu, so no link and no **Log out** button is ever cut off. On laptops below 1536 px wide only the user's first name is hidden; the avatar stays and shows the full name on hover.

---

## 6. Settings (optional)

Copy `.env.example` to `.env`, change what you need, and restart `npm run dev`.

| Setting | Default | Meaning |
|---|---|---|
| `VITE_API_URL` | `http://127.0.0.1:8000/api` | Address of the backend API (no slash at the end) |
| `VITE_ADMIN_URL` | the API address with `/admin/` | Where the "Open in admin panel" buttons on the staff pages lead |
| `VITE_UNIVERSITY_EMAIL_DOMAIN` | `student.uol.edu.pk` | Same as the backend's `UNIVERSITY_EMAIL_DOMAIN` |
| `VITE_MAX_PHOTO_SIZE_MB` | `5` | Same as the backend's `MAX_PHOTO_SIZE_MB` |
| `VITE_MAX_PHOTOS_PER_ITEM` | `5` | Same as the backend's `MAX_PHOTOS_PER_ITEM` |

The last three only decide what the browser checks before it sends something; keep them equal to the backend's values.

---

## 7. Build for a real server

```bash
npm run build      # makes the "dist" folder
npm run preview    # shows the built site at http://localhost:3000 to try it
```

To put it online:

* Set `VITE_API_URL` to the real backend address **before** `npm run build` (the value is built into the files).
* Put the contents of `dist/` on a web server and make the server answer **every unknown address with `index.html`** (this is called a single-page-app fallback). Without it, reloading `/items/5` shows "not found".
* In the backend's `.env` set `CORS_ALLOWED_ORIGINS` and `FRONTEND_URL` to the address of this website.
* The backend must also serve the uploaded photos with a web server (its README explains this in the troubleshooting table).

---

## 8. Troubleshooting

| Problem | What to do |
|---|---|
| "Cannot reach the server" in a message | The backend is not running, or `VITE_API_URL` is wrong. Open `http://127.0.0.1:8000/admin/` in the browser to test the backend. |
| The browser console says "blocked by CORS policy" | Open the site as `http://localhost:3000`. The backend's `CORS_ALLOWED_ORIGINS` must contain exactly that address. Restart the backend after changing its `.env`. |
| `npm run dev` says port 3000 is in use | Close the other program that uses port 3000 (see section 2). |
| The e-mail link opens the wrong address or a page that does not load | The backend's `FRONTEND_URL` must be `http://localhost:3000`. |
| Login says "Incorrect email or password." | Check both. If you forgot the password use **Forgot Password?** (the reset e-mail is printed in the backend terminal while developing). |
| Photos do not show | The backend serves photos only while `DEBUG=True`. The address in `VITE_API_URL` must be reachable from the browser. |
| "Staff only" on the Verify claims page | Only users with *Staff status* in the admin panel can use it. |
| `npm install` fails or shows an engine warning | Your Node.js is too old. Install Node.js 22 LTS. |
| Changes to `.env` do nothing | Stop `npm run dev` (Ctrl+C) and start it again. |
| The site looks old after an update | Hard reload the page (Ctrl+Shift+R). |

---

## 9. What is not included

* A page to approve new reports (use the Django admin panel, as the backend was designed).
* Other languages (the site and the backend messages are in English).
* Automated front-end tests are not part of this folder, to keep the project free of extra libraries.

Icons are small inline line drawings in the style of Feather Icons (MIT license).
