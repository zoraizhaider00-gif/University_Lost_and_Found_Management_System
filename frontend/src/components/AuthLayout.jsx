import logo from "../assets/uol-logo.png";

// The frame of the login, registration, forgot password and reset password pages:
// one simple centred card with the university logo on top.
// center: for short message pages ("Check your e-mail", "Password changed").
export default function AuthLayout({ center = false, children }) {
  return (
    <div className="auth-page">
      <section className={`auth-box${center ? " center" : ""}`}>
        <div className="auth-logo">
          <img src={logo} alt="The University of Lahore" width="382" height="168" />
        </div>
        {children}
      </section>
    </div>
  );
}
