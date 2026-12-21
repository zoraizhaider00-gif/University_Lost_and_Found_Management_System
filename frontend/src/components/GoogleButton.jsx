import { useEffect, useRef, useState } from "react";
import { parseErrors } from "../api";
import { useAuth } from "../auth";
import { GOOGLE_CLIENT_ID } from "../config";

const SCRIPT_URL = "https://accounts.google.com/gsi/client";
let scriptPromise = null;

// Loads Google Identity Services once for the whole app.
function loadGoogleScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (!scriptPromise) {
    scriptPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = SCRIPT_URL;
      script.async = true;
      script.defer = true;
      script.onload = () => resolve();
      script.onerror = () => {
        scriptPromise = null; // try again next time
        reject(new Error("Google script could not be loaded"));
      };
      document.head.appendChild(script);
    });
  }
  return scriptPromise;
}

const GoogleMark = () => (
  <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
  </svg>
);

/**
 * "Continue with Google" (login and registration pages).
 *
 * Google draws its own button here (Google Identity Services). When the user picks
 * an account, Google gives us an ID token, which the backend checks with Google's
 * keys (POST /api/auth/google/) before logging the user in or creating the account.
 * After a successful sign-in the page changes to the dashboard by itself
 * (see GuestOnly in guards.jsx).
 *
 * Without VITE_GOOGLE_CLIENT_ID in frontend/.env, Google sign-in is not set up:
 * the button is shown switched off with a short explanation instead of pretending to work.
 */
export default function GoogleButton({ text = "continue_with" }) {
  const { loginWithGoogle } = useAuth();
  const slotRef = useRef(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  // Set while the backend is checking a Google token, so a second account pick
  // (or a double click) cannot send another sign-in request at the same time.
  const pendingRef = useRef(false);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return undefined;
    let cancelled = false;
    loadGoogleScript()
      .then(() => {
        if (cancelled || !slotRef.current) return;
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          ux_mode: "popup",
          callback: async ({ credential }) => {
            if (pendingRef.current) return;
            if (!credential) {
              setError("Google did not return a sign-in token. Please try again.");
              return;
            }
            pendingRef.current = true;
            setError("");
            setBusy(true);
            try {
              await loginWithGoogle(credential);
            } catch (err) {
              setError(parseErrors(err).general[0] || "Google sign-in failed. Please try again.");
              setBusy(false);
            } finally {
              pendingRef.current = false;
            }
          },
        });
        const width = Math.min(Math.max(slotRef.current.offsetWidth, 200), 400);
        window.google.accounts.id.renderButton(slotRef.current, {
          type: "standard", theme: "outline", size: "large", shape: "pill",
          text, logo_alignment: "left", width,
        });
      })
      .catch(() => { if (!cancelled) setUnavailable(true); });
    return () => { cancelled = true; };
  }, [loginWithGoogle, text]);

  if (!GOOGLE_CLIENT_ID) {
    return (
      <div className="google-area">
        <button type="button" className="google-off" disabled>
          <GoogleMark /> Continue with Google
        </button>
        <p className="google-note">Google sign-in has not been set up on this server yet.</p>
      </div>
    );
  }

  return (
    <div className="google-area" aria-busy={busy}>
      <div className={busy ? "google-slot is-busy" : "google-slot"} ref={slotRef} />
      {busy && <p className="google-note">Signing you in with Google…</p>}
      {unavailable && <p className="field-error" role="alert">Google sign-in could not be loaded. Check your internet connection.</p>}
      {error && <p className="field-error" role="alert">{error}</p>}
    </div>
  );
}
