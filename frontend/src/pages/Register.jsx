import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, parseErrors } from "../api";
import { useAuth } from "../auth";
import AuthLayout from "../components/AuthLayout";
import GoogleButton from "../components/GoogleButton";
import Icon from "../components/Icon";
import { Alert, Field, PasswordField } from "../components/ui";
import { EMAIL_DOMAIN } from "../config";
import { useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";

const EMPTY_ERRORS = { fields: {}, general: [] };

// Registration in two steps:
//   1. the e-mail address (checked by the backend: university domain, not registered yet)
//   2. name and password (plus the optional student ID and phone), then the account is created.
// Or "Continue with Google" with a university Google account.
export default function Register() {
  usePageTitle("Create your account");
  const [email, setEmail] = useState(null); // set after step 1
  return email ? (
    <DetailsStep email={email} onChangeEmail={() => setEmail(null)} />
  ) : (
    <EmailStep onDone={setEmail} />
  );
}

function EmailStep({ onDone }) {
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({ email: "" }, clearField);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    const email = values.email.trim().toLowerCase();
    let problem = null;
    if (!email) problem = "Enter your university e-mail address.";
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) problem = "Enter a valid e-mail address.";
    else if (!email.endsWith(`@${EMAIL_DOMAIN}`)) problem = `Use your university e-mail address. It ends with @${EMAIL_DOMAIN}.`;
    if (problem) {
      setErrors({ fields: { email: [problem] }, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors(EMPTY_ERRORS);
    try {
      const data = await api("/auth/register/check-email/", { method: "POST", body: { email } });
      onDone(data.email);
    } catch (error) {
      setErrors(parseErrors(error));
      focusFirstError(formRef.current);
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Create Your Account</h1>
      <p className="auth-sub">Use your university e-mail address (@{EMAIL_DOMAIN}).</p>

      {errors.general.map((message) => (
        <Alert kind="error" key={message}>{message}</Alert>
      ))}

      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="Email Address" name="email" type="email" autoComplete="email" required icon="mail"
          placeholder={`12345678@${EMAIL_DOMAIN}`}
          value={values.email} onChange={onChange} error={firstError(errors, "email")} />
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Checking…</> : "Continue"}
        </button>
      </form>

      <p className="form-footer">
        Already have an account? <Link to="/login">Login</Link>
      </p>

      <p className="auth-or">or</p>
      <GoogleButton />
    </AuthLayout>
  );
}

function DetailsStep({ email, onChangeEmail }) {
  const { login } = useAuth();
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm(
    { full_name: "", student_id: "", phone_number: "", password: "", confirm: "" },
    clearField
  );
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState(false);

  // The same checks as the backend, so most mistakes are found without waiting for the server.
  function check() {
    const fields = {};
    if (!values.full_name.trim()) fields.full_name = ["Enter your full name."];
    if (values.password.length < 8) fields.password = ["The password needs at least 8 characters."];
    if (values.confirm !== values.password) fields.confirm = ["The two passwords are not the same."];
    return fields;
  }

  async function onSubmit(event) {
    event.preventDefault();
    const fields = check();
    if (Object.keys(fields).length) {
      setErrors({ fields, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    setBusy(true);
    setErrors(EMPTY_ERRORS);
    try {
      await api("/auth/register/", {
        method: "POST",
        body: {
          email,
          full_name: values.full_name.trim(),
          student_id: values.student_id.trim(),
          phone_number: values.phone_number.trim(),
          password: values.password,
        },
      });
    } catch (error) {
      const parsed = parseErrors(error);
      // A problem with the e-mail (for example someone registered it a moment ago)
      // is shown at the top, because the e-mail field is on the first step.
      if (parsed.fields.email) parsed.general.unshift(...parsed.fields.email);
      setErrors(parsed);
      focusFirstError(formRef.current);
      setBusy(false);
      return;
    }
    try {
      // The account is ready at once: log in with the same e-mail and password.
      // The page then changes by itself to the dashboard (see GuestOnly in guards.jsx).
      await login(email, values.password);
    } catch {
      // Very unlikely (for example the server stopped). The account exists, so
      // send the user to the login page instead of showing the form again.
      setCreated(true);
      setBusy(false);
    }
  }

  if (created) {
    return (
      <AuthLayout center>
        <span className="big-icon success"><Icon name="check" size={30} /></span>
        <h1 className="auth-title">Account created</h1>
        <p>Your account <strong>{email}</strong> has been created. Log in with your e-mail address and password.</p>
        <Link className="btn btn-primary btn-block" to="/login">Go to login</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Create Your Account</h1>
      <p className="auth-sub">Almost done. Tell us your name and choose a password.</p>

      <div className="auth-email-chip">
        <span><Icon name="mail" size={16} /> {email}</span>
        <button type="button" className="link-button" onClick={onChangeEmail}>Edit</button>
      </div>

      {errors.general.map((message) => (
        <Alert kind="error" key={message}>{message}</Alert>
      ))}

      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="Full name" name="full_name" autoComplete="name" required icon="user"
          placeholder="Your full name"
          value={values.full_name} onChange={onChange} error={firstError(errors, "full_name")} />
        <PasswordField label="Password" name="password" autoComplete="new-password" required icon="lock"
          hint="At least 8 characters. Not a common password and not only digits."
          value={values.password} onChange={onChange} error={firstError(errors, "password")} />
        <PasswordField label="Confirm password" name="confirm" autoComplete="new-password" required icon="lock"
          value={values.confirm} onChange={onChange} error={firstError(errors, "confirm")} />
        <div className="form-grid two">
          <Field label="Student ID (optional)" name="student_id" autoComplete="off" maxLength={30}
            placeholder="e.g. 70123456"
            value={values.student_id} onChange={onChange} error={firstError(errors, "student_id")} />
          <Field label="Phone (optional)" name="phone_number" type="tel" autoComplete="tel" maxLength={20}
            placeholder="+92 300 1234567"
            value={values.phone_number} onChange={onChange} error={firstError(errors, "phone_number")} />
        </div>
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Creating your account…</> : "Create Account"}
        </button>
      </form>

      <p className="form-footer">
        Already have an account? <Link to="/login">Login</Link>
      </p>
    </AuthLayout>
  );
}
