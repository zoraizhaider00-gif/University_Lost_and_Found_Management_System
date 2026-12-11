# API Documentation

The backend is a JSON REST API. While you develop, its address is:

```
http://127.0.0.1:8000/api
```

Every example below was produced by running the real backend (MySQL 8).

---

## 1. The basics

| Topic | Rule |
|---|---|
| **Format** | Requests and responses are JSON. Some endpoints receive files, so they use `multipart/form-data` (the format of a web form with file inputs): *report an item with photos*, *change a report's photos* and *submit a claim*. |
| **Logging in** | Call `login` once to get a **token**. Send it with every other request in this header: `Authorization: Token <your token>`. Only the endpoints marked "Anyone" work without it. |
| **Trailing slash** | Every URL ends with `/`. Without it Django redirects a GET request and a POST request fails. |
| **Dates** | Dates are `YYYY-MM-DD` (`2026-11-28`). Date-times are ISO 8601 with the Pakistan time zone (`2026-11-30T17:25:33+05:00`). |
| **Photos** | A photo field contains the full web address, for example `http://127.0.0.1:8000/media/items/2026/11/3f2a9c...e9.jpg`. Use it directly as an image `src`. Every uploaded photo gets a random file name; the original file name is not kept. |
| **Pages** | The lists of items and claims come in pages (section 2). The category and location lists are plain arrays. |
| **Photo limits** | One photo can be at most **5 MB** and one report can have at most **5 photos**. Both numbers are set in the backend's `.env` file (`MAX_PHOTO_SIZE_MB`, `MAX_PHOTOS_PER_ITEM`). |
| **Who can call what** | **User** = anyone logged in. **Staff** = a user whose "Staff status" is ticked in the admin panel (the login response shows `"is_staff": true`). |

### Endpoint summary

| Method | URL | Who | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Anyone | Create an account (it can log in at once) |
| POST | `/api/auth/login/` | Anyone | Log in with e-mail and password and get a token (single step) |
| POST | `/api/auth/logout/` | User | Log out (the token is deleted) |
| POST | `/api/auth/password-reset/` | Anyone | E-mail a password reset link |
| POST | `/api/auth/register/check-email/` | Anyone | Step 1 of registration: `{ email }` → 200 `{ email }` if it is a free university address, else 400 |
| POST | `/api/auth/google/` | Anyone | Continue with Google: `{ credential }` (Google ID token) → `{ token, user, created }`; 503 if `GOOGLE_CLIENT_ID` is not set |
| POST | `/api/auth/password-reset/validate/` | Anyone | `{ uid, token }` → 200 if the link is still usable, else 400 (invalid, expired or already used) |
| POST | `/api/auth/password-reset/confirm/` | Anyone | Set a new password with the link from the e-mail (one use; it then stops working) |
| GET | `/api/categories/` | User | Categories for drop-downs |
| GET | `/api/locations/` | User | Locations for drop-downs |
| POST | `/api/items/` | User | Report a lost or found item (with photos) |
| GET | `/api/items/` | User | Approved lost reports, for Search Items (filters: category, location, date, keyword) |
| GET | `/api/items/?item_type=found` | User | Approved found reports only (same filters). `item_type=all` lists lost and found together; the Search Items page uses it |
| GET | `/api/items/mine/` | User | My own reports and their status |
| GET | `/api/items/moderation/` | Staff | Reports by status, for the Approve Reports page |
| POST | `/api/items/<id>/approve/`, `/unlist/`, `/close/` | Staff | Approve, hide again, or close (reject) a report |
| GET | `/api/items/<id>/` | User | One item |
| PUT, PATCH | `/api/items/<id>/` | The reporter | Change my own report |
| DELETE | `/api/items/<id>/` | The reporter | Delete my own report |
| POST | `/api/claims/` | User | Submit a claim for a found item |
| GET | `/api/claims/mine/` | User | My own claims and their status |
| GET | `/api/claims/<id>/` | Owner of the claim or Staff | One claim |
| GET | `/api/claims/` | Staff | All claims, to verify them (`?status=`) |
| POST | `/api/claims/<id>/review/` | Staff | Start checking a claim (`under_review`) |
| POST | `/api/claims/<id>/approve/` | Staff | Approve a claim: the item is closed and a return record is created |
| POST | `/api/claims/<id>/reject/` | Staff | Reject a claim |
| POST | `/api/claims/<id>/complete/` | Staff | Record that the item was handed over (`completed`) |
| GET | `/api/returns/`, `/api/returns/<id>/` | Staff | Item return records (`?status=pending\|completed`) |
| GET | `/api/notifications/` | User | My notifications (`?unread=true`) |
| GET | `/api/notifications/unread-count/` | User | How many are unread |
| POST | `/api/notifications/<id>/read/` | User | Mark one as read |
| POST | `/api/notifications/read-all/` | User | Mark all as read |
| GET | `/api/activity-logs/` | Staff | Admin activity log (`?action=`, `?target_type=`) |
| POST / PATCH / DELETE | `/api/categories/`, `/api/locations/` | Staff | Add, rename, delete a category or location |
| GET | `/api/users/` | Staff | Every account (`?search=`, `?role=user|admin`, `?status=active|disabled`) |
| POST | `/api/users/<id>/deactivate/`, `/activate/` | Staff | Disable or enable an account (disabling logs it out everywhere) |
| POST | `/api/users/<id>/make-admin/`, `/remove-admin/` | Superuser | Give or remove administrator rights |

### Status values

| Item `status` | Meaning |
|---|---|
| `pending` | Waiting for an admin to review the report. Not searchable. |
| `listed` | Approved by an admin. Searchable. |
| `closed` | A claim on it was approved (returned or being handed over), or closed by an admin. Not searchable. |

| Claim `status` | Meaning |
|---|---|
| `pending` | Just submitted, waiting for an admin. |
| `under_review` | An admin is checking it. |
| `approved` | Ownership confirmed. The item is closed and waits to be handed over. |
| `rejected` | Rejected by an admin (or automatically, when another claim for the same item was approved). |
| `completed` | The item was handed over to the claimant. |

| Return record `status` | Meaning |
|---|---|
| `pending` | Awaiting hand-over (created when the claim is approved) |
| `completed` | Returned; `return_date` is set |

### The item object

Used by every item endpoint.

| Field | Meaning |
|---|---|
| `id` | Item number |
| `item_type` | `"lost"` or `"found"` |
| `title` | Item name, e.g. "Black leather wallet" (at most 120 characters; can be empty on old reports) |
| `category` / `category_name` | Category id and its name |
| `location` / `location_name` | Location id and its name |
| `date` | The date the item was lost or found |
| `description` | Text description |
| `identifying_features` | Private details (serial number, hidden marks...). **Only sent to the reporter and to staff**; other users do not get this field at all |
| `status` | `pending`, `listed` or `closed` |
| `created_at`, `updated_at` | When the report was made and last changed |
| `reporter` | Id of the user who made the report (compare it with `user.id` from login to know "this is mine") |
| `photos` | List of `{ "id", "image" }`. Empty when there are no photos |

### The claim object

Used by every claim endpoint.

| Field | Meaning |
|---|---|
| `id` | Claim number |
| `item` | Id of the claimed item |
| `item_details` | Short summary of the item: `id`, `item_type`, `title`, `category_name`, `location_name`, `date`, `status` |
| `claimant` | `{ "id", "email", "full_name", "student_id" }` of the person who claimed |
| `proof` | Written proof |
| `proof_photo` | Web address of the proof photo |
| `status` | `pending`, `under_review`, `approved`, `rejected` or `completed` |
| `admin_remarks` | The admin's note to the claimant (empty if none) |
| `created_at`, `updated_at` | When the claim was submitted and last changed |
| `reviewed_at` | When an admin decided (`null` before approve / reject) |
| `return_record` | `null`, or `{ "id", "status", "return_date", "remarks" }` once the claim is approved |

### Error responses

| Code | When | Body |
|---|---|---|
| 400 | Bad data | `{ "field_name": ["message", ...] }`, or `{ "non_field_errors": [...] }`, or `{ "detail": "..." }` |
| 401 | No token, or a wrong token | `{ "detail": "Authentication credentials were not provided." }` or `{ "detail": "Invalid token." }` |
| 403 | Logged in but not allowed (for example a normal user calling a staff endpoint) | `{ "detail": "You do not have permission to perform this action." }` |
| 404 | The record does not exist, you are not allowed to see it, or the page number does not exist | `{ "detail": "No Item matches the given query." }` or `{ "detail": "Invalid page." }` |
| 429 | Too many login / register / password requests from one computer in a short time (`AUTH_THROTTLE_RATE`, 20 a minute by default) | `{ "detail": "Request was throttled. Expected available in 42 seconds." }` |

---

## 2. Pages

These lists come in pages: `GET /api/items/`, `GET /api/items/mine/`, `GET /api/claims/mine/` and `GET /api/claims/` (staff).

Ask for another page with `?page=2`. The number of items per page is `PAGE_SIZE` in the backend's `.env` file (10 by default).

```
GET /api/items/?page=2
```

```json
{
  "count": 13,
  "next": null,
  "previous": "http://127.0.0.1:8000/api/items/",
  "results": [
    { "id": 3, "item_type": "found", "...": "one item object" },
    { "id": 2, "item_type": "lost", "...": "one item object" },
    { "id": 1, "item_type": "found", "...": "one item object" }
  ]
}
```

| Field | Meaning |
|---|---|
| `count` | How many items match in total (all pages) |
| `next` | The full address of the next page, or `null` on the last page. It keeps your filters |
| `previous` | The full address of the previous page, or `null` on the first page |
| `results` | The items of this page (up to `PAGE_SIZE`) |

A page number that does not exist (`?page=3` when there are only 2 pages, or `?page=abc`) answers `404` with `{ "detail": "Invalid page." }`. When nothing matches, `count` is `0` and `results` is `[]`.

---

## 3. Authentication

### POST `/api/auth/register/`

**Purpose:** create an account. **Authentication:** none.

The account is created and is ready to use: the user logs in with `login` using the same e-mail and password. No e-mail is sent and there is no verification step. (The React app calls `login` itself right after a successful registration.)

**Request** (JSON)

| Field | Required | Rule |
|---|---|---|
| `email` | yes | Must end with `@student.uol.edu.pk`. Letter case is ignored. Must not be used already. |
| `full_name` | yes | Up to 150 characters. |
| `password` | yes | Django's password rules: at least 8 characters, not too common, not only digits, not too similar to the name or email. |
| `student_id` | no | Student / university ID, 3–30 letters, digits or `-`. Saved in capitals. Must not be used by another account. |
| `phone_number` | no | Digits, spaces, `-`, optional leading `+` (8–20 characters). |

```json
{
  "email": "70123456@student.uol.edu.pk",
  "full_name": "Ayesha Khan",
  "password": "Str0ng!Pass#2026",
  "student_id": "FA22-BSCS-101",
  "phone_number": "+92 300 1234567"
}
```

**Response `201 Created`**

```json
{
  "id": 2,
  "email": "70123456@student.uol.edu.pk",
  "full_name": "Ayesha Khan",
  "student_id": "FA22-BSCS-101",
  "phone_number": "+92 300 1234567"
}
```

**Errors `400`**

```json
{ "email": ["Only university email addresses ending with @student.uol.edu.pk can register."] }
```
```json
{ "email": ["An account with this email already exists."] }
```
```json
{ "password": ["This password is too common.", "This password is entirely numeric."] }
```
```json
{ "email": ["This field is required."], "full_name": ["This field is required."], "password": ["This field is required."] }
```

---

### POST `/api/auth/login/`

**Purpose:** check the e-mail and password and return the user's token. This is the only login step: there is no one-time code, SMS or e-mail verification. **Authentication:** none.

**Request** (JSON): `email`, `password`.

```json
{ "email": "70123456@student.uol.edu.pk", "password": "Str0ng!Pass#2026" }
```

**Response `200 OK`**

```json
{
  "token": "3f095976a73d8624aadbb227005207cd0c2572a9",
  "user": {
    "id": 2,
    "email": "70123456@student.uol.edu.pk",
    "full_name": "Ayesha Khan",
    "is_staff": false,
    "role": "user",
    "student_id": "FA22-BSCS-101",
    "phone_number": "+92 300 1234567",
    "date_joined": "2026-12-08T23:33:10.120034+05:00"
  }
}
```

A user always gets the same token (logging in again returns it again) until the user logs out or resets the password.

**Error `400`** (wrong password, unknown email or deactivated account)

```json
{ "non_field_errors": ["Incorrect email or password."] }
```

The answer is the same for a wrong password and an unknown e-mail, so nobody can find out which addresses have accounts.

**Error `429`** (too many login attempts from the same computer in a minute, see `AUTH_THROTTLE_RATE`)

```json
{ "detail": "Request was throttled. Expected available in 42 seconds." }
```

---

### POST `/api/auth/logout/`

**Purpose:** log out. The user's token is deleted, so it never works again (this logs the user out of every device). **Authentication:** user. **Request data:** none (empty body).

**Response `204 No Content`** (no body). Calling the API with the old token now answers `401` `{ "detail": "Invalid token." }`. The next login creates a new token.

---

### POST `/api/auth/password-reset/`

**Purpose:** e-mail a link that lets the user choose a new password. **Authentication:** none.

**Request** (JSON): `email`.

```json
{ "email": "70123456@student.uol.edu.pk" }
```

**Response `200 OK`**: always the same answer, whether or not the account exists. The e-mail is sent only when the account exists and is active.

```json
{ "detail": "If an account with this e-mail address exists, a password reset link has been sent." }
```

The e-mail contains a link to a **page of your React app**, for example:

```
http://localhost:3000/reset-password?uid=Mg&token=dizy5k-104494023b778619ce9cb4ff197bfe69
```

The address comes from `FRONTEND_URL` in the backend's `.env` file. The React page reads `uid` and `token` from the address and sends them, with the new password, to `password-reset/confirm`. A link works for 3 days and only once.

---

### POST `/api/auth/password-reset/confirm/`

**Purpose:** save the new password. **Authentication:** none.

**Request** (JSON)

| Field | Required | Rule |
|---|---|---|
| `uid` | yes | From the link |
| `token` | yes | From the link |
| `password` | yes | The new password. Same rules as at registration |

```json
{ "uid": "Mg", "token": "dizy5k-104494023b778619ce9cb4ff197bfe69", "password": "An0ther!Pass#2027" }
```

**Response `200 OK`**

```json
{ "detail": "Your password has been changed. You can now log in." }
```

The password is changed, and everyone who was logged in with the old password is logged out. A link can be used **once**.

**Errors `400`**

```json
{ "non_field_errors": ["This password reset link is invalid or has expired."] }
```
```json
{ "password": ["The password is too similar to the email.", "This password is too common.", "This password is entirely numeric."] }
```

A refused weak password does not use up the link: the user can send another password with the same link.

---

## 4. Categories and locations

The lists are stored in MySQL and managed by staff on the website (admin dashboard → **Categories** / **Locations**) or in the admin panel. The migrations add 8 categories and, into an empty table, 8 starter locations. React loads both lists every time a report form or search page opens, so a location the admin has just added appears at once. It sends the **id** when reporting or searching. They are plain arrays (no pages).

### GET `/api/categories/`   and   GET `/api/locations/`

**Authentication:** user. **Request data:** none. Sorted A to Z.

**Response `200 OK`** (`/api/categories/`)

```json
[
  { "id": 3, "name": "Keys" },
  { "id": 2, "name": "Phone" },
  { "id": 1, "name": "Wallet" }
]
```

`/api/locations/` has the same shape:

```json
[
  { "id": 2, "name": "Cafeteria" },
  { "id": 3, "name": "Computer Lab" },
  { "id": 1, "name": "Library" }
]
```

**Staff:** `?details=true` adds `report_count` (how many reports use it), `created_at` and `updated_at` to every row. The website's Categories and Locations pages use it.

### POST, PATCH, DELETE `/api/categories/` and `/api/locations/`   (staff: manage the lists)

**Authentication:** staff (`403` for other users). Every change is written to the admin activity log.

| Request | Body | Result |
|---|---|---|
| `POST /api/locations/` | `{ "name": "Engineering Block" }` | `201` with the new row. Extra spaces are removed |
| `PATCH /api/locations/<id>/` | `{ "name": "Engineering Block A" }` | `200` with the renamed row. Reports that use it show the new name |
| `DELETE /api/locations/<id>/` | none | `204` |

**Errors:** `400 { "name": ["'main gate' already exists."] }` (names are unique, capital letters ignored), `400 { "name": ["Enter a name."] }`, `400 { "detail": "'Main Library' is used by 2 report(s), so it cannot be deleted. Rename it instead." }`.

---

## 5. Items

### POST `/api/items/`

**Purpose:** report a lost item or a found item, with optional photos. **Authentication:** user.

The new report always starts as `pending`. It becomes searchable when an admin approves it.

**Request** (`multipart/form-data`; plain JSON also works when you send no photos)

| Field | Required | Rule |
|---|---|---|
| `item_type` | yes | `lost` or `found` |
| `category` | yes | Id from `/api/categories/` |
| `location` | yes | Id from `/api/locations/` |
| `date` | yes | `YYYY-MM-DD`, the day it was lost or found. Cannot be in the future. |
| `description` | yes | Text, at most 2000 characters |
| `title` | no | Item name, at most 120 characters (the website asks for it) |
| `identifying_features` | no | Private details, at most 1000 characters. Shown only to the reporter and staff |
| `uploaded_photos` | no | Image files, at most 5, each at most 5 MB. **Repeat the field once per file** to send several photos. |

`status` and `reporter` cannot be chosen by the user; they are ignored if sent.

Example with curl:

```bash
curl -X POST http://127.0.0.1:8000/api/items/ \
  -H "Authorization: Token 3f095976a73d8624aadbb227005207cd0c2572a9" \
  -F item_type=found -F category=1 -F location=1 -F date=2026-12-01 \
  -F "description=Black leather wallet found near the reading hall" \
  -F "uploaded_photos=@img1.jpg" -F "uploaded_photos=@img2.jpg"
```

**Response `201 Created`**

```json
{
  "id": 1,
  "item_type": "found",
  "category": 1,
  "category_name": "Wallet",
  "location": 1,
  "location_name": "Library",
  "date": "2026-12-01",
  "description": "Black leather wallet found near the reading hall",
  "status": "pending",
  "created_at": "2026-12-03T06:04:01.774521+05:00",
  "reporter": 2,
  "photos": [
    { "id": 1, "image": "http://127.0.0.1:8000/media/items/2026/12/img1.jpg" },
    { "id": 2, "image": "http://127.0.0.1:8000/media/items/2026/12/img2.jpg" }
  ]
}
```

With no photos, `"photos": []`.

**Errors `400`** (nothing is saved when any field or photo is wrong)

```json
{
  "item_type": ["\"stolen\" is not a valid choice."],
  "category": ["Invalid pk \"99\" - object does not exist."],
  "location": ["This field is required."],
  "date": ["The date cannot be in the future."],
  "description": ["This field is required."]
}
```

Photo problems are reported under `uploaded_photos`:

```json
{ "uploaded_photos": ["A report can have at most 5 photos."] }
```
```json
{ "uploaded_photos": { "0": ["The photo is too large. The maximum size is 5 MB."] } }
```
```json
{ "uploaded_photos": { "0": ["Upload a valid image. The file you uploaded was either not an image or a corrupted image."] } }
```

The number in `{ "0": ... }` is the position of the bad file in your upload (the first file is `0`).

---

### GET `/api/items/`   (search and filter)

**Purpose:** list the items that an admin has approved (`listed`), **one kind at a time**. **Authentication:** user.

* `GET /api/items/` returns approved **lost** reports only. The website's **Search Items** page uses it.
* `GET /api/items/?item_type=found` returns approved **found** reports only. `item_type=all` returns both kinds; the website's **Search Items** page sends it by default and has a Type filter. Owners open a found item there and claim it.

Found reports are never mixed into the first list, whatever the other filters are. Pending and closed items never appear in either list. Newest first. The answer comes in pages (section 2).

**Request data** (query string, all optional, can be combined)

| Parameter | Meaning |
|---|---|
| `category` | Category id |
| `location` | Location id |
| `date` | One exact day, `YYYY-MM-DD` (the date the item was lost or found) |
| `item_type` | `lost` (the default when left out) or `found` |
| `keyword` | Words to look for, up to 100 characters. **Every word** must appear somewhere in the description, the category name or the location name. Capital letters do not matter. |

An empty value (`?category=&keyword=`) is ignored. Any other parameter is ignored.

```
GET /api/items/?category=1&location=1&date=2026-12-01&item_type=found&keyword=black wallet
```

`keyword=black wallet` finds an item whose description says "Black leather wallet" and also an item in the category "Wallet" whose description says "Black backpack": each word only has to appear somewhere in those three texts.

**Response `200 OK`**: a page (section 2) of item objects.

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 1,
      "item_type": "found",
      "category": 1,
      "category_name": "Wallet",
      "location": 1,
      "location_name": "Library",
      "date": "2026-12-01",
      "description": "Black leather wallet found near the reading hall",
      "status": "listed",
      "created_at": "2026-12-03T06:04:01.774521+05:00",
      "reporter": 2,
      "photos": [
        { "id": 1, "image": "http://127.0.0.1:8000/media/items/2026/12/img1.jpg" },
        { "id": 2, "image": "http://127.0.0.1:8000/media/items/2026/12/img2.jpg" }
      ]
    }
  ]
}
```

**Errors `400`** (a filter value is wrong)

```json
{ "date": ["Date has wrong format. Use one of these formats instead: YYYY-MM-DD."] }
```
```json
{ "item_type": ["\"stolen\" is not a valid choice."] }
```

---

### GET `/api/items/mine/`

**Purpose:** the logged-in user's own reports with their status (item status tracking). **Authentication:** user. **Request data:** none (`?page=` only).

**Response `200 OK`**: a page (section 2) of item objects, all statuses (`pending`, `listed`, `closed`), newest first.

---

### GET `/api/items/<id>/`

**Purpose:** one item. **Authentication:** user. **Request data:** none.

* A `listed` item can be opened by any logged-in user.
* A `pending` or `closed` item can only be opened by the user who reported it, or by staff. Everyone else gets `404`.

**Response `200 OK`**: one item object. **Error `404`:** `{ "detail": "No Item matches the given query." }`

---

### PUT and PATCH `/api/items/<id>/`   (change my report)

**Purpose:** change a report. `PATCH` sends only the fields to change. `PUT` sends all the required fields (`item_type`, `category`, `location`, `date`, `description`). **Authentication:** the user who made the report.

Rules:

* Only the **reporter** can change a report. Staff use the admin panel.
* A report can be changed only while it is `pending` or `listed`, **and nobody has claimed it yet**. A closed report, or a report with a claim, is locked.
* Changing a `listed` report sends it back to `pending`, so an admin approves the new version before it can be searched again.
* `item_type` cannot be changed. Delete the report and make a new one.
* `status` and `reporter` cannot be changed.

**Request** (JSON, or `multipart/form-data` when you add photos)

| Field | Meaning |
|---|---|
| `category`, `location`, `date`, `description` | The new values (same rules as when reporting) |
| `item_type` | Must be the same value as now (or left out with `PATCH`) |
| `uploaded_photos` | New photos to add (files; repeat the field) |
| `remove_photos` | Ids of photos to remove (repeat the field, or a JSON list). They must belong to this report |

The photo limit counts the photos that stay plus the new ones: a report with 4 photos can remove 1 and add 2 (4 - 1 + 2 = 5).

```bash
# change the description (JSON)
curl -X PATCH http://127.0.0.1:8000/api/items/1/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"description": "Black leather wallet with a red stitched edge, found near the reading hall"}'

# remove photo 1 and add a new photo (multipart)
curl -X PATCH http://127.0.0.1:8000/api/items/1/ \
  -H "Authorization: Token <token>" \
  -F remove_photos=1 -F "uploaded_photos=@new.jpg"
```

**Response `200 OK`**: the item object after the change. The photo files that were removed are also deleted from the server.

```json
{
  "id": 1,
  "item_type": "found",
  "category": 1,
  "category_name": "Wallet",
  "location": 1,
  "location_name": "Library",
  "date": "2026-12-01",
  "description": "Black leather wallet with a red stitched edge, found near the reading hall",
  "status": "pending",
  "created_at": "2026-12-03T06:04:01.774521+05:00",
  "reporter": 2,
  "photos": [
    { "id": 2, "image": "http://127.0.0.1:8000/media/items/2026/12/img2.jpg" },
    { "id": 3, "image": "http://127.0.0.1:8000/media/items/2026/12/proof.jpg" }
  ]
}
```

**Errors**

| Code | Body | Reason |
|---|---|---|
| 400 | `{ "detail": "This report can no longer be changed or deleted, because it is closed or someone has already claimed it." }` | The report is locked |
| 400 | `{ "item_type": ["The type of a report cannot be changed. Delete the report and make a new one."] }` | `item_type` was different |
| 400 | `{ "remove_photos": ["Photo 999 does not belong to this report."] }` | Wrong photo id |
| 400 | `{ "uploaded_photos": ["A report can have at most 5 photos."] }` | Too many photos |
| 400 | other field errors | Same as when reporting |
| 401 | `{ "detail": "Authentication credentials were not provided." }` | Not logged in |
| 403 | `{ "detail": "You do not have permission to perform this action." }` | A listed report of someone else (also for staff) |
| 404 | `{ "detail": "No Item matches the given query." }` | No such report, or it is a pending or closed report of someone else |

---

### DELETE `/api/items/<id>/`

**Purpose:** delete my own report, with its photos. **Authentication:** the user who made the report. **Request data:** none.

The same rules as changing a report apply: only the reporter, only while `pending` or `listed`, and only when nobody has claimed it. The photo files are deleted from the server too.

**Response `204 No Content`** (no body).

**Errors:** the same as the change endpoint (`400` locked, `401`, `403`, `404`).

---

### GET `/api/items/moderation/`   (staff: reports to approve)

**Purpose:** the website's **Approve Reports** page. Lists reports of one status, lost and found together. **Authentication:** staff (`403` for other users).

| Parameter | Meaning |
|---|---|
| `status` | `pending` (the default, oldest first), `listed` or `closed` (newest first) |
| `item_type` | `lost` or `found` (optional) |
| `keyword` | Every word must appear in the item name, the description, or the reporter's name or e-mail |
| `page` | Page number (section 2) |

**Response `200 OK`:** a page of item objects. For staff every item object also has the private `identifying_features` and a `reporter_details` object: `{ "full_name": "Ali Raza", "email": "70000001@student.uol.edu.pk", "student_id": "70000001" }`. Normal users never receive `reporter_details`.

### POST `/api/items/<id>/approve/`, `/unlist/`, `/close/`   (staff: moderate a report)

**Purpose:** the same three actions as in the admin panel, with the same effect: the status changes, the action is written to the admin activity log, and the reporter gets a notification. **Authentication:** staff. **Request data:** none.

| Action | Allowed when the report is | New status |
|---|---|---|
| `approve` | `pending` | `listed` (it appears on Search Items) |
| `unlist` | `listed` | `pending` (hidden from the search again) |
| `close` | `pending` or `listed` | `closed` (used to reject a report) |

**Response `200 OK`:** the item object with its new status.

**Errors:** `400 { "detail": "Only a report that is waiting for approval can be approved." }` (wrong status; nothing changes), `401`, `403` (not staff), `404`.

---

## 6. Claims

A claim says "this found item is mine" and gives proof. Rules:

* Only a `listed` item of type `found` can be claimed.
* A user can claim an item only once.
* Several users can claim the same item.
* Once an item has a claim, its reporter can no longer change or delete it.
* An admin verifies each claim, optionally first moving it to `under_review`. When one claim for an item is **approved**, the item becomes `closed`, a return record is created, and every other waiting claim for it is **rejected** automatically. When a claim is **rejected**, the item stays `listed`. When the owner collects the item, the admin calls `complete`.
* The claimant and the reporter get notifications at every step; the claimant also gets an e-mail when the claim is approved, rejected or completed.

### POST `/api/claims/`

**Purpose:** submit a claim. **Authentication:** user.

**Request** (`multipart/form-data`, because of the photo)

| Field | Required | Rule |
|---|---|---|
| `item` | yes | Id of a listed found item |
| `proof` | yes | Written description that proves the item is yours |
| `proof_photo` | yes | An image file, at most 5 MB |

```bash
curl -X POST http://127.0.0.1:8000/api/claims/ \
  -H "Authorization: Token <token>" \
  -F item=1 \
  -F "proof=It has a red stitched edge" \
  -F "proof_photo=@proof.jpg"
```

**Response `201 Created`**

```json
{
  "id": 1,
  "item": 1,
  "item_details": {
    "id": 1,
    "item_type": "found",
    "title": "Brown wallet",
    "category_name": "Accessories",
    "location_name": "Library",
    "date": "2026-12-01",
    "status": "listed"
  },
  "claimant": { "id": 3, "email": "70234567@student.uol.edu.pk", "full_name": "Bilal Ahmed", "student_id": "FA22-BSCS-202" },
  "proof": "It has a red stitched edge",
  "proof_photo": "http://127.0.0.1:8000/media/claims/2026/12/5b0d8f3c2a9e4f7b8c1d6e2f3a4b5c6d.jpg",
  "status": "pending",
  "admin_remarks": "",
  "created_at": "2026-12-03T06:04:33.664202+05:00",
  "updated_at": "2026-12-03T06:04:33.664230+05:00",
  "reviewed_at": null,
  "return_record": null
}
```

**Errors `400`**

```json
{ "item": ["You can only claim a listed found item."] }
```
```json
{ "item": ["You have already submitted a claim for this item."] }
```
```json
{ "item": ["This is your own report, so you cannot claim it."] }
```
```json
{ "proof": ["Ensure this field has no more than 2000 characters."] }
```
```json
{ "proof_photo": ["No file was submitted."] }
```
```json
{ "proof_photo": ["The photo is too large. The maximum size is 5 MB."] }
```

---

### GET `/api/claims/mine/`

**Purpose:** the logged-in user's own claims and their status. **Authentication:** user. **Request data:** none (`?page=` only).

**Response `200 OK`**: a page (section 2) of claim objects, newest first.

---

### GET `/api/claims/<id>/`

**Purpose:** one claim. **Authentication:** the user who made the claim, or staff. Anyone else gets `404`.

**Response `200 OK`**: one claim object.

---

### GET `/api/claims/`

**Purpose:** all claims, so an admin can verify them. **Authentication:** staff only (`403` for normal users). **Request data:** `?status=` (optional: `pending`, `under_review`, `approved`, `rejected`, `completed`) and `?page=`.

**Response `200 OK`**: a page (section 2) of claim objects, newest first.

---

### The four staff actions on a claim

All four are `POST`, staff only, and accept an optional note that the claimant sees:

```json
{ "remarks": "Please collect it from the Student Affairs office with your student card." }
```

(`remarks` at most 1000 characters; send `{}` or nothing for no note. For `review`, `approve` and `reject` the note replaces the claim's `admin_remarks` (an empty note keeps the old one); for `complete` it is saved as the return record's `remarks`.) Each action is saved in the admin activity log.

| Action | Allowed when the claim is | What happens |
|---|---|---|
| `POST /api/claims/<id>/review/` | `pending` | Claim → `under_review`; the claimant is notified |
| `POST /api/claims/<id>/approve/` | `pending` or `under_review`, and the item is `listed` | All at once: claim → `approved` (admin and time saved); item → `closed`; a return record is created (`pending`); every other open claim for the item → `rejected` with the remark "Another claim for this item was approved."; the claimant and the auto-rejected claimants get notifications and e-mails; the reporter is notified |
| `POST /api/claims/<id>/reject/` | `pending` or `under_review` | Claim → `rejected` (admin and time saved); item stays `listed`; the claimant gets a notification and e-mail. Other claims are not touched |
| `POST /api/claims/<id>/complete/` | `approved` | Claim → `completed`; return record → `completed` with `return_date` and the admin as `verified_by`; the claimant (notification + e-mail) and the reporter are notified |

**Response `200 OK`**: the claim object, for example after `approve`:

```json
{
  "id": 1,
  "item": 1,
  "item_details": {
    "id": 1, "item_type": "found", "title": "Brown wallet", "category_name": "Accessories",
    "location_name": "Library", "date": "2026-12-01", "status": "closed"
  },
  "claimant": { "id": 3, "email": "70234567@student.uol.edu.pk", "full_name": "Bilal Ahmed", "student_id": "FA22-BSCS-202" },
  "proof": "It has a red stitched edge",
  "proof_photo": "http://127.0.0.1:8000/media/claims/2026/12/5b0d8f3c2a9e4f7b8c1d6e2f3a4b5c6d.jpg",
  "status": "approved",
  "admin_remarks": "Please collect it from the Student Affairs office with your student card.",
  "created_at": "2026-12-03T06:04:33.664202+05:00",
  "updated_at": "2026-12-03T06:05:10.450460+05:00",
  "reviewed_at": "2026-12-03T06:05:10.450421+05:00",
  "return_record": { "id": 1, "status": "pending", "return_date": null, "remarks": "" }
}
```

**Errors**

| Code | Body | Reason |
|---|---|---|
| 400 | `{ "detail": "Only a pending claim can be put under review." }` | `review` on a claim that is not `pending` |
| 400 | `{ "detail": "This claim has already been decided." }` | `approve` / `reject` on a claim that is already approved, rejected or completed |
| 400 | `{ "detail": "This item is not listed, so the claim cannot be approved." }` | The item was closed or moved back to pending by an admin |
| 400 | `{ "detail": "Only an approved claim can be marked as handed over." }` | `complete` on a claim that is not `approved` |
| 400 | `{ "remarks": ["Ensure this field has no more than 1000 characters."] }` | Note too long |
| 403 | `{ "detail": "You do not have permission to perform this action." }` | Not staff |
| 404 | `{ "detail": "No Claim matches the given query." }` | No such claim |

---

## 6a. Item returns (staff)

### GET `/api/returns/`   and   GET `/api/returns/<id>/`

**Purpose:** the hand-over records, one per approved claim. Read-only (they change only through `approve` and `complete`). **Authentication:** staff only. **Request data:** `?status=pending|completed`, `?page=`.

**Response `200 OK`** (a page of these, newest first):

```json
{
  "id": 1,
  "claim": 1,
  "item": 1,
  "item_details": { "id": 1, "item_type": "found", "title": "Brown wallet", "category_name": "Accessories", "location_name": "Library", "date": "2026-12-01", "status": "closed" },
  "claimant": { "id": 3, "email": "70234567@student.uol.edu.pk", "full_name": "Bilal Ahmed", "student_id": "FA22-BSCS-202" },
  "verified_by_email": "admin@uol.edu.pk",
  "status": "completed",
  "return_date": "2026-12-04T10:15:02.120034+05:00",
  "remarks": "Collected at the front desk; student card checked.",
  "created_at": "2026-12-03T06:05:10.452001+05:00",
  "updated_at": "2026-12-04T10:15:02.120101+05:00"
}
```

---

## 6b. Notifications

Every user sees **only their own** notifications. **Authentication:** user.

| Request | Result |
|---|---|
| `GET /api/notifications/` | A page of notifications, newest first. `?unread=true` gives only unread ones |
| `GET /api/notifications/unread-count/` | `{ "unread": 2 }` |
| `POST /api/notifications/<id>/read/` | Marks one as read; returns the notification |
| `POST /api/notifications/read-all/` | Marks all as read; returns `{ "marked_read": 5 }` |

A notification:

```json
{
  "id": 8,
  "notification_type": "claim_approved",
  "title": "Your claim has been approved",
  "message": "Hello Bilal Ahmed, ...",
  "item": 1,
  "claim": 1,
  "is_read": false,
  "read_at": null,
  "created_at": "2026-12-03T06:05:10.501234+05:00"
}
```

`notification_type` is one of `claim_submitted`, `claim_under_review`, `claim_approved`, `claim_rejected`, `item_status` (report approved / unlisted / closed, or matched), `item_returned`, `account` (the password reset e-mail). `item` and `claim` are `null` when the notification is not about one (the reporter's notifications never point to someone else's claim).

---

## 6c. Admin activity log (staff)

### GET `/api/activity-logs/`

**Purpose:** what admins did, newest first. Read-only. **Authentication:** staff only. **Request data:** `?action=`, `?target_type=` (e.g. `item`, `claim`, `itemreturn`, `location`), `?page=`.

```json
{
  "id": 4,
  "admin": 1,
  "admin_email": "admin@uol.edu.pk",
  "action": "claim_approved",
  "description": "Approved claim #1 by 70234567@student.uol.edu.pk for Brown wallet (item #1, Library, 01 December 2026); item closed; 0 other open claim(s) rejected.",
  "target_type": "claim",
  "target_id": 1,
  "created_at": "2026-12-03T06:05:10.460000+05:00"
}
```

`action` is one of `report_approved`, `report_unlisted`, `report_closed`, `claim_under_review`, `claim_approved`, `claim_rejected`, `return_completed`, `record_created`, `record_changed`, `record_deleted` (the last three come from the admin panel).

### Users (staff): `/api/users/`

**Purpose:** the website's **Users** page. **Authentication:** staff.

* `GET /api/users/` – a page of accounts, newest first: `id`, `full_name`, `email`, `student_id`, `phone_number`, `role`, `is_active`, `is_superuser`, `date_joined`, `last_login`, `report_count`, `claim_count`. Passwords are never sent. Filters: `search` (name, e-mail or student ID), `role` (`user` / `admin`), `status` (`active` / `disabled`).
* `POST /api/users/<id>/deactivate/` and `/activate/` – disable or enable the account. Disabling deletes its login tokens, so it is logged out everywhere at once.
* `POST /api/users/<id>/make-admin/` and `/remove-admin/` – give or remove administrator rights. **Superusers only.**

Each answers `200` with the updated user. They refuse with `403` and a `detail` message when: you change your own account; the account is a superuser (change those in the Django admin panel); a non-superuser changes a role or another administrator. Every change is written to the admin activity log.

---

## 7. What the e-mails say

The system sends four kinds of e-mail (none when registering or logging in). They are printed in the terminal while `EMAIL_BACKEND` is the console backend. Each one is also saved as a notification (`email_sent` tells whether sending worked). For the password reset e-mail, which contains a private link, the table keeps only a note, never the link.

**Claim approved** (to the claimant)

```
Subject: Your claim has been approved

Hello Bilal Ahmed,

Your claim for this item has been approved: Brown wallet (item #1, Library, 01 December 2026).

Note from the administrator: Please collect it from the Student Affairs office with your student card.
An administrator will arrange the hand-over with you. The claim is completed when the item has been handed over.

University Lost and Found
```

**Claim not approved** (to the claimant; also sent to claimants rejected automatically)

```
Subject: Your claim was not approved

Hello Sana Malik,

Your claim for this item was not approved: Brown wallet (item #1, Library, 01 December 2026).

Note from the administrator: Another claim for this item was approved.

University Lost and Found
```

**Item returned** (to the claimant, after `complete`)

```
Subject: Your item has been returned

Hello Bilal Ahmed,

Our records show that Brown wallet (item #1, Library, 01 December 2026) has been handed over to you. Your claim is now completed.

University Lost and Found
```

**Reset your password** (after `password-reset`)

```
Subject: Reset your password

Hello Ayesha Khan,

We received a request to reset your password. Open this link to choose a new one:
http://localhost:3000/reset-password?uid=Mg&token=dizy5k-104494023b778619ce9cb4ff197bfe69

If you did not ask for this, you can ignore this e-mail. Your password will not change.

University Lost and Found
```

The wording of the claim e-mails is in `claims/services.py` (function `send_decision_email`). The wording of the other two is in `accounts/emails.py`.
