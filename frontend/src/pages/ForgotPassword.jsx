import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, parseErrors } from "../api";
import AuthLayout from "../components/AuthLayout";
import Icon from "../components/Icon";
import { Alert, Field } from "../components/ui";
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
    if (!values.email.trim()) {
      setErrors({ fields: { email: ["Enter your e-mail address."] }, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      const data = await api("/auth/password-reset/", { method: "POST", body: { email: values.email.trim() } });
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
        <p className="hint">The link stops working after a few days and can be used once.</p>
        <Link className="btn btn-primary" to="/login">Back to log in</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Forgot your password?</h1>
      <p className="auth-sub">Enter your e-mail address and we will send you a link to choose a new password.</p>
      {errors.general.map((text) => (
        <Alert kind="error" key={text}>{text}</Alert>
      ))}
      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="University Email Address" name="email" type="email" autoComplete="email" required icon="mail"
          value={values.email} onChange={onChange} error={firstError(errors, "email")} />
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Sending…" : "Send the link"}
        </button>
      </form>
      <p className="form-footer"><Link to="/login">Back to log in</Link></p>
    </AuthLayout>
  );
}
