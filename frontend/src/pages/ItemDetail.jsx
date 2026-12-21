import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import Icon from "../components/Icon";
import { Alert, ConfirmDialog, EmptyState, ErrorAlert, Spinner, StatusBadge, TypeBadge, itemName } from "../components/ui";
import { useAsync, useFlash, usePageTitle } from "../hooks";
import { formatDate, formatDateTime } from "../utils";

export default function ItemDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const flash = useFlash();
  const { data: item, error, loading } = useAsync((signal) => api(`/items/${id}/`, { signal }), [id]);
  const [askDelete, setAskDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  usePageTitle(item ? `${itemName(item)} (${item.item_type})` : "Item");

  if (loading && !item) return <Spinner />;
  if (error?.status === 404) {
    return (
      <EmptyState icon="search" level={1} title="Item not found">
        <p>This report does not exist, or it is not visible to you (for example it was not approved yet).</p>
        <Link className="btn btn-primary" to="/items">Search items</Link>
      </EmptyState>
    );
  }
  if (error) return <ErrorAlert error={error} />;

  const isOwner = item.reporter === user.id;
  const canClaim = !isOwner && item.item_type === "found" && item.status === "listed";

  async function remove() {
    setDeleting(true);
    setDeleteError(null);
    try {
      await api(`/items/${item.id}/`, { method: "DELETE" });
      navigate("/my/reports", { state: { flash: "Your report was deleted." } });
    } catch (failure) {
      setAskDelete(false);
      setDeleteError(failure);
      setDeleting(false);
    }
  }

  return (
    <>
      <Link to={isOwner ? "/my/reports" : "/items"} className="back-link">
        <Icon name="arrow-left" size={18} /> {isOwner ? "My reports" : item.item_type === "found" ? "Found items" : "Search"}
      </Link>
      {flash && <Alert kind="success">{flash}</Alert>}
      {deleteError && <ErrorAlert error={deleteError} />}

      <div className="detail">
        <section className="detail-photos" aria-label="Photos">
          {item.photos.length === 0 ? (
            <div className="placeholder big"><Icon name="image" size={48} /><span>No photos</span></div>
          ) : (
            <div className={`gallery count-${Math.min(item.photos.length, 3)}`}>
              {item.photos.map((photo, index) => (
                <a key={photo.id} href={photo.image} target="_blank" rel="noopener noreferrer"
                  aria-label={`Open photo ${index + 1} in a new tab`}>
                  <img src={photo.image} alt={`${itemName(item)}, photo ${index + 1}`} />
                </a>
              ))}
            </div>
          )}
        </section>

        <section className="card detail-info">
          <div className="detail-title">
            <h1>{itemName(item)}</h1>
            <TypeBadge type={item.item_type} />
          </div>
          <dl className="facts">
            <div><dt><Icon name="tag" size={16} /> Category</dt><dd>{item.category_name}</dd></div>
            <div><dt><Icon name="pin" size={16} /> Location</dt><dd>{item.location_name}</dd></div>
            <div><dt><Icon name="calendar" size={16} /> Date {item.item_type === "lost" ? "lost" : "found"}</dt><dd>{formatDate(item.date)}</dd></div>
            <div><dt><Icon name="clipboard" size={16} /> Reported on</dt><dd>{formatDateTime(item.created_at)}</dd></div>
          </dl>
          <h2 className="small-title">Description</h2>
          <p className="description">{item.description}</p>
          {item.identifying_features && (
            <>
              <h2 className="small-title">Private identifying details</h2>
              <p className="description private-note">
                <Icon name="lock" size={15} /> {item.identifying_features}
              </p>
            </>
          )}

          {isOwner && (
            <div className="owner-box">
              <p><strong>Your report</strong> <StatusBadge status={item.status} /></p>
              {item.status === "pending" && <p className="muted">An administrator has to approve it. Until then only you can see it.</p>}
              {item.status === "listed" && <p className="muted">It is visible in the search.</p>}
              {item.status === "closed" && <p className="muted">It is closed. It cannot be changed any more.</p>}
              {item.status === "found" && (
                <p className="muted">Your item was found. Collect it from the University Administration Office with your university ID card.</p>
              )}
              {!["closed", "found"].includes(item.status) && (
                <div className="button-row">
                  <Link className="btn btn-secondary" to={`/items/${item.id}/edit`}><Icon name="edit" size={16} /> Change</Link>
                  <button type="button" className="btn btn-danger-outline" onClick={() => setAskDelete(true)}>
                    <Icon name="trash" size={16} /> Delete
                  </button>
                </div>
              )}
            </div>
          )}

          {canClaim && (
            <div className="claim-box">
              <p>Is this your item? Send a claim with a description and a photo as proof. An administrator will check it.</p>
              <Link className="btn btn-primary" to={`/items/${item.id}/claim`}>
                <Icon name="shield" size={18} /> This is mine, claim it
              </Link>
            </div>
          )}
          {!isOwner && item.item_type === "lost" && (
            <p className="muted small">
              This is a lost report. If you found this item, <Link to="/report/found">report it as found</Link>;
              owners claim found items from <Link to="/items?item_type=found">Search Items</Link>.
            </p>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={askDelete}
        title="Delete this report?"
        confirmLabel="Delete the report"
        danger
        busy={deleting}
        onConfirm={remove}
        onCancel={() => setAskDelete(false)}
      >
        <p>The report and its photos will be deleted for good. This cannot be undone.</p>
      </ConfirmDialog>
    </>
  );
}
