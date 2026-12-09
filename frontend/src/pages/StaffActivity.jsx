import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import Icon from "../components/Icon";
import { EmptyState, ErrorAlert, PageHeader, Pagination, Spinner } from "../components/ui";
import { ADMIN_URL } from "../config";
import { useAsync, usePageTitle } from "../hooks";
import { formatDateTime, pluralize } from "../utils";

// The actions written to the admin activity log, with a label and a colour.
const ACTIONS = {
  report_approved: ["Report approved", "success"],
  report_unlisted: ["Report hidden", "warning"],
  report_closed: ["Report closed", "neutral"],
  claim_under_review: ["Claim under review", "info"],
  claim_approved: ["Claim approved", "success"],
  claim_rejected: ["Claim rejected", "danger"],
  return_completed: ["Item handed over", "success"],
  record_created: ["Record added", "info"],
  record_changed: ["Record changed", "info"],
  record_deleted: ["Record deleted", "danger"],
};

const FILTERS = [
  ["", "Everything"],
  ["report_approved", "Approved reports"],
  ["claim_approved", "Approved claims"],
  ["claim_rejected", "Rejected claims"],
  ["return_completed", "Hand-overs"],
];

// Staff only: everything the administrators did, newest first (read-only).
export default function StaffActivity() {
  usePageTitle("Activity log");
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const action = params.get("action") || "";
  const { data, error, loading, reload } = useAsync(
    (signal) => api("/activity-logs/", { query: { action, page: page > 1 ? page : "" }, signal }),
    [action, page]
  );

  function show(next, number = 1) {
    const query = {};
    if (next) query.action = next;
    if (number > 1) query.page = number;
    setParams(query);
  }

  return (
    <>
      <PageHeader title="Activity log" subtitle="Every approval, decision and change made by an administrator.">
        <a className="btn btn-secondary" href={`${ADMIN_URL}audit/adminactivitylog/`} target="_blank" rel="noopener noreferrer">
          Open in admin panel <Icon name="external" size={16} />
        </a>
      </PageHeader>

      <div className="tabs" role="group" aria-label="Show actions">
        {FILTERS.map(([value, label]) => (
          <button key={value || "all"} type="button" className={`tab${action === value ? " active" : ""}`}
            aria-pressed={action === value} onClick={() => show(value)}>
            {label}
          </button>
        ))}
      </div>

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="clipboard" title="Nothing recorded yet">
          <p>Actions such as approving a report or a claim are listed here.</p>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">{pluralize(data.count, "entry", "entries")}</p>
          <div className="card table-card">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">When</th>
                  <th scope="col">Action</th>
                  <th scope="col">Details</th>
                  <th scope="col">Administrator</th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((entry) => {
                  const [label, tone] = ACTIONS[entry.action] || [entry.action, "neutral"];
                  return (
                    <tr key={entry.id}>
                      <td className="nowrap">{formatDateTime(entry.created_at)}</td>
                      <td><span className={`badge badge-${tone}`}>{label}</span></td>
                      <td className="wrap">{entry.description}</td>
                      <td className="wrap muted">{entry.admin_email}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Pagination data={data} page={page} onPage={(number) => show(action, number)} />
        </section>
      )}
    </>
  );
}
