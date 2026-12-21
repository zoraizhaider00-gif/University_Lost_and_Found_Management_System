import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import Icon from "../components/Icon";
import ItemCard from "../components/ItemCard";
import { Alert, ConfirmDialog, EmptyState, ErrorAlert, PageHeader, Pagination, Spinner, itemName } from "../components/ui";
import { useAsync, useFlash, usePageTitle } from "../hooks";
import { pluralize } from "../utils";

export default function MyReports() {
  usePageTitle("My reports");
  const flash = useFlash();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const { data, error, loading, reload } = useAsync(
    (signal) => api("/items/mine/", { query: { page: page > 1 ? page : "" }, signal }),
    [page]
  );
  const [toDelete, setToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [notice, setNotice] = useState(null); // { kind, text } or { kind, error }

  function goToPage(number) {
    setParams(number > 1 ? { page: number } : {});
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function remove() {
    setDeleting(true);
    try {
      await api(`/items/${toDelete.id}/`, { method: "DELETE" });
      setNotice({ kind: "success", text: "The report was deleted." });
      setToDelete(null);
      if (data.results.length === 1 && page > 1) goToPage(page - 1);
      else reload();
    } catch (failure) {
      setToDelete(null);
      setNotice({ kind: "error", error: failure });
    } finally {
      setDeleting(false);
    }
  }

  return (
    <>
      <PageHeader title="My reports" subtitle="Everything you reported, and where it stands.">
        <Link className="btn btn-primary" to="/report"><Icon name="plus" size={18} /> Report an item</Link>
      </PageHeader>

      {flash && <Alert kind="success">{flash}</Alert>}
      {notice?.kind === "success" && <Alert kind="success">{notice.text}</Alert>}
      {notice?.kind === "error" && <ErrorAlert error={notice.error} />}

      <p className="legend">
        <strong>Waiting for approval:</strong> only you can see it. <strong>Listed:</strong> everybody can find it.{" "}
        <strong>Found:</strong> collect it from the Administration Office. <strong>Closed:</strong> it was returned or closed.
      </p>

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="clipboard" title="You have not reported anything yet">
          <p>Lost or found something? Make your first report.</p>
          <Link className="btn btn-primary" to="/report">Report an item</Link>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">{pluralize(data.count, "report")}</p>
          <div className="grid">
            {data.results.map((item) => (
              <ItemCard key={item.id} item={item} showStatus>
                {!["closed", "found"].includes(item.status) && (
                  <>
                    <Link className="btn btn-secondary btn-sm" to={`/items/${item.id}/edit`}>
                      <Icon name="edit" size={14} /> Change
                    </Link>
                    <button type="button" className="btn btn-danger-outline btn-sm" onClick={() => setToDelete(item)}>
                      <Icon name="trash" size={14} /> Delete
                    </button>
                  </>
                )}
              </ItemCard>
            ))}
          </div>
          <Pagination data={data} page={page} onPage={goToPage} />
        </section>
      )}

      <ConfirmDialog
        open={Boolean(toDelete)}
        title="Delete this report?"
        confirmLabel="Delete the report"
        danger
        busy={deleting}
        onConfirm={remove}
        onCancel={() => setToDelete(null)}
      >
        <p>
          The {toDelete?.item_type} report for <strong>{toDelete && itemName(toDelete)}</strong> and its photos will be
          deleted for good. This cannot be undone.
        </p>
      </ConfirmDialog>
    </>
  );
}
