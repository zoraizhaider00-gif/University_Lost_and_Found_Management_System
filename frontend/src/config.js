// Settings of the front end. Change them in the ".env" file (see ".env.example").

// The Django backend API.
export const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api").replace(/\/+$/, "");

// The Django admin panel lives on the same server: http://127.0.0.1:8000/admin/
export const ADMIN_URL = import.meta.env.VITE_ADMIN_URL || `${API_URL.replace(/\/api$/, "")}/admin/`;

// These three match the backend's .env file. The backend always checks them as well;
// here they only give the user a quicker and friendlier message.
export const EMAIL_DOMAIN = import.meta.env.VITE_UNIVERSITY_EMAIL_DOMAIN || "student.uol.edu.pk";
export const MAX_PHOTO_SIZE_MB = Number(import.meta.env.VITE_MAX_PHOTO_SIZE_MB || 5);
export const MAX_PHOTOS_PER_ITEM = Number(import.meta.env.VITE_MAX_PHOTOS_PER_ITEM || 5);

// "Continue with Google": the OAuth 2.0 Client ID from Google Cloud Console.
// It must be the same as GOOGLE_CLIENT_ID in the backend's .env. Empty = switched off.
export const GOOGLE_CLIENT_ID = (import.meta.env.VITE_GOOGLE_CLIENT_ID || "").trim();
