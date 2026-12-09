import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { parseErrors } from "../api";
import { useAuth } from "../auth";
import AuthLayout from "../components/AuthLayout";
import Icon from "../components/Icon";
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
    if (!values.email.trim()) fields.email = ["Enter your e-mail address."];
    if (!values.password) fields.password = ["Enter your password."];
    if (Object.keys(fields).length) {
      setErrors({ fields, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      // One step: a correct e-mail and password log the user in. The page then
      // changes by itself to the dashboard (see GuestOnly in guards.jsx).
      await login(values.email.trim(), values.password);
    } catch (error) {
      setErrors(parseErrors(error));
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Welcome Back</h1>
      <p className="auth-sub">Sign in to your university account to continue.</p>

      {sessionExpired && <Alert kind="info">Your session has ended. Please log in again.</Alert>}
      {errors.general.map((message) => (
        <Alert kind="error" key={message}>{message}</Alert>
      ))}

      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="University Email Address" name="email" type="email" autoComplete="username" required
          icon="mail" placeholder={`you@${EMAIL_DOMAIN}`}
          value={values.email} onChange={onChange} error={firstError(errors, "email")} />
        <PasswordField label="Password" name="password" autoComplete="current-password" required
          icon="lock" placeholder="Enter your password"
          value={values.password} onChange={onChange} error={firstError(errors, "password")} />
        <p className="auth-row">
          <Link to="/forgot-password">Forgot Password?</Link>
        </p>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? (
            <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Logging in…</>
          ) : (
            <>Login <Icon name="arrow-right" size={18} /></>
          )}
        </button>
      </form>

      <p className="auth-divider">New to University Lost &amp; Found?</p>
      <Link className="btn btn-secondary btn-block auth-alt" to="/register">Create Account</Link>
    </AuthLayout>
  );
}
