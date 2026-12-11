import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, parseErrors } from "../api";
import AuthLayout from "../components/AuthLayout";
import Icon from "../components/Icon";
import { Alert, Field } from "../components/ui";
import { EMAIL_DOMAIN } from "../config";
import { useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";

export default function ForgotPassword() {
  usePageTitle("Forgot your password?");
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({ email: "" }, clearField);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  async function onSubmit(event) {
    event.preventDefault();
    const email = values.email.trim();
    let problem = null;
    if (!email) problem = "Enter your e-mail address.";
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) problem = "Enter a valid e-mail address.";
    if (problem) {
      setErrors({ fields: { email: [problem] }, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      // The answer is the same whether or not the address has an account.
      const data = await api("/auth/password-reset/", { method: "POST", body: { email } });
      setMessage(data.detail);
    } catch (error) {
      setErrors(parseErrors(error));
    } finally {
      setBusy(false);
    }
  }

  if (message) {
    return (
      <AuthLayout center>
        <span className="big-icon success"><Icon name="mail" size={30} /></span>
        <h1 className="auth-title">Check your e-mail</h1>
        <p>{message}</p>
        <p className="hint">The link works for a limited time and can be used only once. Check your spam folder too.</p>
        <Link className="btn btn-primary btn-block" to="/login">Back to Login</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Forgot Your Password?</h1>
      <p className="auth-sub">Enter your registered email address to receive a password reset link.</p>
      {errors.general.map((text) => (
        <Alert kind="error" key={text}>{text}</Alert>
      ))}
      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="Email Address" name="email" type="email" autoComplete="email" required icon="mail"
          placeholder={`you@${EMAIL_DOMAIN}`}
          value={values.email} onChange={onChange} error={firstError(errors, "email")} />
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Sending…</> : "Send Reset Link"}
        </button>
      </form>
      <p className="form-footer"><Link to="/login">Back to Login</Link></p>
    </AuthLayout>
  );
}
