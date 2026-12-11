# Connecting the Backend to React.js

This guide shows how a React app talks to this Django backend. The finished React front end of this project (the `frontend` folder next to this one) already does all of this: see `frontend/src/api.js` and `frontend/src/auth.jsx`. Keep this guide as a reference when you change or extend the front end.

The full list of URLs, request data and responses is in `API_DOCUMENTATION.md` (same folder).

---

## 1. Before you start

1. The backend is running: `python manage.py runserver` (address `http://127.0.0.1:8000`).
2. The address of your React app is listed in `CORS_ALLOWED_ORIGINS` in the backend's `.env` file. A browser blocks calls from any address that is not listed.

   | React tool | Address | Already in `.env.example`? |
   |---|---|---|
   | This project (Vite, set to port 3000) | `http://localhost:3000` and `http://127.0.0.1:3000` | yes |

   Using another address or port? Add it to `CORS_ALLOWED_ORIGINS` (separated by commas) and **restart the backend**.
3. `http://localhost:3000` and `http://127.0.0.1:3000` are different addresses for CORS. Both are allowed by default; any other address must be added.
4. Set `FRONTEND_URL` in the backend's `.env` to the same address as your React app (for example `http://localhost:3000`). The link in the password reset e-mail starts with it.
5. Your React app needs **one page** that the e-mail link opens: `/reset-password` (section 5).

---

## 2. Put the API address in one place

Create a `.env` file in your **React** project:

```
# Create React App
REACT_APP_API_URL=http://127.0.0.1:8000/api

# Vite (use this one instead if your project uses Vite)
VITE_API_URL=http://127.0.0.1:8000/api
```

Restart the React dev server after editing it.

---

## 3. One helper for all requests

Create `src/api.js`. It adds the token, sends JSON or a form with files, and turns failed requests into errors you can catch.

```js
// src/api.js

// Create React App:
const API_URL = process.env.REACT_APP_API_URL;
// Vite: use this line instead of the one above
// const API_URL = import.meta.env.VITE_API_URL;

export const getToken = () => localStorage.getItem("token");
export const getUser = () => JSON.parse(localStorage.getItem("user") || "null");

export function saveLogin({ token, user }) {
  localStorage.setItem("token", token);
  localStorage.setItem("user", JSON.stringify(user)); // { id, email, full_name, is_staff }
}

export function clearLogin() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
}

/**
 * api("/items/", { query: { category: 1, page: 2 } })
 * api("/auth/login/", { method: "POST", body: { email, password } })
 * api("/items/", { method: "POST", body: formData })   // formData = new FormData()
 * Answers with the JSON of the response, or null when the answer has no body (204).
 */
export async function api(path, { method = "GET", body, query } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;

  let payload;
  if (body instanceof FormData) {
    payload = body; // do NOT set Content-Type here: the browser sets it, with the file boundary
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let url = `${API_URL}${path}`; // every path ends with "/"
  if (query) {
    const params = new URLSearchParams();
    Object.entries(query).forEach(([key, value]) => {
      if (value !== "" && value !== null && value !== undefined) params.append(key, value);
    });
    if (params.toString()) url += `?${params}`;
  }

  const response = await fetch(url, { method, headers, body: payload });
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const error = new Error(`Request failed with status ${response.status}`);
    error.status = response.status;
    error.data = data; // for example { email: ["..."] } or { detail: "..." }
    throw error;
  }
  return data;
}

/** Turns an error from api() into one list of messages you can show to the user. */
export function errorMessages(error) {
  const data = error.data;
  if (!data) return ["Cannot reach the server. Please try again."];
  if (typeof data.detail === "string") return [data.detail];
  return Object.entries(data).flatMap(([field, messages]) => {
    // A list of photos reports its errors by position: { "0": ["..."] }
    const list = Array.isArray(messages) ? messages : Object.values(messages).flat();
    return list.map((m) => (field === "non_field_errors" ? m : `${field}: ${m}`));
  });
}
```

---

## 4. Register, log in, log out

```js
import { api, saveLogin, clearLogin, getUser, errorMessages } from "./api";

// Register (the backend only accepts @student.uol.edu.pk e-mails)
await api("/auth/register/", {
  method: "POST",
  body: { email, full_name, password },
});
// The account is ready at once. This project's Register page logs the user in
// straight away with the same e-mail and password (see "Log in" below).
```

### Log in (one step)

```js
try {
  const login = await api("/auth/login/", { method: "POST", body: { email, password } });
  saveLogin(login);          // keeps the token and the user in localStorage
  // Done: go to the dashboard. There is no code or verification screen.
} catch (error) {
  setMessages(errorMessages(error)); // e.g. ["Incorrect email or password."]
}

// Who is logged in? (use is_staff / role to decide whether to show admin screens)
const user = getUser();      // { id, email, full_name, is_staff, role, ... }
```

### Log out

```js
try {
  await api("/auth/logout/", { method: "POST" }); // deletes the token on the server (answer 204)
} finally {
  clearLogin();                                    // forget it in the browser, always
}
```

When any request answers **401**, the token is missing or no longer valid. Call `clearLogin()` and send the user to the login page.

---

## 5. The password reset page

The link in the e-mail looks like `<FRONTEND_URL>/reset-password?uid=...&token=...`. Read `uid` and `token` from the address and send them to the backend.

```js
// With React Router: const [params] = useSearchParams();
const params = new URLSearchParams(window.location.search);
const uid = params.get("uid");
const token = params.get("token");
```

### Page `/reset-password`

The page needs a "forgot password" form first, and a "new password" form for the link.

```js
// 1. On the "forgot password" page: ask for the e-mail
await api("/auth/password-reset/", { method: "POST", body: { email } });
// Always answers 200 with the same text. Tell the user to check the inbox.

// 2. On the /reset-password page (opened by the link): send the new password
try {
  await api("/auth/password-reset/confirm/", {
    method: "POST",
    body: { uid, token, password: newPassword },
  });
  // Success: send the user to the login page. All old logins were removed.
} catch (error) {
  // 400 { password: [...] }          -> the new password is too weak; the same link still works
  // 400 { non_field_errors: [...] }  -> the link is wrong, old or already used
  setMessages(errorMessages(error));
}
```

---

## 6. Fill the drop-downs

```js
const categories = await api("/categories/"); // [{ id: 1, name: "Wallet" }, ...]
const locations = await api("/locations/");   // [{ id: 1, name: "Library" }, ...]
```

Use `id` as the option `value` and `name` as the text. The backend wants the **id** when reporting and searching. These two lists are plain arrays (no pages).

---

## 7. Report a lost or found item (with photos)

Photos need a `FormData` object, not JSON. Add `uploaded_photos` once for each file. A report can have at most **5 photos** of at most **5 MB** each (set by the backend's `.env`), so check in React too and show a friendly message before sending.

```js
const form = new FormData();
form.append("item_type", "found");          // "lost" or "found"
form.append("category", categoryId);
form.append("location", locationId);
form.append("date", "2026-11-28");          // YYYY-MM-DD, not in the future
form.append("description", description);
for (const file of fileInput.files) {       // <input type="file" accept="image/*" multiple />
  form.append("uploaded_photos", file);
}

const item = await api("/items/", { method: "POST", body: form });
// item.status is "pending": it appears in search after an admin approves it
```

---

## 8. Search, filter and pages

`GET /api/items/` lists approved reports. `item_type` is `lost` (the default), `found` or `all`. The **Search Items** page (`src/pages/Search.jsx`, `/items`) sends `all` unless the user picks a type in its **Type** filter; `/items?item_type=found` opens it with found items only. (The separate Found Items page at `/found` was removed.) The other filters are `category`, `location`, `date` and `keyword`. Empty values are skipped for you.

```js
const page = await api("/items/", {
  query: { category: categoryId, location: locationId, date: "2026-11-28",
           item_type: "found", keyword: "black wallet", page: pageNumber },  // leave item_type out for lost reports
});

// The answer is one page:
// { count: 13, next: "http://.../api/items/?page=2" or null, previous: ... or null, results: [ ...items ] }
const items = page.results;
const hasNext = page.next !== null;
const hasPrevious = page.previous !== null;
```

* `keyword`: every word must appear in the description, the category name or the location name.
* To show page numbers, divide `count` by the page size (`PAGE_SIZE` in the backend's `.env`, 10 by default): `Math.ceil(page.count / 10)`.
* Asking for a page that does not exist answers **404** `Invalid page.` Reset `page` to 1 whenever the user changes a filter.
* The same page format is used by `/items/mine/`, `/claims/mine/` and (staff) `/claims/`.

Showing the photos: `photos` is a list of `{ id, image }` and `image` is a full address.

```jsx
{item.photos.map((photo) => (
  <img key={photo.id} src={photo.image} alt={item.category_name} />
))}
```

---

## 9. My reports: status, change, delete

```js
const mine = await api("/items/mine/", { query: { page: 1 } });
// each item has status: "pending" | "listed" | "closed"
```

Use `item.reporter === getUser().id` to know that an item is your own (for example, to hide the "Claim" button, or to show "Edit" and "Delete").

### Change a report

Only the reporter can change a report, only while it is `pending` or `listed`, and only if nobody has claimed it. Changing a `listed` report sends it back to `pending`, so show a message such as "an admin will check your changes".

```js
// Change some fields (JSON)
const updated = await api(`/items/${item.id}/`, {
  method: "PATCH",
  body: { description: "New description", location: newLocationId },
});

// Add and remove photos (FormData)
const form = new FormData();
form.append("remove_photos", photoId);              // repeat for every photo to remove
for (const file of newFiles) form.append("uploaded_photos", file);
await api(`/items/${item.id}/`, { method: "PATCH", body: form });
```

The type (`lost` / `found`) cannot be changed. A `400` with `{ detail: "This report can no longer be changed or deleted, ..." }` means the report is closed or has a claim: hide the buttons when `item.status === "closed"`.

### Delete a report

```js
await api(`/items/${item.id}/`, { method: "DELETE" }); // answer 204, no body
```

---

## 10. Claims

### Submit a claim (found items only)

```js
const form = new FormData();
form.append("item", item.id);
form.append("proof", proofText);
form.append("proof_photo", proofFile);      // one image file, required, at most 5 MB

const claim = await api("/claims/", { method: "POST", body: form });
// claim.status is "pending"
```

### My claims and their status

```js
const myClaims = await api("/claims/mine/");
// myClaims.results: each claim has status "pending" | "under_review" | "approved" | "rejected" | "completed"
```

### Staff only: verify claims

Show these screens only when `getUser().is_staff` is true. Normal users get `403`.

```js
const allClaims = await api("/claims/");   // a page; each claim has claimant, proof and proof_photo to review

await api(`/claims/${claim.id}/approve/`, { method: "POST" }); // item is returned and closed
await api(`/claims/${claim.id}/reject/`, { method: "POST" });  // claimant is e-mailed
```

After `approve`, reload the claims list: every other waiting claim for the same item became `rejected`. The staff actions `review`, `approve`, `reject` and `complete` accept an optional JSON body `{ "remarks": "..." }`. Notifications: `GET /api/notifications/unread-count/` for the bell, `GET /api/notifications/` for the list, `POST /api/notifications/<id>/read/` and `POST /api/notifications/read-all/` (see `API_DOCUMENTATION.md`, section 6b).

---

## 11. Checklist when something does not work

| Problem | Reason and fix |
|---|---|
| Browser console says **blocked by CORS policy** | Your React address is not in `CORS_ALLOWED_ORIGINS` (backend `.env`). Add it and restart the backend. |
| **401** `Authentication credentials were not provided.` | The `Authorization` header is missing. It must be exactly `Token <token>` (the word `Token`, a space, then the key). |
| **401** `Invalid token.` | The token is wrong, old, or the user logged out or reset the password. Log in again. |
| **400** `Incorrect email or password.` on login | Wrong e-mail or password, or the account was disabled by an admin. |
| **403** | You are logged in but the endpoint is staff only, or the report belongs to someone else. |
| **404** on a URL you are sure exists | The URL is missing its final `/`. |
| **404** `Invalid page.` | The page number is past the last page. Start again from page 1. |
| `results` is undefined | Lists of items and claims come as pages. Use `response.results`. (`/categories/` and `/locations/` are plain arrays.) |
| The password reset link opens a page that does not exist | Your React app has no `/reset-password` route, or `FRONTEND_URL` in the backend `.env` is not your React address. |
| "This password reset link is invalid or has expired" | The link is older than 3 days, was already used, or the address was copied incompletely. Ask for a new link. |
| Photo upload says `No file was submitted` | You sent JSON, or you set `Content-Type` by hand. Use `FormData` and leave `Content-Type` alone. |
| Photo upload says `too large` or `at most 5 photos` | The limits in the backend `.env` (`MAX_PHOTO_SIZE_MB`, `MAX_PHOTOS_PER_ITEM`). Check them in React before sending. |
| Photos do not show | Use the full address from the `image` field. The backend serves photos only while `DEBUG=True` (see the README for deployment). |
| `.env` changes in React are ignored | Restart the React dev server. |
