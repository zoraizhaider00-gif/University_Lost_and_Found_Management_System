import { useEffect, useState } from "react";
import { MAX_PHOTO_SIZE_MB } from "../config";
import Icon from "./Icon";

/**
 * Lets the user choose pictures and shows a preview of each one.
 *   files:    the chosen File objects (kept by the page)
 *   onChange: called with the new list
 *   max:      how many pictures are allowed (1 = one picture that can be replaced)
 */
export default function PhotoPicker({ files, onChange, max, label = "Add photos" }) {
  const [problems, setProblems] = useState([]);
  const [previews, setPreviews] = useState([]);

  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file));
    setPreviews(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [files]);

  function add(event) {
    const picked = Array.from(event.target.files);
    event.target.value = ""; // so the same file can be chosen again
    const accepted = [];
    const refused = [];
    picked.forEach((file) => {
      if (!file.type.startsWith("image/")) refused.push(`${file.name} is not a picture.`);
      else if (file.size > MAX_PHOTO_SIZE_MB * 1024 * 1024) refused.push(`${file.name} is larger than ${MAX_PHOTO_SIZE_MB} MB.`);
      else accepted.push(file);
    });

    let next;
    if (max === 1) {
      next = accepted.length ? [accepted[accepted.length - 1]] : files;
    } else {
      next = [...files, ...accepted];
      if (next.length > max) {
        refused.push(`You can add at most ${max} photo${max === 1 ? "" : "s"}.`);
        next = next.slice(0, max);
      }
    }
    setProblems(refused);
    onChange(next);
  }

  function remove(index) {
    setProblems([]);
    onChange(files.filter((_, position) => position !== index));
  }

  const canAdd = max === 1 || files.length < max;
  return (
    <div className="photo-picker">
      <div className="previews">
        {files.map((file, index) => (
          <figure className="preview" key={`${file.name}-${index}`}>
            {previews[index] && <img src={previews[index]} alt={`Selected photo ${index + 1}`} />}
            <button type="button" className="preview-remove" onClick={() => remove(index)} aria-label={`Remove ${file.name}`}>
              <Icon name="x" size={14} />
            </button>
          </figure>
        ))}
        {canAdd && (
          <label className="add-photo">
            <Icon name="camera" size={22} />
            <span>{max === 1 && files.length ? "Change photo" : label}</span>
            <input type="file" accept="image/*" multiple={max > 1} onChange={add} />
          </label>
        )}
      </div>
      <p className="hint">
        Pictures only, up to {MAX_PHOTO_SIZE_MB} MB each{max > 1 ? `, at most ${max} in total` : ""}.
      </p>
      {problems.map((problem) => (
        <p className="field-error" key={problem} role="alert">
          {problem}
        </p>
      ))}
    </div>
  );
}
