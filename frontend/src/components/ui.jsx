import { useEffect, useId, useRef, useState } from "react";
import { parseErrors } from "../api";
import Icon from "./Icon";

// --- Messages -----------------------------------------------------------------

export function Alert({ kind = "info", title, children, className = "" }) {
  const icon = { info: "info", success: "check-circle", warning: "alert", error: "alert" }[kind];
  return (
    <div className={`alert alert-${kind} ${className}`.trim()} role={kind === "error" ? "alert" : "status"}>
      <Icon name={icon} />
      <div className="alert-text">
        {title && <strong>{title}</strong>}
        {children}
      </div>
    </div>
  );
}

// Shows the errors of a failed request (see parseErrors in api.js).
export function ErrorAlert({ error, onRetry }) {
  const { fields, general } = parseErrors(error);
  const messages = [...general, ...Object.values(fields).flat()];
  return (
    <Alert kind="error">
      {messages.map((message) => (
        <p key={message}>{message}</p>
      ))}
      {onRetry && (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onRetry}>
          Try again
        </button>
      )}
    </Alert>
  );
}

export function Spinner({ label = "Loading…" }) {
  return (
    <div className="spinner" role="status">
      <span className="spinner-ring" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

// level: 1 when the message is the whole page, 2 when it sits under the title of a page.
export function EmptyState({ icon = "box", title, level = 2, children }) {
  const Heading = `h${level}`;
  return (
    <div className="card empty">
      <span className="big-icon">
        <Icon name={icon} size={30} />
      </span>
      <Heading>{title}</Heading>
      {children}
    </div>
  );
}

// --- Labels -------------------------------------------------------------------

const ITEM_STATUS = {
  pending: ["Waiting for approval", "warning"],
  listed: ["Listed", "success"],
  closed: ["Closed", "neutral"],
  found: ["Found", "info"],
};
const CLAIM_STATUS = {
  pending: ["Pending", "warning"],
  under_review: ["Under review", "info"],
  approved: ["Approved", "success"],
  rejected: ["Rejected", "danger"],
  completed: ["Completed", "neutral"],
};

// The title of a report: its item name, or the category when it has no name.
export const itemName = (item) => item.title || item.category_name;

export function StatusBadge({ status, kind = "item" }) {
  const [label, tone] = (kind === "claim" ? CLAIM_STATUS : ITEM_STATUS)[status] || [status, "neutral"];
  return <span className={`badge badge-${tone}`}>{label}</span>;
}

export function TypeBadge({ type }) {
  return <span className={`badge badge-${type}`}>{type === "lost" ? "Lost" : "Found"}</span>;
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="subtitle">{subtitle}</p>}
      </div>
      {children && <div className="page-actions">{children}</div>}
    </div>
  );
}

// --- Form fields --------------------------------------------------------------

function FieldShell({ id, label, required, hint, error, children }) {
  return (
    <div className={`field${error ? " has-error" : ""}`}>
      <label htmlFor={id}>
        {label}
        {required && (
          <span className="req" aria-hidden="true">
            {" "}*
          </span>
        )}
      </label>
      {children}
      {hint && (
        <p className="hint" id={`${id}-hint`}>
          {hint}
        </p>
      )}
      {error && (
        <p className="field-error" id={`${id}-error`}>
          {error}
        </p>
      )}
    </div>
  );
}

const describedBy = (id, hint, error) =>
  [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;

// <Field label="Email" name="email" type="email" value=... onChange=... error="..." hint="..." />
// Use as="select" or as="textarea" for those controls.
// icon="mail" (optional) shows a small icon inside the input, on the left.
export function Field({ label, name, as: Control = "input", hint, error, icon, children, ...props }) {
  const id = `field-${name}`;
  const control = (
    <Control
      id={id}
      name={name}
      type={Control === "input" ? "text" : undefined}
      aria-invalid={error ? "true" : undefined}
      aria-describedby={describedBy(id, hint, error)}
      {...props}
    >
      {children}
    </Control>
  );
  return (
    <FieldShell id={id} label={label} required={props.required} hint={hint} error={error}>
      {icon ? (
        <div className="input-group has-icon">
          <span className="input-icon"><Icon name={icon} size={18} /></span>
          {control}
        </div>
      ) : (
        control
      )}
    </FieldShell>
  );
}

export function PasswordField({ label, name, hint, error, icon, ...props }) {
  const [visible, setVisible] = useState(false);
  const id = `field-${name}`;
  return (
    <FieldShell id={id} label={label} required={props.required} hint={hint} error={error}>
      <div className={`input-group${icon ? " has-icon" : ""}`}>
        {icon && <span className="input-icon"><Icon name={icon} size={18} /></span>}
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={describedBy(id, hint, error)}
          {...props}
        />
        <button
          type="button"
          className="input-addon"
          onClick={() => setVisible(!visible)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
        >
          <Icon name={visible ? "eye-off" : "eye"} size={18} />
        </button>
      </div>
    </FieldShell>
  );
}

// --- Confirmation window ------------------------------------------------------

export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel = "Confirm",
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}) {
  const ref = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault(); // the Esc key
        if (!busy) onCancel();
      }}
      onClick={(event) => {
        if (event.target === ref.current && !busy) onCancel(); // a click on the dark background
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onConfirm();
        }}
      >
        <h2 id={titleId}>{title}</h2>
        <div className="dialog-body">{children}</div>
        <div className="dialog-actions">
          <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className={`btn ${danger ? "btn-danger" : "btn-primary"}`} disabled={busy}>
            {busy ? "Please wait…" : confirmLabel}
          </button>
        </div>
      </form>
    </dialog>
  );
}

// --- Pages of a long list -----------------------------------------------------

// `data` is the answer of the backend: { count, next, previous, results }.
export function Pagination({ data, page, onPage }) {
  if (!data || (!data.next && !data.previous)) return null;
  // A full page tells us the page size; on the last page we know it is the last.
  const totalPages = data.next ? Math.ceil(data.count / data.results.length) : page;
  return (
    <nav className="pagination" aria-label="Pages">
      <button type="button" className="btn btn-secondary" disabled={!data.previous} onClick={() => onPage(page - 1)}>
        <Icon name="chevron-left" size={18} /> Previous
      </button>
      <span className="pagination-info">
        Page {page} of {totalPages}
      </span>
      <button type="button" className="btn btn-secondary" disabled={!data.next} onClick={() => onPage(page + 1)}>
        Next <Icon name="chevron-right" size={18} />
      </button>
    </nav>
  );
}
