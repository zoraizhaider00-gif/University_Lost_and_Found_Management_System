import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import Icon from "../components/Icon";
import { Alert, ConfirmDialog, EmptyState, ErrorAlert, PageHeader, Pagination, Spinner, StatusBadge, TypeBadge, itemName } from "../components/ui";
import { ADMIN_URL } from "../config";
import { useAsync, usePageTitle } from "../hooks";
import { formatDate, formatDateTime, pluralize } from "../utils";

const TABS = [
  ["", "All"],
  ["pending", "Pending"],
  ["under_review", "Under review"],
  ["approved", "Awaiting hand-over"],
  ["completed", "Completed"],
  ["rejected", "Rejected"],
];

// What each button does: the dialog text and the message after it worked.
const ACTIONS = {
  review: {
    title: "Start reviewing this claim?",
    confirm: "Start the review",
    text: (claim) => <p><strong>{claim.claimant.full_name}</strong> is told that an administrator is checking the claim.</p>,
    done: "The claim is now under review. The claimant was notified.",
  },
  approve: {
    title: "Approve this claim?",
    confirm: "Approve the claim",
    text: (claim) => (
      <p>
        The ownership of <strong>{claim.claimant.full_name}</strong> is confirmed and the item is closed. All other open
        claims for this item are rejected, a return record is created, and everybody involved is notified.
      </p>
    ),
    done: "The claim was approved. The item is closed, the other open claims were rejected and the claimant was e-mailed. Mark it as handed over once the item is collected.",
  },
  reject: {
    title: "Reject this claim?",
    confirm: "Reject the claim",
    danger: true,
    text: (claim) => <p><strong>{claim.claimant.full_name}</strong> gets an e-mail that the claim was not approved. The item stays listed.</p>,
    done: "The claim was rejected and the claimant was e-mailed.",
  },
  complete: {
    title: "Mark the item as handed over?",
    confirm: "Item handed over",
    text: (claim) => <p>Confirm that <strong>{claim.claimant.full_name}</strong> has collected the item. The claim and the return record are completed.</p>,
    done: "The hand-over was recorded. The claim is completed.",
  },
};

// Staff only: look at the proof of every claim, decide it, and record the hand-over.
export default function StaffClaims() {
  usePageTitle("Verify claims");
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const status = params.get("status") || "";
  const { data, error, loading, reload } = useAsync(
    (signal) => api("/claims/", { query: { page: page > 1 ? page : "", status }, signal }),
    [page, status]
  );
  const [ask, setAsk] = useState(null); // { claim, action }
  const [remarks, setRemarks] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);

  function setFilter(next) {
    setParams(next ? { status: next } : {});
  }

  function goToPage(number) {
    const next = status ? { status } : {};
    if (number > 1) next.page = number;
    setParams(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function open(claim, action) {
    setRemarks("");
    setAsk({ claim, action });
  }

  async function decide() {
    setBusy(true);
    try {
      await api(`/claims/${ask.claim.id}/${ask.action}/`, { method: "POST", body: { remarks: remarks.trim() } });
      setNotice({ kind: "success", text: ACTIONS[ask.action].done });
    } catch (failure) {
      setNotice({ kind: "error", error: failure });
    } finally {
      setAsk(null);
      setBusy(false);
      reload(); // show what the backend really did
    }
  }

  const action = ask && ACTIONS[ask.action];

  return (
    <>
      <PageHeader title="Verify claims" subtitle="Check the proof, decide, and record when the item is handed over.">
        <a className="btn btn-secondary" href={`${ADMIN_URL}claims/claim/`} target="_blank" rel="noopener noreferrer">
          Open in admin panel <Icon name="external" size={16} />
        </a>
      </PageHeader>

      <div className="tabs" role="group" aria-label="Show claims">
        {TABS.map(([value, label]) => (
          <button key={value || "all"} type="button" className={`tab${status === value ? " active" : ""}`}
            aria-pressed={status === value} onClick={() => setFilter(value)}>
            {label}
          </button>
        ))}
      </div>

      {notice?.kind === "success" && <Alert kind="success">{notice.text}</Alert>}
      {notice?.kind === "error" && <ErrorAlert error={notice.error} />}

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="shield" title={status ? "No claims here" : "No claims yet"}>
          <p>When someone claims a found item, it shows up here.</p>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">{pluralize(data.count, "claim")} · the coloured line shows the status</p>
          <ul className="claim-list">
            {data.results.map((claim) => {
              const item = claim.item_details;
              const open_ = ["pending", "under_review"].includes(claim.status);
              return (
                <li key={claim.id}>
                  <article className={`card claim-card claim-${claim.status}`}>
                    <a className="claim-photo" href={claim.proof_photo} target="_blank" rel="noopener noreferrer"
                      aria-label="Open the proof photo in a new tab">
                      <img src={claim.proof_photo} alt="Proof photo" loading="lazy" />
                    </a>
                    <div className="claim-body">
                      <div className="claim-head">
                        <h2><TypeBadge type={item.item_type} /> {itemName(item)}</h2>
                        <StatusBadge status={claim.status} kind="claim" />
                      </div>
                      <p className="meta">
                        <span><Icon name="tag" size={16} /> {item.category_name}</span>
                        <span><Icon name="pin" size={16} /> {item.location_name}</span>
                        <span><Icon name="calendar" size={16} /> {formatDate(item.date)}</span>
                        <Link to={`/items/${item.id}`}>View the reported item</Link>
                      </p>
                      <p className="claimant">
                        <Icon name="user" size={16} /> <strong>{claim.claimant.full_name}</strong>{" "}
                        <span className="muted">
                          ({claim.claimant.email}{claim.claimant.student_id ? ` · ID ${claim.claimant.student_id}` : ""})
                        </span>
                      </p>
                      <p className="proof-text"><strong>Proof:</strong> {claim.proof}</p>
                      {claim.admin_remarks && <p className="remarks"><strong>Admin note:</strong> {claim.admin_remarks}</p>}
                      <p className="muted small">
                        Sent {formatDateTime(claim.created_at)}
                        {claim.reviewed_at && <> · Decision {formatDateTime(claim.reviewed_at)}</>}
                        {claim.return_record?.return_date && <> · Handed over {formatDateTime(claim.return_record.return_date)}</>}
                      </p>
                      {(open_ || claim.status === "approved") && (
                        <div className="button-row">
                          {claim.status === "pending" && (
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => open(claim, "review")}>
                              <Icon name="eye" size={16} /> Start review
                            </button>
                          )}
                          {open_ && (
                            <>
                              <button type="button" className="btn btn-primary btn-sm" onClick={() => open(claim, "approve")}>
                                <Icon name="check" size={16} /> Approve
                              </button>
                              <button type="button" className="btn btn-danger-outline btn-sm" onClick={() => open(claim, "reject")}>
                                <Icon name="x" size={16} /> Reject
                              </button>
                            </>
                          )}
                          {claim.status === "approved" && (
                            <button type="button" className="btn btn-primary btn-sm" onClick={() => open(claim, "complete")}>
                              <Icon name="handover" size={16} /> Mark as handed over
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </article>
                </li>
              );
            })}
          </ul>
          <Pagination data={data} page={page} onPage={goToPage} />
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
        {ask && action.text(ask.claim)}
        <div className="field">
          <label htmlFor="decision-remarks">Note (optional)</label>
          <textarea id="decision-remarks" rows={3} maxLength={1000} value={remarks}
            onChange={(event) => setRemarks(event.target.value)}
            placeholder={ask?.action === "complete" ? "For example: collected at the front desk" : "Shown to the claimant"} />
        </div>
      </ConfirmDialog>
    </>
  );
}
