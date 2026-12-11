import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Alert, EmptyState, ErrorAlert, PageHeader, Pagination, Spinner, StatusBadge, TypeBadge, itemName } from "../components/ui";
import Icon from "../components/Icon";
import { useAsync, useFlash, usePageTitle } from "../hooks";
import { formatDate, formatDateTime, pluralize } from "../utils";

export default function MyClaims() {
  usePageTitle("My claims");
  const flash = useFlash();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const { data, error, loading, reload } = useAsync(
    (signal) => api("/claims/mine/", { query: { page: page > 1 ? page : "" }, signal }),
    [page]
  );

  function goToPage(number) {
    setParams(number > 1 ? { page: number } : {});
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <>
      <PageHeader title="My claims" subtitle="The claims you sent and the decisions of the administrators." />
      {flash && <Alert kind="success">{flash}</Alert>}

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="shield" title="You have not claimed anything yet">
          <p>Found your item among the found reports? Open it and send a claim.</p>
          <Link className="btn btn-primary" to="/items?item_type=found">Browse found items</Link>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">{pluralize(data.count, "claim")}</p>
          <ul className="claim-list">
            {data.results.map((claim) => (
              <li key={claim.id}>
                <ClaimSummary claim={claim} />
              </li>
            ))}
          </ul>
          <Pagination data={data} page={page} onPage={goToPage} />
        </section>
      )}
    </>
  );
}

function ClaimSummary({ claim }) {
  const item = claim.item_details;
  return (
    <article className={`card claim-card claim-${claim.status}`}>
      <a className="claim-photo" href={claim.proof_photo} target="_blank" rel="noopener noreferrer" aria-label="Open the proof photo in a new tab">
        <img src={claim.proof_photo} alt="Proof photo" loading="lazy" />
      </a>
      <div className="claim-body">
        <div className="claim-head">
          <h2>
            <TypeBadge type={item.item_type} /> {itemName(item)}
          </h2>
          <StatusBadge status={claim.status} kind="claim" />
        </div>
        <p className="meta">
          <span><Icon name="tag" size={16} /> {item.category_name}</span>
          <span><Icon name="pin" size={16} /> {item.location_name}</span>
          <span><Icon name="calendar" size={16} /> {formatDate(item.date)}</span>
        </p>
        <p className="proof-text"><strong>Your proof:</strong> {claim.proof}</p>
        {claim.admin_remarks && <p className="remarks"><strong>Note from the administrator:</strong> {claim.admin_remarks}</p>}
        <p className="muted small">
          Sent {formatDateTime(claim.created_at)}
          {claim.reviewed_at && <> · Decision {formatDateTime(claim.reviewed_at)}</>}
          {claim.return_record?.return_date && <> · Handed over {formatDateTime(claim.return_record.return_date)}</>}
        </p>
        {claim.status === "under_review" && <p className="outcome info">An administrator is checking your proof.</p>}
        {claim.status === "approved" && (
          <p className="outcome success">Approved. An administrator will arrange the hand-over of the item with you.</p>
        )}
        {claim.status === "completed" && <p className="outcome success">Completed. The item was handed over to you.</p>}
        {claim.status === "rejected" && <p className="outcome danger">The claim was not approved.</p>}
        {["pending", "under_review"].includes(claim.status) && item.status === "listed" && (
          <Link to={`/items/${item.id}`} className="small">View the item</Link>
        )}
      </div>
    </article>
  );
}
