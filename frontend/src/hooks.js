import { useCallback, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "./api";

/**
 * Loads data when the page opens (and again when `deps` change).
 *   const { data, error, loading, reload } = useAsync((signal) => api("/items/mine/", { signal }), []);
 * The old data stays on screen while new data is loading.
 */
export function useAsync(load, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    load(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ data, error: null, loading: false });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setState({ data: null, error, loading: false });
      });
    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  const reload = useCallback(() => setTick((value) => value + 1), []);
  return { ...state, reload };
}

// Sets the title of the browser tab.
export function usePageTitle(title) {
  useEffect(() => {
    document.title = `${title} · University Lost and Found`;
  }, [title]);
}

/**
 * A message that the previous page sent along with the redirect:
 *   navigate("/my/reports", { state: { flash: "Your report was sent." } })
 * It is read once and then removed from the history, so a refresh does not show it again.
 */
export function useFlash() {
  const location = useLocation();
  const navigate = useNavigate();
  const [flash] = useState(() => location.state?.flash || null);

  useEffect(() => {
    if (location.state?.flash) {
      navigate(`${location.pathname}${location.search}`, { replace: true, state: null });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return flash;
}

// The category and location lists for the drop-downs, read from MySQL through
// the API every time a page that uses them opens. The last list is kept only to
// show something at once while the fresh one loads, so a location that an
// administrator has just added appears without reloading the website.
let lookupsCache = null;
export function clearLookupsCache() {
  lookupsCache = null;
}

export function useLookups() {
  const [state, setState] = useState({ data: lookupsCache, error: null });

  useEffect(() => {
    let ignore = false;
    Promise.all([api("/categories/"), api("/locations/")])
      .then(([categories, locations]) => {
        lookupsCache = { categories, locations };
        if (!ignore) setState({ data: lookupsCache, error: null });
      })
      .catch((error) => {
        if (!ignore) setState((old) => ({ data: old.data, error }));
      });
    return () => {
      ignore = true;
    };
  }, []);

  return state;
}

// Keeps the errors of a form: { fields: { email: ["..."] }, general: ["..."] }  (see parseErrors in api.js)
export function useFormErrors() {
  const [errors, setErrors] = useState({ fields: {}, general: [] });
  // Takes away the error of one field, for example when the user starts to correct it.
  const clearField = useCallback((name) => {
    setErrors((previous) =>
      previous.fields[name] ? { ...previous, fields: { ...previous.fields, [name]: undefined } } : previous
    );
  }, []);
  return { errors, setErrors, clearField };
}

// Keeps the values of a form: const { values, setValues, onChange } = useForm({ email: "" }, clearField)
// `onEdit(name)` is called when the user changes a field.
export function useForm(initial, onEdit) {
  const [values, setValues] = useState(initial);
  const onChange = useCallback(
    (event) => {
      const { name, value } = event.target;
      setValues((previous) => ({ ...previous, [name]: value }));
      onEdit?.(name);
    },
    [onEdit]
  );
  return { values, setValues, onChange };
}
