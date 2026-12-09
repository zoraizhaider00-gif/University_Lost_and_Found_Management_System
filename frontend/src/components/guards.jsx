import { Link, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth";
import { usePageTitle } from "../hooks";
import { EmptyState } from "./ui";

// Pages for logged-in users. Visitors are sent to the login page and come back afterwards.
export function RequireAuth() {
  const { user, signedOut } = useAuth();
  const location = useLocation();
  if (!user) {
    // Someone who just pressed "Log out" goes to the start page, not to the login page.
    if (signedOut) return <Navigate to="/" replace />;
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return <Outlet />;
}

// Pages for staff only.
export function RequireStaff() {
  const { isStaff } = useAuth();
  if (!isStaff) return <StaffOnlyMessage />;
  return <Outlet />; // each staff page sets its own title
}

function StaffOnlyMessage() {
  usePageTitle("Staff only");
  return (
    <EmptyState icon="lock" level={1} title="Staff only">
      <p>This page is only for administrators.</p>
      <Link className="btn btn-primary" to="/dashboard">
        Back to the dashboard
      </Link>
    </EmptyState>
  );
}

// Pages for visitors (login, register). Someone who is already logged in goes on to the dashboard,
// or to the page they wanted before they were asked to log in.
export function GuestOnly({ children }) {
  const { user } = useAuth();
  const from = useLocation().state?.from;
  if (user) return <Navigate to={from ? `${from.pathname}${from.search || ""}` : "/dashboard"} replace />;
  return children;
}
