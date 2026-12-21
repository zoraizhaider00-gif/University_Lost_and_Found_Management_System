import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import Icon from "../components/Icon";
import { Alert, ConfirmDialog, EmptyState, ErrorAlert, PageHeader, Pagination, Spinner, StatusBadge, TypeBadge, itemName } from "../components/ui";
import { ADMIN_URL } from "../config";
import { useAsync, usePageTitle } from "../hooks";
import { formatDate, formatDateTime, pluralize } from "../utils";

const TABS = [
  ["pending", "Waiting for approval"],
  ["listed", "Listed"],
  ["found", "Found"],
  ["closed", "Closed"],
];

// The colour of the line on the left of each card.
const LINE = { pending: "claim-pending", listed: "claim-approved", found: "claim-under_review", closed: "claim-completed" };

// The "Mark as Found" e-mail, which is tracked apart from the report's status.
const EMAIL_STATUS = {
  sent: ["E-mail sent", "success"],
  failed: ["E-mail failed", "danger"],
  pending: ["E-mail not sent yet", "warning"],
};

// What each button does: the dialog text and the message after it worked.
const ACTIONS = {
  approve: {
    title: "Approve this report?",
    confirm: "Approve the report",
    text: (item) => (
      <p>
        <strong>{itemName(item)}</strong> becomes visible on the Search Items page
        and {item.reporter_details.full_name} is notified.
      </p>
    ),
    done: "The report was approved. It is now listed and the reporter was notified.",
  },
  close: {
    title: "Reject and close this report?",
    confirm: "Reject the report",
    danger: true,
    text: (item) => (
      <p>
        <strong>{itemName(item)}</strong> is closed: it will not be listed and can no longer be claimed.
        {" "}{item.reporter_details.full_name} is notified.
      </p>
    ),
    done: "The report was closed and the reporter was notified.",
  },
  unlist: {
    title: "Hide this report from the search?",
    confirm: "Hide the report",
    text: (item) => <p><strong>{itemName(item)}</strong> goes back to <em>Waiting for approval</em>. The reporter is notified.</p>,
    done: "The report is hidden from the search and waits for approval again.",
  },
};

// Staff only: approve new lost and found reports before anybody can see them.
export default function StaffReports() {
  usePageTitle("Approve reports");
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const status = params.get("status") || "pending";
  const itemType = params.get("item_type") || "";
  const keyword = params.get("keyword") || "";
  const [typed, setTyped] = useState(keyword);
  useEffect(() => setTyped(keyword), [keyword]);

  const { data, error, loading, reload } = useAsync(
    (signal) => api("/items/moderation/", { query: { status, item_type: itemType, keyword, page: page > 1 ? page : "" }, signal }),
    [status, itemType, keyword, page]
  );
  const [ask, setAsk] = useState(null); // { item, action }
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const [working, setWorking] = useState(null); // id of the report whose button is busy

  function update(changes) {
    const next = { status, item_type: itemType, keyword, ...changes };
    const clean = {};
    if (next.status !== "pending") clean.status = next.status;
    if (next.item_type) clean.item_type = next.item_type;
    if (next.keyword) clean.keyword = next.keyword;
    if (next.page > 1) clean.page = next.page;
    setParams(clean);
  }

  async function decide() {
    setBusy(true);
    try {
      await api(`/items/${ask.item.id}/${ask.action}/`, { method: "POST" });
      setNotice({ kind: "success", text: ACTIONS[ask.action].done });
    } catch (failure) {
      setNotice({ kind: "error", error: failure });
    } finally {
      setAsk(null);
      setBusy(false);
      reload(); // show what the backend really did
    }
  }

  // "Mark as Found" and "Retry Email" run at once, without a dialog: one click.
  async function foundAction(item, name) {
    if (working) return; // a click is already being processed
    setWorking(item.id);
    try {
      const answer = await api(`/items/${item.id}/${name}/`, { method: "POST" });
      const sent = answer.item.found_email?.status === "sent";
      setNotice({ kind: sent ? "success" : "warning", text: answer.message });
    } catch (failure) {
      setNotice({ kind: "error", error: failure });
    } finally {
      setWorking(null);
      reload();
    }
  }

  const action = ask && ACTIONS[ask.action];

  return (
    <>
      <PageHeader title="Approve reports" subtitle="New lost and found reports stay hidden until you approve them.">
        <a className="btn btn-secondary" href={`${ADMIN_URL}items/item/`} target="_blank" rel="noopener noreferrer">
          Open in admin panel <Icon name="external" size={16} />
        </a>
      </PageHeader>

      <div className="tabs" role="group" aria-label="Show reports">
        {TABS.map(([value, label]) => (
          <button key={value} type="button" className={`tab${status === value ? " active" : ""}`}
            aria-pressed={status === value} onClick={() => update({ status: value, page: 1 })}>
            {label}
          </button>
        ))}
      </div>

      <form className="card staff-toolbar" role="search" onSubmit={(event) => { event.preventDefault(); update({ keyword: typed.trim(), page: 1 }); }}>
        <div className="field">
          <label htmlFor="report-type">Type</label>
          <select id="report-type" value={itemType} onChange={(event) => update({ item_type: event.target.value, page: 1 })}>
            <option value="">Lost and found</option>
            <option value="lost">Lost reports</option>
            <option value="found">Found reports</option>
          </select>
        </div>
        <div className="field grow">
          <label htmlFor="report-keyword">Search</label>
          <input id="report-keyword" type="search" maxLength={100} value={typed} onChange={(event) => setTyped(event.target.value)}
            placeholder="Item name, description, reporter name or e-mail" />
        </div>
        <button type="submit" className="btn btn-primary"><Icon name="search" size={18} /> Search</button>
      </form>

      {(notice?.kind === "success" || notice?.kind === "warning") && <Alert kind={notice.kind}>{notice.text}</Alert>}
      {notice?.kind === "error" && <ErrorAlert error={notice.error} />}

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="check-circle" title={status === "pending" && !keyword && !itemType ? "All caught up" : "No reports here"}>
          <p>{status === "pending" ? "There are no reports waiting for approval." : "No report matches this view."}</p>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">
            {pluralize(data.count, "report")}{status === "pending" && " · the oldest is shown first"}
          </p>
          <ul className="claim-list">
            {data.results.map((item) => (
              <li key={item.id}>
                <article className={`card claim-card ${LINE[item.status]}`}>
                  {item.photos.length > 0 ? (
                    <a className="claim-photo" href={item.photos[0].image} target="_blank" rel="noopener noreferrer"
                      aria-label="Open the photo in a new tab">
                      <img src={item.photos[0].image} alt={itemName(item)} loading="lazy" />
                    </a>
                  ) : (
                    <span className="claim-photo no-photo"><Icon name="image" size={30} /><span>No photo</span></span>
                  )}
                  <div className="claim-body">
                    <div className="claim-head">
                      <h2><TypeBadge type={item.item_type} /> {itemName(item)}</h2>
                      <StatusBadge status={item.status} />
                    </div>
                    <p className="meta">
                      <span><Icon name="tag" size={16} /> {item.category_name}</span>
                      <span><Icon name="pin" size={16} /> {item.location_name}</span>
                      <span><Icon name="calendar" size={16} /> {item.item_type === "lost" ? "Lost" : "Found"} on {formatDate(item.date)}</span>
                      {item.photos.length > 1 && <span><Icon name="camera" size={16} /> {item.photos.length} photos</span>}
                      <Link to={`/items/${item.id}`}>Open the full report</Link>
                    </p>
                    <p className="claimant">
                      <Icon name="user" size={16} /> <strong>{item.reporter_details.full_name}</strong>{" "}
                      <span className="muted">
                        ({item.reporter_details.email}{item.reporter_details.student_id ? ` · ID ${item.reporter_details.student_id}` : ""})
                      </span>
                    </p>
                    <p className="proof-text">{item.description}</p>
                    {item.identifying_features && (
                      <p className="remarks"><strong>Private details (only staff and the reporter see them):</strong> {item.identifying_features}</p>
                    )}
                    <p className="muted small">Sent {formatDateTime(item.created_at)}</p>
                    {item.status === "found" && item.found_email && (
                      <p className="small found-email">
                        <span className={`badge badge-${EMAIL_STATUS[item.found_email.status][1]}`}>
                          {EMAIL_STATUS[item.found_email.status][0]}
                        </span>
                        {item.found_email.sent_at && <span className="muted"> on {formatDateTime(item.found_email.sent_at)}</span>}
                        {item.found_email.status === "failed" && item.found_email.last_error && (
                          <span className="muted"> · {item.found_email.last_error}</span>
                        )}
                      </p>
                    )}
                    {item.status !== "closed" && (
                      <div className="button-row">
                        {item.status === "pending" && (
                          <button type="button" className="btn btn-primary btn-sm" onClick={() => setAsk({ item, action: "approve" })}>
                            <Icon name="check" size={16} /> Approve
                          </button>
                        )}
                        {item.status === "listed" && item.item_type === "lost" && (
                          <button type="button" className="btn btn-primary btn-sm" disabled={Boolean(working)}
                            aria-busy={working === item.id} onClick={() => foundAction(item, "mark_found")}>
                            <Icon name="check-circle" size={16} /> {working === item.id ? "Marking as found…" : "Mark as Found"}
                          </button>
                        )}
                        {item.status === "found" && ["failed", "pending"].includes(item.found_email?.status) && (
                          <button type="button" className="btn btn-primary btn-sm" disabled={Boolean(working)}
                            aria-busy={working === item.id} onClick={() => foundAction(item, "retry_email")}>
                            <Icon name="mail" size={16} /> {working === item.id ? "Sending…" : "Retry Email"}
                          </button>
                        )}
                        {item.status === "listed" && (
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setAsk({ item, action: "unlist" })}>
                            <Icon name="eye-off" size={16} /> Hide from search
                          </button>
                        )}
                        <button type="button" className="btn btn-danger-outline btn-sm" onClick={() => setAsk({ item, action: "close" })}>
                          <Icon name="x" size={16} /> {item.status === "pending" ? "Reject" : "Close"}
                        </button>
                      </div>
                    )}
                  </div>
                </article>
              </li>
            ))}
          </ul>
          <Pagination data={data} page={page} onPage={(number) => { update({ page: number }); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
        </section>
      )}

      <ConfirmDialog
        open={Boolean(ask)}
        title={action?.title}
        confirmLabel={action?.confirm}
        danger={action?.danger}
        busy={busy}
        onConfirm={decide}
        onCancel={() => setAsk(null)}
      >
        {ask && action.text(ask.item)}
      </ConfirmDialog>
    </>
  );
}
