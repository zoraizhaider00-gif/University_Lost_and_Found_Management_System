import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import Icon from "../components/Icon";
import { Alert, ConfirmDialog, EmptyState, ErrorAlert, PageHeader, Pagination, Spinner } from "../components/ui";
import { useAsync, usePageTitle } from "../hooks";
import { formatDate, formatDateTime, pluralize } from "../utils";

// What each button does: the dialog text and the message after it worked.
const ACTIONS = {
  deactivate: {
    title: "Disable this account?",
    confirm: "Disable the account",
    danger: true,
    text: (u) => <p><strong>{u.full_name}</strong> is logged out everywhere and cannot log in until the account is enabled again. Their reports and claims are kept.</p>,
    done: (u) => `${u.full_name}'s account was disabled.`,
  },
  activate: {
    title: "Enable this account?",
    confirm: "Enable the account",
    text: (u) => <p><strong>{u.full_name}</strong> can log in again.</p>,
    done: (u) => `${u.full_name}'s account was enabled.`,
  },
  "make-admin": {
    title: "Make this user an administrator?",
    confirm: "Make administrator",
    text: (u) => <p><strong>{u.full_name}</strong> gets the admin menu: approving reports, verifying claims and managing users, categories and locations.</p>,
    done: (u) => `${u.full_name} is now an administrator.`,
  },
  "remove-admin": {
    title: "Remove administrator rights?",
    confirm: "Remove rights",
    danger: true,
    text: (u) => <p><strong>{u.full_name}</strong> becomes a normal user and loses the admin pages.</p>,
    done: (u) => `${u.full_name} is now a normal user.`,
  },
};

// Staff only: every account, with search and filters; disable / enable, and roles (superusers).
export default function StaffUsers() {
  usePageTitle("Users");
  const { user: me } = useAuth();
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("page")) || 1;
  const search = params.get("search") || "";
  const role = params.get("role") || "";
  const status = params.get("status") || "";
  const [typed, setTyped] = useState(search);
  useEffect(() => setTyped(search), [search]);

  const { data, error, loading, reload } = useAsync(
    (signal) => api("/users/", { query: { search, role, status, page: page > 1 ? page : "" }, signal }),
    [search, role, status, page]
  );
  // Only a superuser may change roles; ask the backend about the logged-in account.
  const self = useAsync((signal) => api(`/users/${me.id}/`, { signal }), [me.id]);
  const canChangeRoles = Boolean(self.data?.is_superuser);

  const [ask, setAsk] = useState(null); // { user, action }
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);

  function update(changes) {
    const next = { search, role, status, ...changes };
    const clean = {};
    Object.entries(next).forEach(([key, value]) => { if (value && !(key === "page" && value <= 1)) clean[key] = value; });
    setParams(clean);
  }

  async function decide() {
    setBusy(true);
    try {
      const updated = await api(`/users/${ask.user.id}/${ask.action}/`, { method: "POST" });
      setNotice({ kind: "success", text: ACTIONS[ask.action].done(updated) });
    } catch (failure) {
      setNotice({ kind: "error", error: failure });
    } finally {
      setAsk(null);
      setBusy(false);
      reload();
    }
  }

  const action = ask && ACTIONS[ask.action];

  return (
    <>
      <PageHeader title="Users" subtitle="Every account on the website. Disable an account to stop it logging in." />

      <form className="card staff-toolbar" role="search" onSubmit={(event) => { event.preventDefault(); update({ search: typed.trim(), page: 1 }); }}>
        <div className="field grow">
          <label htmlFor="user-search">Search</label>
          <input id="user-search" type="search" maxLength={100} value={typed} onChange={(event) => setTyped(event.target.value)}
            placeholder="Name, e-mail or student ID" />
        </div>
        <div className="field">
          <label htmlFor="user-role">Role</label>
          <select id="user-role" value={role} onChange={(event) => update({ role: event.target.value, page: 1 })}>
            <option value="">All roles</option>
            <option value="user">Users</option>
            <option value="admin">Administrators</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="user-status">Status</label>
          <select id="user-status" value={status} onChange={(event) => update({ status: event.target.value, page: 1 })}>
            <option value="">Any status</option>
            <option value="active">Active</option>
            <option value="disabled">Disabled</option>
          </select>
        </div>
        <button type="submit" className="btn btn-primary"><Icon name="search" size={18} /> Search</button>
      </form>

      {notice?.kind === "success" && <Alert kind="success">{notice.text}</Alert>}
      {notice?.kind === "error" && <ErrorAlert error={notice.error} />}

      {loading && !data && <Spinner />}
      {error && <ErrorAlert error={error} onRetry={reload} />}
      {data && data.results.length === 0 && (
        <EmptyState icon="user" title="No users found">
          <p>Try another search or filter.</p>
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <section className={loading ? "results is-loading" : "results"}>
          <p className="result-count">{pluralize(data.count, "user")} · newest first</p>
          <div className="card table-card">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Role</th>
                  <th scope="col">Status</th>
                  <th scope="col">Activity</th>
                  <th scope="col">Joined</th>
                  <th scope="col" className="actions-col"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((u) => {
                  const isMe = u.id === me.id;
                  const locked = isMe || u.is_superuser;
                  return (
                    <tr key={u.id} className={u.is_active ? "" : "row-disabled"}>
                      <td>
                        <span className="person">
                          <span className={`person-avatar${u.role === "admin" ? " admin" : ""}`}>
                            <Icon name={u.role === "admin" ? "shield" : "user"} size={16} />
                          </span>
                          <span className="person-text">
                            <strong>{u.full_name}{isMe && <span className="muted"> (you)</span>}</strong>
                            <span className="muted">{u.email}{u.student_id ? ` · ID ${u.student_id}` : ""}</span>
                          </span>
                        </span>
                      </td>
                      <td>
                        <span className={`badge ${u.role === "admin" ? "badge-info" : "badge-neutral"}`}>
                          {u.is_superuser ? "Superuser" : u.role === "admin" ? "Administrator" : "User"}
                        </span>
                      </td>
                      <td><span className={`badge ${u.is_active ? "badge-success" : "badge-danger"}`}>{u.is_active ? "Active" : "Disabled"}</span></td>
                      <td className="nowrap muted">{pluralize(u.report_count, "report")} · {pluralize(u.claim_count, "claim")}</td>
                      <td className="nowrap muted" title={u.last_login ? `Last login ${formatDateTime(u.last_login)}` : "Never logged in"}>
                        {formatDate(u.date_joined.slice(0, 10))}
                      </td>
                      <td className="actions-col">
                        {locked ? (
                          <span className="muted small">{isMe ? "Your account" : "Change in admin panel"}</span>
                        ) : (
                          <div className="table-actions">
                            {canChangeRoles && (
                              u.role === "admin" ? (
                                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setAsk({ user: u, action: "remove-admin" })}>
                                  Remove admin
                                </button>
                              ) : (
                                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setAsk({ user: u, action: "make-admin" })}>
                                  <Icon name="shield" size={15} /> Make admin
                                </button>
                              )
                            )}
                            {u.is_active ? (
                              <button type="button" className="btn btn-danger-outline btn-sm" onClick={() => setAsk({ user: u, action: "deactivate" })}>
                                <Icon name="lock" size={15} /> Disable
                              </button>
                            ) : (
                              <button type="button" className="btn btn-primary btn-sm" onClick={() => setAsk({ user: u, action: "activate" })}>
                                <Icon name="check" size={15} /> Enable
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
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
        {ask && action.text(ask.user)}
      </ConfirmDialog>
    </>
  );
}
