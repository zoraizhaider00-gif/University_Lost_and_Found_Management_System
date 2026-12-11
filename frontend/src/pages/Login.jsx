import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { parseErrors } from "../api";
import { useAuth } from "../auth";
import AuthLayout from "../components/AuthLayout";
import GoogleButton from "../components/GoogleButton";
import { Alert, Field, PasswordField } from "../components/ui";
import { EMAIL_DOMAIN } from "../config";
import { useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";

export default function Login() {
  usePageTitle("Log in");
  const { login, sessionExpired } = useAuth();
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({ email: "", password: "" }, clearField);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    const fields = {};
    const email = values.email.trim();
    if (!email) fields.email = ["Enter your e-mail address."];
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) fields.email = ["Enter a valid e-mail address."];
    if (!values.password) fields.password = ["Enter your password."];
    if (Object.keys(fields).length) {
      setErrors({ fields, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      // A correct e-mail and password log the user in. The page then changes
      // by itself to the dashboard (see GuestOnly in guards.jsx).
      await login(email, values.password);
    } catch (error) {
      setErrors(parseErrors(error));
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Welcome Back</h1>
      <p className="auth-sub">Log in to University Lost &amp; Found.</p>

      {sessionExpired && <Alert kind="info">Your session has ended. Please log in again.</Alert>}
      {errors.general.map((message) => (
        <Alert kind="error" key={message}>{message}</Alert>
      ))}

      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="Email Address" name="email" type="email" autoComplete="username" required
          icon="mail" placeholder={`you@${EMAIL_DOMAIN}`}
          value={values.email} onChange={onChange} error={firstError(errors, "email")} />
        <PasswordField label="Password" name="password" autoComplete="current-password" required
          icon="lock" placeholder="Enter your password"
          value={values.password} onChange={onChange} error={firstError(errors, "password")} />
        <p className="auth-row">
          <Link to="/forgot-password">Forgot Password?</Link>
        </p>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Logging in…</> : "Login"}
        </button>
      </form>

      <p className="auth-or">or</p>
      <GoogleButton />

      <p className="form-footer">
        Don&apos;t have an account? <Link to="/register">Create Account</Link>
      </p>
    </AuthLayout>
  );
}
