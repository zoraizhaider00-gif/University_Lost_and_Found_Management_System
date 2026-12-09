import { useState } from "react";
import { api, parseErrors } from "../api";
import Icon from "../components/Icon";
import { Alert, ConfirmDialog, EmptyState, ErrorAlert, PageHeader, Spinner } from "../components/ui";
import { useAsync, usePageTitle } from "../hooks";
import { formatDateTime, pluralize } from "../utils";

const KINDS = {
  categories: {
    title: "Categories",
    one: "category",
    icon: "tag",
    subtitle: "The kinds of item people choose when they report something.",
    example: "For example: Water bottles",
  },
  locations: {
    title: "Locations",
    one: "location",
    icon: "pin",
    subtitle: "The places on campus people choose when they report something.",
    example: "For example: Engineering Block",
  },
};

// Staff only: add, rename and delete the categories or the campus locations.
// The report forms read these lists every time they open, so changes show at once.
export default function StaffLookups({ kind }) {
  const text = KINDS[kind];
  usePageTitle(text.title);
  const { data, error, loading, reload } = useAsync(
    (signal) => api(`/${kind}/`, { query: { details: "true" }, signal }),
    [kind]
  );
  const [name, setName] = useState("");
  const [addError, setAddError] = useState("");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState(null); // { id, name, error }
  const [deleting, setDeleting] = useState(null); // the row
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);

  const firstMessage = (failure) => {
    const { fields, general } = parseErrors(failure);
    return [...(fields.name || []), ...general][0];
  };

  async function add(event) {
    event.preventDefault();
    setAddError("");
    setAdding(true);
    try {
      const row = await api(`/${kind}/`, { method: "POST", body: { name } });
      setName("");
      setNotice({ kind: "success", text: `"${row.name}" was added. It is in the report forms now.` });
      reload();
    } catch (failure) {
      setAddError(firstMessage(failure));
    } finally {
      setAdding(false);
    }
  }

  async function rename(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const row = await api(`/${kind}/${editing.id}/`, { method: "PATCH", body: { name: editing.name } });
      setEditing(null);
      setNotice({ kind: "success", text: `Renamed to "${row.name}". Reports that use it show the new name.` });
      reload();
    } catch (failure) {
      setEditing({ ...editing, error: firstMessage(failure) });
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    try {
      await api(`/${kind}/${deleting.id}/`, { method: "DELETE" });
      setNotice({ kind: "success", text: `"${deleting.name}" was deleted.` });
    } catch (failure) {
      setNotice({ kind: "error", error: failure });
    } finally {
      setDeleting(null);
      setBusy(false);
      reload();
    }
  }

  return (
    <>
      <PageHeader title={text.title} subtitle={text.subtitle} />

      <form className="card staff-toolbar" onSubmit={add}>
        <div className={`field grow${addError ? " has-error" : ""}`}>
          <label htmlFor="new-name">Add a {text.one}</label>
          <input id="new-name" type="text" value={name} maxLength={kind === "categories" ? 100 : 150} required
            onChange={(event) => { setName(event.target.value); setAddError(""); }}
            placeholder={text.example} aria-invalid={addError ? "true" : undefined}
            aria-describedby={addError ? "new-name-error" : undefined} />
          {addError && <p className="field-error" id="new-name-error">{addError}</p>}
        </div>
        <button type="submit" className="btn btn-primary" disabled={adding || !name.trim()}>
          <Icon name="plus" size={18} /> {adding ? "Adding…" : "Add"}
        </button>
      </form>

      {notice?.kind === "success" && <Alert kind="success">{notice.text}</Alert>}
      {notice?.kind === "error" && <ErrorAlert error={notice.error} />}

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.length === 0 && (
        <EmptyState icon={text.icon} title={`No ${kind} yet`}>
          <p>Add the first one above. Reports cannot be sent until at least one exists.</p>
        </EmptyState>
      )}
      {data && data.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">{pluralize(data.length, text.one, kind)} · sorted A to Z</p>
          <div className="card table-card">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Used by</th>
                  <th scope="col">Added</th>
                  <th scope="col" className="actions-col"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {data.map((row) => (
                  <tr key={row.id}>
                    {editing?.id === row.id ? (
                      <td colSpan={4}>
                        <form className="inline-edit" onSubmit={rename}>
                          <label className="sr-only" htmlFor="rename-input">New name for {row.name}</label>
                          <input id="rename-input" type="text" autoFocus value={editing.name} required
                            maxLength={kind === "categories" ? 100 : 150}
                            onChange={(event) => setEditing({ ...editing, name: event.target.value, error: "" })}
                            onKeyDown={(event) => { if (event.key === "Escape") setEditing(null); }} />
                          <button type="submit" className="btn btn-primary btn-sm" disabled={busy || !editing.name.trim()}>
                            <Icon name="check" size={16} /> Save
                          </button>
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(null)}>Cancel</button>
                          {editing.error && <p className="field-error">{editing.error}</p>}
                        </form>
                      </td>
                    ) : (
                      <>
                        <td><span className="lookup-name"><Icon name={text.icon} size={16} /> {row.name}</span></td>
                        <td className="nowrap">{row.report_count ? pluralize(row.report_count, "report") : <span className="muted">Not used yet</span>}</td>
                        <td className="nowrap muted">{formatDateTime(row.created_at)}</td>
                        <td className="actions-col">
                          <div className="table-actions">
                            <button type="button" className="btn btn-secondary btn-sm"
                              onClick={() => setEditing({ id: row.id, name: row.name, error: "" })}>
                              <Icon name="edit" size={15} /> Rename
                            </button>
                            <button type="button" className="btn btn-danger-outline btn-sm" disabled={row.report_count > 0}
                              title={row.report_count > 0 ? "Used by reports, so it cannot be deleted. Rename it instead." : undefined}
                              onClick={() => setDeleting(row)}>
                              <Icon name="trash" size={15} /> Delete
                            </button>
                          </div>
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small table-note">A {text.one} that is used by reports cannot be deleted; rename it instead.</p>
        </section>
      )}

      <ConfirmDialog
        open={Boolean(deleting)}
        title={`Delete this ${text.one}?`}
        confirmLabel="Delete"
        danger
        busy={busy}
        onConfirm={remove}
        onCancel={() => setDeleting(null)}
      >
        {deleting && <p><strong>{deleting.name}</strong> is removed from the report forms. This cannot be undone.</p>}
      </ConfirmDialog>
    </>
  );
}
