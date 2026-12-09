import { API_URL } from "./config";

const TOKEN_KEY = "token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);

// The login state (auth.jsx) registers a function here. It runs when the backend
// says the token is no longer valid (answer 401), so the user is sent to the login page.
let onUnauthorized = null;
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

// What a failed request throws:
//   status: the HTTP status (0 when the server cannot be reached)
//   data:   the JSON the backend sent, for example { email: ["..."] } or { detail: "..." }
export class ApiError extends Error {
  constructor(status, data) {
    super(`Request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

/**
 * Talks to the backend.
 *   api("/items/", { query: { category: 1, page: 2 } })
 *   api("/auth/login/", { method: "POST", body: { email, password } })
 *   api("/items/", { method: "POST", body: formData })      // formData = new FormData()
 * Answers with the JSON of the response (null when there is no body).
 */
export async function api(path, { method = "GET", body, query, signal } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Token ${token}`;

  let payload;
  if (body instanceof FormData) {
    payload = body; // the browser sets the Content-Type itself, with the file boundary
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

  let response;
  try {
    response = await fetch(url, { method, headers, body: payload, signal });
  } catch (error) {
    if (error.name === "AbortError") throw error; // the page was left; nobody is waiting
    throw new ApiError(0, null); // the server cannot be reached
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && token && onUnauthorized) onUnauthorized();
    throw new ApiError(response.status, data);
  }
  return data;
}

const asList = (value) => (Array.isArray(value) ? value.map(String) : [String(value)]);

/**
 * Sorts the errors of a failed request, so a form can show them:
 *   fields:  { email: ["..."], password: ["..."] }   -> shown under each field
 *   general: ["..."]                                  -> shown at the top of the form
 */
export function parseErrors(error) {
  const fields = {};
  const general = [];
  const data = error?.data;

  if (!data || typeof data !== "object") {
    general.push(
      !error || error.status === 0 || error.status === undefined
        ? "Cannot reach the server. Check your connection and try again."
        : "Something went wrong. Please try again."
    );
    return { fields, general };
  }

  if (typeof data.detail === "string") general.push(data.detail);

  Object.entries(data).forEach(([key, value]) => {
    if (key === "detail" || key === "code") return;
    if (key === "non_field_errors") {
      general.push(...asList(value));
    } else if (value && typeof value === "object" && !Array.isArray(value)) {
      // Errors of a list of files come by position: { "0": ["..."] }
      fields[key] = Object.entries(value).flatMap(([index, messages]) =>
        asList(messages).map((message) => `Photo ${Number(index) + 1}: ${message}`)
      );
    } else {
      fields[key] = asList(value);
    }
  });
  return { fields, general };
}
