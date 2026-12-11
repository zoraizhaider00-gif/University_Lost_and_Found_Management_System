import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import Icon from "../components/Icon";
import { Alert, ErrorAlert, Spinner, StatusBadge, TypeBadge, itemName } from "../components/ui";
import { useAsync, useFlash, usePageTitle } from "../hooks";
import { formatDate, pluralize } from "../utils";

const SHOWN = 5; // how many recent reports and claims are listed

export default function Dashboard() {
  const { isStaff } = useAuth();
  return isStaff ? <StaffDashboard /> : <UserDashboard />;
}

const today = () =>
  new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });

// Administrators: what needs their attention, with real numbers from the database.
function StaffDashboard() {
  usePageTitle("Admin dashboard");
  const { user } = useAuth();
  const flash = useFlash();
  const waiting = useAsync((signal) => api("/items/moderation/", { signal }), []);
  const newClaims = useAsync((signal) => api("/claims/", { query: { status: "pending" }, signal }), []);
  const inReview = useAsync((signal) => api("/claims/", { query: { status: "under_review" }, signal }), []);
  const handOver = useAsync((signal) => api("/claims/", { query: { status: "approved" }, signal }), []);
  const count = (state) => (state.data ? state.data.count : "–");

  return (
    <>
      <section className="welcome" aria-labelledby="welcome-title">
        <div>
          <span className="welcome-date">{today()} · Administrator</span>
          <h1 id="welcome-title">Welcome back, {user.full_name.split(" ")[0]}</h1>
          <p>Here is what is waiting for you.</p>
        </div>
        <div className="welcome-actions">
          <Link className="btn btn-white" to="/staff/reports"><Icon name="clipboard" size={18} /> Approve Reports</Link>
          <Link className="btn btn-ghost-light" to="/staff/claims"><Icon name="shield" size={18} /> Verify Claims</Link>
        </div>
      </section>
      {flash && <Alert kind="success">{flash}</Alert>}

      <section className="stat-grid" aria-label="Overview">
        <StatCard to="/staff/reports" label="Reports to approve" value={count(waiting)} icon="clipboard" urgent={waiting.data?.count > 0} />
        <StatCard to="/staff/claims?status=pending" label="New claims" value={count(newClaims)} icon="shield" urgent={newClaims.data?.count > 0} />
        <StatCard to="/staff/claims?status=under_review" label="Claims under review" value={count(inReview)} icon="eye" />
        <StatCard to="/staff/claims?status=approved" label="Awaiting hand-over" value={count(handOver)} icon="handover" />
      </section>

      <div className="two-columns">
        <RecentList
          title="Waiting for approval"
          icon="clipboard"
          link="/staff/reports"
          state={waiting}
          empty="No reports are waiting. All caught up."
          noun="report"
          row={(item) => (
            <>
              <Link to="/staff/reports" className="row-main">
                <TypeBadge type={item.item_type} />
                <span className="row-text">
                  <strong>{itemName(item)}</strong>
                  <span className="muted">{item.reporter_details.full_name} · {item.location_name} · {formatDate(item.date)}</span>
                </span>
              </Link>
              <span className="muted small nowrap">{formatDate(item.created_at.slice(0, 10))}</span>
            </>
          )}
        />
        <RecentList
          title="New claims"
          icon="shield"
          link="/staff/claims?status=pending"
          state={newClaims}
          empty="No new claims to check."
          noun="claim"
          row={(claim) => (
            <>
              <Link to="/staff/claims?status=pending" className="row-main">
                <TypeBadge type={claim.item_details.item_type} />
                <span className="row-text">
                  <strong>{itemName(claim.item_details)}</strong>
                  <span className="muted">claimed by {claim.claimant.full_name} · {formatDate(claim.created_at.slice(0, 10))}</span>
                </span>
              </Link>
              <StatusBadge status={claim.status} kind="claim" />
            </>
          )}
        />
      </div>

      <section className="card staff-box" aria-label="Other tools">
        <div>
          <h2><Icon name="grid" size={20} /> Records and settings</h2>
          <p>See every action taken by administrators, or manage users, categories and locations.</p>
        </div>
        <div className="staff-links">
          <Link className="btn btn-secondary" to="/staff/activity">Activity Log</Link>
          <Link className="btn btn-secondary" to="/staff/users">Users</Link>
          <Link className="btn btn-secondary" to="/staff/categories">Categories</Link>
          <Link className="btn btn-secondary" to="/staff/locations">Locations</Link>
        </div>
      </section>
    </>
  );
}

function StatCard({ to, label, value, icon, urgent = false }) {
  return (
    <Link to={to} className={`card stat${urgent ? " stat-urgent" : ""}`}>
      <span>
        <span className="stat-label">{label}</span>
        <span className="stat-value">{value}</span>
      </span>
      <span className="stat-go"><Icon name={icon} size={20} /></span>
    </Link>
  );
}

// Students and other normal users.
function UserDashboard() {
  usePageTitle("Dashboard");
  const { user } = useAuth();
  const flash = useFlash();
  const reports = useAsync((signal) => api("/items/mine/", { signal }), []);
  const claims = useAsync((signal) => api("/claims/mine/", { signal }), []);

  return (
    <>
      <section className="welcome" aria-labelledby="welcome-title">
        <div>
          <span className="welcome-date">{today()}</span>
          <h1 id="welcome-title">Welcome back, {user.full_name.split(" ")[0]}</h1>
          <p>What would you like to do today?</p>
        </div>
        <div className="welcome-actions">
          <Link className="btn btn-white" to="/items"><Icon name="search" size={18} /> Search Items</Link>
          <Link className="btn btn-ghost-light" to="/report"><Icon name="plus" size={18} /> Report an Item</Link>
        </div>
      </section>
      {flash && <Alert kind="success">{flash}</Alert>}

      <section className="stat-grid user-stats" aria-label="Overview">
        <Link to="/my/reports" className="card stat">
          <span>
            <span className="stat-label">My Reports</span>
            <span className="stat-value">{reports.data ? reports.data.count : "–"}</span>
          </span>
          <span className="stat-go"><Icon name="clipboard" size={20} /></span>
        </Link>
        <Link to="/my/claims" className="card stat">
          <span>
            <span className="stat-label">My Claims</span>
            <span className="stat-value">{claims.data ? claims.data.count : "–"}</span>
          </span>
          <span className="stat-go"><Icon name="shield" size={20} /></span>
        </Link>
        {/* Both report options in one card, one below the other. */}
        <section className="card report-box" aria-labelledby="report-box-title">
          <h2 id="report-box-title">Report an Item</h2>
          <Link to="/report/lost" className="report-option lost">
            <span className="choice-icon" aria-hidden="true"><Icon name="search" size={18} /></span>
            <strong>Report Lost</strong>
            <Icon name="arrow-right" size={18} />
          </Link>
          <Link to="/report/found" className="report-option found">
            <span className="choice-icon" aria-hidden="true"><Icon name="box" size={18} /></span>
            <strong>Report Found</strong>
            <Icon name="arrow-right" size={18} />
          </Link>
        </section>
      </section>

      <div className="two-columns">
        <RecentList
          title="Recent Reports"
          icon="clipboard"
          link="/my/reports"
          state={reports}
          empty="You have not reported anything yet."
          noun="report"
          row={(item) => (
            <>
              <Link to={`/items/${item.id}`} className="row-main">
                <TypeBadge type={item.item_type} />
                <span className="row-text">
                  <strong>{itemName(item)}</strong>
                  <span className="muted">{item.location_name} · {formatDate(item.date)}</span>
                </span>
              </Link>
              <StatusBadge status={item.status} />
            </>
          )}
        />
        <RecentList
          title="Recent Claims"
          icon="shield"
          link="/my/claims"
          state={claims}
          empty="You have not claimed anything yet."
          noun="claim"
          row={(claim) => (
            <>
              <span className="row-main">
                <TypeBadge type={claim.item_details.item_type} />
                <span className="row-text">
                  <strong>{itemName(claim.item_details)}</strong>
                  <span className="muted">{claim.item_details.location_name} · sent {formatDate(claim.created_at.slice(0, 10))}</span>
                </span>
              </span>
              <StatusBadge status={claim.status} kind="claim" />
            </>
          )}
        />
      </div>
    </>
  );
}

function RecentList({ title, icon, link, state, empty, noun, row }) {
  const { data, error, loading, reload } = state;
  return (
    <section className="card recent" aria-label={title}>
      <div className="recent-head">
        <h2><Icon name={icon} size={20} /> {title}</h2>
        {data && data.count > 0 && <Link to={link}>View all ({data.count})</Link>}
      </div>
      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && <p className="muted">{empty}</p>}
      {data && data.results.length > 0 && (
        <ul className="rows">
          {data.results.slice(0, SHOWN).map((entry) => (
            <li key={entry.id}>{row(entry)}</li>
          ))}
        </ul>
      )}
      {data && data.count > SHOWN && <p className="muted small">Showing the newest {SHOWN} of {pluralize(data.count, noun)}.</p>}
    </section>
  );
}
