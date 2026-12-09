import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { EmptyState } from "../components/ui";
import { usePageTitle } from "../hooks";

export default function NotFound() {
  usePageTitle("Page not found");
  const { user } = useAuth();
  return (
    <EmptyState icon="search" level={1} title="Page not found">
      <p>This page does not exist, or it was moved.</p>
      <Link className="btn btn-primary" to={user ? "/dashboard" : "/"}>
        {user ? "Back to the dashboard" : "Back to the start"}
      </Link>
    </EmptyState>
  );
}
