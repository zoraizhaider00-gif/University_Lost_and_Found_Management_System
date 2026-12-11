import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, parseErrors } from "../api";
import AuthLayout from "../components/AuthLayout";
import Icon from "../components/Icon";
import { Alert, PasswordField, Spinner } from "../components/ui";
import { useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";

const REDIRECT_SECONDS = 5;

// The page that the link in the "Reset your password" e-mail opens:
//   /reset-password?uid=...&token=...
// It first asks the backend whether the link is still usable (not expired, not used yet).
export default function ResetPassword() {
  usePageTitle("Reset your password");
  const [params] = useSearchParams();
  const uid = params.get("uid");
  const token = params.get("token");
  const navigate = useNavigate();
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({ password: "", confirm: "" }, clearField);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  // "checking" -> "ok" or "invalid"
  const [link, setLink] = useState(uid && token ? "checking" : "invalid");
  const [linkError, setLinkError] = useState("");

  useEffect(() => {
    if (!uid || !token) return undefined;
    const controller = new AbortController();
    api("/auth/password-reset/validate/", { method: "POST", body: { uid, token }, signal: controller.signal })
      .then(() => setLink("ok"))
      .catch((error) => {
        if (error.name === "AbortError") return;
        const { general } = parseErrors(error);
        setLinkError(general[0] || "");
        setLink(error.status === 0 ? "ok" : "invalid"); // server unreachable: let the form report it
      });
    return () => controller.abort();
  }, [uid, token]);

  // After a successful change, go to the login page by itself.
  useEffect(() => {
    if (!done) return undefined;
    const timer = setTimeout(() => navigate("/login", { replace: true }), REDIRECT_SECONDS * 1000);
    return () => clearTimeout(timer);
  }, [done, navigate]);

  async function onSubmit(event) {
    event.preventDefault();
    const fields = {};
    if (values.password.length < 8) fields.password = ["The password needs at least 8 characters."];
    if (!values.confirm) fields.confirm = ["Enter the new password again."];
    else if (values.confirm !== values.password) fields.confirm = ["The two passwords do not match."];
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
      const parsed = parseErrors(error);
      if (!parsed.fields.password && error.status === 400 && parsed.general.length) {
        setLinkError(parsed.general[0]); // the link stopped working meanwhile
        setLink("invalid");
      } else {
        setErrors(parsed);
        focusFirstError(formRef.current);
      }
    } finally {
      setBusy(false);
    }
  }

  if (link === "checking") {
    return (
      <AuthLayout center>
        <Spinner label="Checking your link…" />
      </AuthLayout>
    );
  }

  if (link === "invalid") {
    return (
      <AuthLayout center>
        <span className="big-icon danger"><Icon name="alert" size={30} /></span>
        <h1 className="auth-title">This link cannot be used</h1>
        <p>
          {linkError ||
            "The link is incomplete. Open the whole link from the e-mail, or ask for a new one."}
        </p>
        <Link className="btn btn-primary btn-block" to="/forgot-password">Ask for a new link</Link>
        <Link to="/login">Back to Login</Link>
      </AuthLayout>
    );
  }

  if (done) {
    return (
      <AuthLayout center>
        <span className="big-icon success"><Icon name="check-circle" size={30} /></span>
        <h1 className="auth-title">Password changed</h1>
        <p>{done}</p>
        <p className="hint">Taking you to the login page in {REDIRECT_SECONDS} seconds…</p>
        <Link className="btn btn-primary btn-block" to="/login" replace>Go to Login</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Reset Your Password</h1>
      <p className="auth-sub">Choose a new password. You will be logged out on every device.</p>
      {errors.general.map((text) => (
        <Alert kind="error" key={text}>{text}</Alert>
      ))}
      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <PasswordField label="New Password" name="password" autoComplete="new-password" required icon="lock"
          hint="At least 8 characters. Not a common password and not only digits."
          value={values.password} onChange={onChange} error={firstError(errors, "password")} />
        <PasswordField label="Confirm New Password" name="confirm" autoComplete="new-password" required icon="lock"
          value={values.confirm} onChange={onChange} error={firstError(errors, "confirm")} />
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Saving…</> : "Reset Password"}
        </button>
      </form>
      <p className="form-footer"><Link to="/login">Back to Login</Link></p>
    </AuthLayout>
  );
}
