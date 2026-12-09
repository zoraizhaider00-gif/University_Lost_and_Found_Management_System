import logo from "../assets/uol-logo.png";

// The University of Lahore logo followed directly by the name of the application.
// variant="plate" puts the logo on a white plate, for dark backgrounds.
export default function Brand({ variant = "default" }) {
  return (
    <span className={`brand-lockup brand-${variant}`}>
      <span className="brand-logo">
        <img src={logo} alt="The University of Lahore" width="382" height="168" />
      </span>
      <span className="brand-name">
        University
        <br />
        Lost &amp; Found
      </span>
    </span>
  );
}
