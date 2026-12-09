import Brand from "./Brand";
import Icon from "./Icon";

// The two-column frame of the login, register and password pages:
// a navy branding panel on the left and the form card on the right.
// On phones the panel shrinks to a short banner above the form.
export default function AuthLayout({
  heading = "Welcome to University Lost & Found",
  text = "Your university platform to report, search and recover lost belongings.",
  center = false,
  children,
}) {
  return (
    <div className="auth-split">
      <aside className="auth-panel">
        <div className="auth-panel-inner">
          <Brand variant="plate" />
          <div className="auth-panel-copy">
            <h2>{heading}</h2>
            <p>{text}</p>
          </div>
          <ul className="auth-points">
            <li><span><Icon name="search" size={16} /></span> Search approved lost and found reports</li>
            <li><span><Icon name="file-plus" size={16} /></span> Report an item in a few clicks</li>
            <li><span><Icon name="shield" size={16} /></span> Claims are verified by university staff</li>
          </ul>
        </div>
      </aside>
      <section className={`auth-form${center ? " center" : ""}`}>
        <div className="auth-form-inner">{children}</div>
      </section>
    </div>
  );
}
