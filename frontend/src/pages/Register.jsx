import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, parseErrors } from "../api";
import { useAuth } from "../auth";
import AuthLayout from "../components/AuthLayout";
import { Alert, Field, PasswordField } from "../components/ui";
import Icon from "../components/Icon";
import { EMAIL_DOMAIN } from "../config";
import { useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";

export default function Register() {
  usePageTitle("Create an account");
  const { login } = useAuth();
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm(
    { full_name: "", email: "", student_id: "", phone_number: "", password: "", confirm: "" },
    clearField
  );
  const [busy, setBusy] = useState(false);
  const [registeredEmail, setRegisteredEmail] = useState(null);

  // The same checks as the backend, so most mistakes are found without waiting for the server.
  function check() {
    const fields = {};
    const email = values.email.trim().toLowerCase();
    if (!values.full_name.trim()) fields.full_name = ["Enter your full name."];
    if (!email) fields.email = ["Enter your university e-mail address."];
    else if (!email.endsWith(`@${EMAIL_DOMAIN}`)) fields.email = [`Use your university e-mail address. It ends with @${EMAIL_DOMAIN}.`];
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
    setErrors({ fields: {}, general: [] });
    const email = values.email.trim();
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
      setErrors(parseErrors(error));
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
      setRegisteredEmail(email.toLowerCase());
      setBusy(false);
    }
  }

  if (registeredEmail) {
    return (
      <AuthLayout heading="Welcome" text="Your account is ready." center>
        <span className="big-icon success"><Icon name="check" size={30} /></span>
        <h1 className="auth-title">Account created</h1>
        <p>
          Your account <strong>{registeredEmail}</strong> has been created. Log in with your e-mail
          address and password.
        </p>
        <Link className="btn btn-primary btn-block" to="/login">Go to log in</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout heading="Join University Lost & Found"
      text="Create your account with your university e-mail to report, search and claim items on campus.">
      <h1 className="auth-title">Create Account</h1>
      <p className="auth-sub">Use your university e-mail address. You can start right after creating your account.</p>

      {errors.general.map((message) => (
        <Alert kind="error" key={message}>{message}</Alert>
      ))}

      <form ref={formRef} onSubmit={onSubmit} noValidate>
        <Field label="Full name" name="full_name" autoComplete="name" required icon="user"
          placeholder="Your full name"
          value={values.full_name} onChange={onChange} error={firstError(errors, "full_name")} />
        <Field label="University Email Address" name="email" type="email" autoComplete="email" required icon="mail"
          placeholder={`12345678@${EMAIL_DOMAIN}`}
          value={values.email} onChange={onChange} error={firstError(errors, "email")} />
        <div className="form-grid two">
          <Field label="Student ID (optional)" name="student_id" autoComplete="off" maxLength={30}
            placeholder="e.g. FA22-BSCS-001"
            value={values.student_id} onChange={onChange} error={firstError(errors, "student_id")} />
          <Field label="Phone (optional)" name="phone_number" type="tel" autoComplete="tel" maxLength={20}
            placeholder="+92 300 1234567"
            value={values.phone_number} onChange={onChange} error={firstError(errors, "phone_number")} />
        </div>
        <PasswordField label="Password" name="password" autoComplete="new-password" required icon="lock"
          hint="At least 8 characters. Not a common password and not only digits."
          value={values.password} onChange={onChange} error={firstError(errors, "password")} />
        <PasswordField label="Repeat the password" name="confirm" autoComplete="new-password" required icon="lock"
          value={values.confirm} onChange={onChange} error={firstError(errors, "confirm")} />
        <button type="submit" className="btn btn-primary btn-block" disabled={busy} aria-busy={busy}>
          {busy ? (
            <><span className="spinner-ring btn-spinner" aria-hidden="true" /> Creating your account…</>
          ) : (
            "Create Account"
          )}
        </button>
      </form>

      <p className="form-footer">
        Already have an account? <Link to="/login">Login</Link>
      </p>
    </AuthLayout>
  );
}
