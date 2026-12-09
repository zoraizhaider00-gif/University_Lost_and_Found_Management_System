import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, parseErrors } from "../api";
import { useAuth } from "../auth";
import Icon from "../components/Icon";
import ItemCard from "../components/ItemCard";
import PhotoPicker from "../components/PhotoPicker";
import { Alert, EmptyState, ErrorAlert, Field, PageHeader, Spinner } from "../components/ui";
import { useAsync, useForm, useFormErrors, usePageTitle } from "../hooks";
import { firstError, focusFirstError } from "../utils";
import NotFound from "./NotFound";

// Send a claim for a found item: a description and a photo as proof.
export default function ClaimForm() {
  const { id } = useParams();
  const { user } = useAuth();
  const item = useAsync((signal) => api(`/items/${id}/`, { signal }), [id]);
  usePageTitle("Claim an item");

  if (item.loading && !item.data) return <Spinner />;
  if (item.error?.status === 404) return <NotFound />;
  if (item.error) return <ErrorAlert error={item.error} onRetry={item.reload} />;

  const found = item.data;
  const reason =
    found.reporter === user.id
      ? "This is your own report, so you cannot claim it."
      : found.item_type !== "found"
        ? "Claims can only be sent for found items."
        : found.status !== "listed"
          ? "This item is not available for claims."
          : null;
  if (reason) {
    return (
      <EmptyState icon="lock" level={1} title="You cannot claim this item">
        <p>{reason}</p>
        <Link className="btn btn-primary" to={`/items/${id}`}>Back to the item</Link>
      </EmptyState>
    );
  }
  return <ClaimFormBody item={found} />;
}

function ClaimFormBody({ item }) {
  const navigate = useNavigate();
  const formRef = useRef(null);
  const { errors, setErrors, clearField } = useFormErrors();
  const { values, onChange } = useForm({ proof: "" }, clearField);
  const [photo, setPhoto] = useState([]);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    const fields = {};
    if (!values.proof.trim()) fields.proof = ["Describe how you can prove that the item is yours."];
    if (photo.length === 0) fields.proof_photo = ["Add a photo as proof."];
    if (Object.keys(fields).length) {
      setErrors({ fields, general: [] });
      focusFirstError(formRef.current);
      return;
    }
    const form = new FormData();
    form.append("item", item.id);
    form.append("proof", values.proof.trim());
    form.append("proof_photo", photo[0]);

    setBusy(true);
    setErrors({ fields: {}, general: [] });
    try {
      await api("/claims/", { method: "POST", body: form });
      navigate("/my/claims", {
        state: { flash: "Your claim was sent. An administrator will check it, and you will get an e-mail with the decision." },
      });
    } catch (error) {
      const parsed = parseErrors(error);
      // An error about the item itself (for example "You have already submitted a claim") goes to the top.
      if (parsed.fields.item) {
        parsed.general.push(...parsed.fields.item);
        delete parsed.fields.item;
      }
      setErrors(parsed);
      focusFirstError(formRef.current);
      setBusy(false);
    }
  }

  return (
    <>
      <Link to={`/items/${item.id}`} className="back-link">
        <Icon name="arrow-left" size={18} /> Back to the item
      </Link>
      <PageHeader title="Claim this item" subtitle="Prove that it is yours. An administrator checks every claim." />

      <div className="claim-layout">
        <ItemCard item={item} />
        <div>
          {errors.general.map((message) => (
            <Alert kind="error" key={message}>
              {message} {message.includes("already") && <Link to="/my/claims">See my claims</Link>}
            </Alert>
          ))}
          <form ref={formRef} className="card form-card" onSubmit={onSubmit} noValidate>
            <Field as="textarea" label="How can you prove it is yours?" name="proof" rows={6} required maxLength={2000}
              value={values.proof} onChange={onChange} error={firstError(errors, "proof")}
              hint="Write something only the owner knows: marks, what is inside, when and where you lost it." />
            <div className="field">
              <span className="label">Photo as proof *</span>
              <PhotoPicker files={photo} max={1} label="Choose a photo"
                onChange={(files) => { setPhoto(files); clearField("proof_photo"); }} />
              {firstError(errors, "proof_photo") && (
                <p className="field-error" role="alert">{errors.fields.proof_photo[0]}</p>
              )}
              <p className="hint">For example a photo of you with the item, a receipt, or a picture from before.</p>
            </div>
            <div className="form-actions">
              <button type="submit" className="btn btn-primary" disabled={busy}>
                {busy ? "Sending…" : "Send the claim"}
              </button>
              <Link className="btn btn-secondary" to={`/items/${item.id}`}>Cancel</Link>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}
