import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, parseErrors } from "../api";
import { useAuth } from "../auth";
import Icon from "../components/Icon";
import PhotoPicker from "../components/PhotoPicker";
import { Alert, EmptyState, ErrorAlert, Field, PageHeader, Spinner } from "../components/ui";
import { ADMIN_URL, MAX_PHOTOS_PER_ITEM } from "../config";
import { useAsync, useForm, useFormErrors, useLookups, usePageTitle } from "../hooks";
import { firstError, focusFirstError, todayISO } from "../utils";
import NotFound from "./NotFound";

// One page for the three jobs:
//   /report, /report/lost, /report/found   report a new item
//   /items/:id/edit                        change your own report
export default function ReportForm() {
  const { id, type } = useParams();
  const editing = Boolean(id);
  const { user } = useAuth();
  const item = useAsync((signal) => (editing ? api(`/items/${id}/`, { signal }) : Promise.resolve(null)), [id]);
  usePageTitle(editing ? "Change your report" : "Report an item");

  if (!editing && type && !["lost", "found"].includes(type)) return <NotFound />;
  if (editing && item.loading && !item.data) return <Spinner />;
  if (item.error?.status === 404) return <NotFound />;
  if (item.error) return <ErrorAlert error={item.error} onRetry={item.reload} />;

  if (editing && item.data.reporter !== user.id) {
    return (
      <EmptyState icon="lock" level={1} title="Not your report">
        <p>You can only change reports that you made yourself.</p>
        <Link className="btn btn-primary" to={`/items/${id}`}>Back to the report</Link>
      </EmptyState>
    );
  }
  if (editing && item.data.status === "closed") {
    return (
      <EmptyState icon="lock" level={1} title="This report is closed">
        <p>A closed report cannot be changed any more.</p>
        <Link className="btn btn-primary" to={`/items/${id}`}>Back to the report</Link>
      </EmptyState>
    );
  }
  return <ReportFormBody key={id || type || "new"} item={item.data} initialType={type} />;
}

function ReportFormBody({ item, initialType }) {
  const editing = Boolean(item);
  const navigate = useNavigate();
  const { isStaff } = useAuth();
  const lookups = useLookups();
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({
    item_type: item?.item_type || initialType || "",
    title: item?.title || "",
    category: item ? String(item.category) : "",
    location: item ? String(item.location) : "",
    date: item?.date || "",
    description: item?.description || "",
    identifying_features: item?.identifying_features || "",
  }, clearField);
  const [newPhotos, setNewPhotos] = useState([]);
  const [removedIds, setRemovedIds] = useState([]); // photos of the report that will be deleted
  const [busy, setBusy] = useState(false);

  const keptPhotos = (item?.photos || []).filter((photo) => !removedIds.includes(photo.id));
  const freeSlots = MAX_PHOTOS_PER_ITEM - keptPhotos.length;
  const categories = lookups.data?.categories || [];
  const locations = lookups.data?.locations || [];

  function check() {
    const fields = {};
    if (!values.item_type) fields.item_type = ["Choose if you lost or found the item."];
    if (!values.title.trim()) fields.title = ["Give the item a short name."];
    if (!values.category) fields.category = ["Choose a category."];
    if (!values.location) fields.location = ["Choose a location."];
    if (!values.date) fields.date = ["Choose the date."];
    else if (values.date > todayISO()) fields.date = ["The date cannot be in the future."];
    if (!values.description.trim()) fields.description = ["Describe the item."];
    if (newPhotos.length > freeSlots) {
      fields.photos = [`A report can have at most ${MAX_PHOTOS_PER_ITEM} photos. Remove some.`];
    }
    return fields;
  }

  async function onSubmit(event) {
    event.preventDefault();
    const fields = check();
    if (Object.keys(fields).length) {
      setErrors({ fields, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    const form = new FormData();
    if (!editing) form.append("item_type", values.item_type);
    form.append("title", values.title.trim());
    form.append("category", values.category);
    form.append("location", values.location);
    form.append("date", values.date);
    form.append("description", values.description.trim());
    form.append("identifying_features", values.identifying_features.trim());
    newPhotos.forEach((file) => form.append("uploaded_photos", file));
    removedIds.forEach((photoId) => form.append("remove_photos", photoId));

    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      if (editing) {
        const saved = await api(`/items/${item.id}/`, { method: "PATCH", body: form });
        const note = item.status === "listed" ? " It is waiting for approval again." : "";
        navigate(`/items/${saved.id}`, { state: { flash: `Your changes were saved.${note}` } });
      } else {
        await api("/items/", { method: "POST", body: form });
        navigate("/my/reports", {
          state: { flash: "Your report was sent. It will appear in the search after an administrator approves it." },
        });
      }
    } catch (error) {
      const parsed = parseErrors(error);
      // The backend names the photos "uploaded_photos"; the form shows them under the photo picker.
      if (parsed.fields.uploaded_photos) parsed.fields.photos = parsed.fields.uploaded_photos;
      setErrors(parsed);
      focusFirstError(formRef.current);
      setBusy(false);
    }
  }

  const emptyLists = [categories.length === 0 && "categories", locations.length === 0 && "locations"].filter(Boolean);
  const noLists = Boolean(lookups.data) && emptyLists.length > 0;

  return (
    <>
      <Link to={editing ? `/items/${item.id}` : "/dashboard"} className="back-link">
        <Icon name="arrow-left" size={18} /> Back
      </Link>
      <PageHeader
        title={editing ? "Change your report" : "Report an item"}
        subtitle={editing ? "Change what is wrong, then save." : "Tell us what was lost or found. Photos help a lot."}
      />

      {lookups.error && <ErrorAlert error={lookups.error} />}
      {noLists && (
        <Alert kind="warning" title={`There are no ${emptyLists.join(" or ")} yet.`}>
          {isStaff ? (
            <>
              Add {emptyLists.join(" and ")} in the{" "}
              <a href={`${ADMIN_URL}items/${emptyLists[0] === "categories" ? "category" : "location"}/add/`}
                target="_blank" rel="noopener noreferrer">admin panel</a>, then come back to this page.
            </>
          ) : (
            <>An administrator has to add {emptyLists.join(" and ")} before reports can be made.</>
          )}
        </Alert>
      )}
      {editing && item.status === "listed" && (
        <Alert kind="info">
          This report is visible in the search. After you save changes it waits for an administrator to approve it again.
        </Alert>
      )}
      {errors.general.map((message) => (
        <Alert kind="error" key={message}>{message}</Alert>
      ))}

      <form ref={formRef} className="card form-card" onSubmit={onSubmit} noValidate>
        {!editing && (
          <fieldset className="type-choice">
            <legend>What happened?</legend>
            <label className={`choice choice-lost${values.item_type === "lost" ? " selected" : ""}`}>
              <input type="radio" name="item_type" value="lost" checked={values.item_type === "lost"} onChange={onChange}
                aria-invalid={errors.fields.item_type ? "true" : undefined} />
              <span className="choice-icon" aria-hidden="true"><Icon name="search" size={20} /></span>
              <span><strong>Report Lost</strong><small>I lost something on campus</small></span>
            </label>
            <label className={`choice choice-found${values.item_type === "found" ? " selected" : ""}`}>
              <input type="radio" name="item_type" value="found" checked={values.item_type === "found"} onChange={onChange}
                aria-invalid={errors.fields.item_type ? "true" : undefined} />
              <span className="choice-icon" aria-hidden="true"><Icon name="box" size={20} /></span>
              <span><strong>Report Found</strong><small>I found something on campus</small></span>
            </label>
            {firstError(errors, "item_type") && <p className="field-error">{firstError(errors, "item_type")}</p>}
          </fieldset>
        )}

        <Field label="Item name" name="title" required maxLength={120} value={values.title} onChange={onChange}
          placeholder="For example: Black leather wallet" error={firstError(errors, "title")} />

        <div className="form-grid">
          <Field as="select" label="Category" name="category" required value={values.category} onChange={onChange}
            error={firstError(errors, "category")}>
            <option value="">Choose a category</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </Field>
          <Field as="select" label="Location" name="location" required value={values.location} onChange={onChange}
            error={firstError(errors, "location")}>
            <option value="">Choose a location</option>
            {locations.map((location) => (
              <option key={location.id} value={location.id}>{location.name}</option>
            ))}
          </Field>
          <Field label={`Date ${values.item_type === "found" ? "found" : values.item_type === "lost" ? "lost" : "lost or found"}`}
            name="date" type="date" required max={todayISO()} value={values.date} onChange={onChange}
            error={firstError(errors, "date")} />
        </div>

        <Field as="textarea" label="Description" name="description" rows={5} required maxLength={2000} value={values.description}
          onChange={onChange} error={firstError(errors, "description")}
          hint="Colour, brand, size, marks, what was inside... Do not write phone numbers or other private details." />

        <Field as="textarea" label="Private identifying details (optional)" name="identifying_features" rows={3}
          maxLength={1000} value={values.identifying_features} onChange={onChange}
          error={firstError(errors, "identifying_features")}
          hint="Serial number, contents, hidden marks... Only you and the administrators can see this. It helps them check claims." />

        <div className="field">
          <span className="label">Photos (optional)</span>
          {keptPhotos.length > 0 || removedIds.length > 0 ? (
            <div className="previews existing">
              {item.photos.map((photo) => {
                const removed = removedIds.includes(photo.id);
                return (
                  <figure className={`preview${removed ? " is-removed" : ""}`} key={photo.id}>
                    <img src={photo.image} alt="A photo of this report" />
                    <button type="button" className="preview-remove"
                      aria-label={removed ? "Keep this photo" : "Remove this photo"} aria-pressed={removed}
                      onClick={() => {
                        setRemovedIds(removed ? removedIds.filter((x) => x !== photo.id) : [...removedIds, photo.id]);
                        clearField("photos");
                      }}>
                      <Icon name={removed ? "plus" : "x"} size={14} />
                    </button>
                    {removed && <figcaption>Will be removed</figcaption>}
                  </figure>
                );
              })}
            </div>
          ) : null}
          <PhotoPicker files={newPhotos} max={Math.max(freeSlots, 0)} label="Add photos"
            onChange={(files) => { setNewPhotos(files); clearField("photos"); }} />
          {firstError(errors, "photos") && (
            <div className="photo-errors" role="alert">
              {errors.fields.photos.map((message) => (
                <p className="field-error" key={message}>{message}</p>
              ))}
            </div>
          )}
        </div>

        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={busy || Boolean(noLists)}>
            {busy ? "Saving…" : editing ? "Save changes" : "Send the report"}
          </button>
          <Link className="btn btn-secondary" to={editing ? `/items/${item.id}` : "/dashboard"}>Cancel</Link>
        </div>
      </form>
    </>
  );
}
