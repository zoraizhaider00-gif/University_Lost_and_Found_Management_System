// "2026-12-01" -> "1 Dec 2026"
export function formatDate(value) {
  if (!value) return "";
  const date = new Date(`${value}T00:00:00`);
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

// "2026-12-03T06:04:33+05:00" -> "3 Dec 2026, 06:04"
export function formatDateTime(value) {
  if (!value) return "";
  return new Date(value).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// Today as "YYYY-MM-DD" (used as the newest date a report can have).
export function todayISO() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

// Moves the keyboard focus to the first field that has an error.
export function focusFirstError(form) {
  setTimeout(() => form?.querySelector('[aria-invalid="true"]')?.focus(), 0);
}

export function pluralize(count, word, plural = `${word}s`) {
  return `${count} ${count === 1 ? word : plural}`;
}

// Sent on `window` when notifications were marked as read, so the bell in the top bar updates.
export const NOTIFICATIONS_CHANGED = "notifications-changed";

// The first message of a field's errors. (The errors of a field are always a list of messages.)
export const firstError = (errors, name) => errors.fields[name]?.[0];
