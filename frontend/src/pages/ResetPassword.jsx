import { useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, parseErrors } from "../api";
import AuthLayout from "../components/AuthLayout";
import Icon from "../components/Icon";
import { Alert, PasswordField } from "../components/ui";
import { useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";

// The page that the link in the "Reset your password" e-mail opens.
export default function ResetPassword() {
  usePageTitle("Choose a new password");
  const [params] = useSearchParams();
  const uid = params.get("uid");
  const token = params.get("token");
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({ password: "", confirm: "" }, clearField);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);

  async function onSubmit(event) {
    event.preventDefault();
    const fields = {};
    if (values.password.length < 8) fields.password = ["The password needs at least 8 characters."];
    if (values.confirm !== values.password) fields.confirm = ["The two passwords are not the same."];
    if (Object.keys(fields).length) {
      setErrors({ fields, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      const data = await api("/auth/password-reset/confirm/", {
        method: "POST",
        body: { uid, token, password: values.password },
      });
      setDone(data.detail);
    } catch (error) {
      setErrors(parseErrors(error));
      focusFirstError(formRef.current);
    } finally {
      setBusy(false);
    }
  }

  if (!uid || !token) {
    return (
      <AuthLayout center>
        <span className="big-icon danger"><Icon name="alert" size={30} /></span>
        <h1 className="auth-title">This link is incomplete</h1>
        <p>Open the whole link from the e-mail, or ask for a new one.</p>
        <Link className="btn btn-primary" to="/forgot-password">Ask for a new link</Link>
      </AuthLayout>
    );
  }

  if (done) {
    return (
      <AuthLayout center>
        <span className="big-icon success"><Icon name="check-circle" size={30} /></span>
        <h1 className="auth-title">Password changed</h1>
        <p>{done}</p>
        <Link className="btn btn-primary" to="/login">Log in</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Choose a new password</h1>
      <p className="auth-sub">You will be logged out everywhere and can log in with the new password.</p>
      {errors.general.map((text) => (
        <Alert kind="error" key={text}>
          {text} <Link to="/forgot-password">Ask for a new link</Link>
        </Alert>
      ))}
      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <PasswordField label="New password" name="password" autoComplete="new-password" required icon="lock"
          hint="At least 8 characters. Not a common password and not only digits."
          value={values.password} onChange={onChange} error={firstError(errors, "password")} />
        <PasswordField label="Repeat the new password" name="confirm" autoComplete="new-password" required icon="lock"
          value={values.confirm} onChange={onChange} error={firstError(errors, "confirm")} />
        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? "Saving…" : "Change password"}
        </button>
      </form>
    </AuthLayout>
  );
}
