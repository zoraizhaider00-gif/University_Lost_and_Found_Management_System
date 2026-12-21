import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import Icon from "../components/Icon";
import { EmptyState, ErrorAlert, PageHeader, Pagination, Spinner } from "../components/ui";
import { useAsync, usePageTitle } from "../hooks";
import { NOTIFICATIONS_CHANGED, formatDateTime, pluralize } from "../utils";

const ICON = {
  claim_submitted: "shield",
  claim_under_review: "eye",
  claim_approved: "check-circle",
  claim_rejected: "x",
  item_status: "clipboard",
  item_returned: "handover",
  item_match: "search",
  account: "mail",
};

const announce = () => window.dispatchEvent(new Event(NOTIFICATIONS_CHANGED));

// The messages the system sent to the logged-in user, newest first.
export default function Notifications() {
  usePageTitle("Notifications");
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const unreadOnly = params.get("show") === "unread";
  const { data, error, loading, reload } = useAsync(
    (signal) => api("/notifications/", { query: { page: page > 1 ? page : "", unread: unreadOnly ? "true" : "" }, signal }),
    [page, unreadOnly]
  );
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState(null);

  function show(which) {
    setParams(which === "unread" ? { show: "unread" } : {});
  }

  function goToPage(number) {
    const next = unreadOnly ? { show: "unread" } : {};
    if (number > 1) next.page = number;
    setParams(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function run(request) {
    setBusy(true);
    setActionError(null);
    try {
      await request();
      announce();
      reload();
    } catch (failure) {
      setActionError(failure);
    } finally {
      setBusy(false);
    }
  }

  const markRead = (note) => run(() => api(`/notifications/${note.id}/read/`, { method: "POST" }));
  const markAll = () => run(() => api("/notifications/read-all/", { method: "POST" }));
  const hasUnread = data?.results.some((note) => !note.is_read);

  return (
    <>
      <PageHeader title="Notifications" subtitle="Updates about your reports, your claims and your account.">
        <button type="button" className="btn btn-secondary" onClick={markAll} disabled={busy || !data || data.count === 0}>
          <Icon name="check" size={16} /> Mark all as read
        </button>
      </PageHeader>

      <div className="tabs" role="group" aria-label="Show">
        <button type="button" className={`tab${unreadOnly ? "" : " active"}`} aria-pressed={!unreadOnly} onClick={() => show("all")}>All</button>
        <button type="button" className={`tab${unreadOnly ? " active" : ""}`} aria-pressed={unreadOnly} onClick={() => show("unread")}>Unread</button>
      </div>

      {actionError && <ErrorAlert error={actionError} />}
      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="bell" title={unreadOnly ? "Nothing unread" : "No notifications yet"}>
          <p>When something happens to your reports or claims, you will see it here.</p>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">
            {pluralize(data.count, "notification")}
            {hasUnread && " · unread ones are marked with a blue line"}
          </p>
          <ul className="note-list">
            {data.results.map((note) => (
              <li key={note.id} className={`card note${note.is_read ? "" : " unread"}`}>
                <span className={`note-icon note-${note.notification_type}`}>
                  <Icon name={ICON[note.notification_type] || "bell"} size={20} />
                </span>
                <div className="note-body">
                  <div className="note-head">
                    <h2>{note.title}</h2>
                    <span className="muted small">{formatDateTime(note.created_at)}</span>
                  </div>
                  <p className="note-text">{note.message}</p>
                  <div className="note-actions">
                    {note.claim && <Link to="/my/claims" className="small">My claims</Link>}
                    {!note.claim && note.item && <Link to={`/items/${note.item}`} className="small">View the item</Link>}
                    {!note.is_read && (
                      <button type="button" className="btn btn-light btn-sm" onClick={() => markRead(note)} disabled={busy}>
                        Mark as read
                      </button>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
          <Pagination data={data} page={page} onPage={goToPage} />
        </section>
      )}
    </>
  );
}
