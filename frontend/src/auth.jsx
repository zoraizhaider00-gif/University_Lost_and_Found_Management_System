import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setUnauthorizedHandler } from "./api";
import { clearLookupsCache } from "./hooks";

const TOKEN_KEY = "token";
const USER_KEY = "user";

const AuthContext = createContext(null);

function readUser() {
  try {
    return localStorage.getItem(TOKEN_KEY) ? JSON.parse(localStorage.getItem(USER_KEY)) : null;
  } catch {
    return null;
  }
}

// Keeps who is logged in: { id, email, full_name, is_staff } or null.
export function AuthProvider({ children }) {
  const [user, setUser] = useState(readUser);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [signedOut, setSignedOut] = useState(false); // the user pressed "Log out"

  const forget = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    clearLookupsCache();
    setUser(null);
  }, []);

  // Keeps the token and user the backend sent after a successful sign-in.
  const remember = useCallback((data) => {
    localStorage.setItem(TOKEN_KEY, data.token);
    localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    setUser(data.user);
    setSessionExpired(false);
    setSignedOut(false);
    return data.user;
  }, []);

  const login = useCallback(async (email, password) => {
    const data = await api("/auth/login/", { method: "POST", body: { email, password } });
    return remember(data);
  }, [remember]);

  // "Continue with Google": the backend checks Google's ID token, then logs the
  // user in (or creates the account) and answers like the normal login.
  const loginWithGoogle = useCallback(async (credential) => {
    const data = await api("/auth/google/", { method: "POST", body: { credential } });
    return remember(data);
  }, [remember]);

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout/", { method: "POST" }); // deletes the token on the server
    } catch {
      // The token may already be invalid. We forget it here in any case.
    }
    setSignedOut(true);
    forget();
  }, [forget]);

  // The backend refused our token: log out here too and say why on the login page.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      forget();
      setSessionExpired(true);
    });
  }, [forget]);

  // Another browser tab logged in or out.
  useEffect(() => {
    const onStorage = (event) => {
      if (event.key === TOKEN_KEY || event.key === USER_KEY) setUser(readUser());
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const value = useMemo(
    () => ({ user, isStaff: Boolean(user?.is_staff), login, loginWithGoogle, logout, sessionExpired, signedOut }),
    [user, login, loginWithGoogle, logout, sessionExpired, signedOut]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
