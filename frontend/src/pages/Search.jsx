import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import Icon from "../components/Icon";
import ItemCard from "../components/ItemCard";
import { Alert, EmptyState, ErrorAlert, Field, Pagination, Spinner } from "../components/ui";
import { useAsync, useLookups, usePageTitle } from "../hooks";
import { pluralize, todayISO } from "../utils";

const FILTERS = ["keyword", "category", "location", "date"];

// What each of the two lists shows. The backend decides which reports are sent:
// GET /api/items/ gives approved lost reports, ?item_type=found approved found reports.
const KINDS = {
  lost: {
    title: "Search Items",
    pageTitle: "Search items",
    subtitle: "Lost items reported by students and staff, approved by an administrator.",
    dateLabel: "Date lost",
    query: {},
    empty: "No lost items match your search.",
    tip: (
      <>Found something that matches a report? <Link to="/report/found">Report it as found</Link>.</>
    ),
  },
  found: {
    title: "Found Items",
    pageTitle: "Found items",
    subtitle: "Items that were found on campus, approved by an administrator. Open yours and send a claim.",
    dateLabel: "Date found",
    query: { item_type: "found" },
    empty: "No found items match your search.",
    tip: (
      <>Not here yet? <Link to="/report/lost">Report your lost item</Link> so people can look for it.</>
    ),
  },
};

// Search approved reports of one kind. The filters live in the address bar,
// so a search can be shared and the browser's back button works.
export default function Search({ kind = "lost" }) {
  const text = KINDS[kind];
  usePageTitle(text.pageTitle);
  const [params, setParams] = useSearchParams();
  const lookups = useLookups();

  const paramText = params.toString();
  const applied = Object.fromEntries(FILTERS.map((name) => [name, params.get(name) || ""]));
  const page = Number(params.get("page")) || 1;

  const [form, setForm] = useState(applied);
  useEffect(() => {
    setForm(applied); // the back button or a link changed the address
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [paramText]);

  const results = useAsync(
    (signal) => api("/items/", { query: { ...applied, ...text.query, page: page > 1 ? page : "" }, signal }),
    [paramText, kind]
  );

  const onChange = (event) => setForm({ ...form, [event.target.name]: event.target.value });

  function search(event) {
    event.preventDefault();
    const next = {};
    FILTERS.forEach((name) => {
      if (form[name].trim()) next[name] = form[name].trim();
    });
    setParams(next); // a new search starts at page 1
  }

  function clear() {
    setForm(Object.fromEntries(FILTERS.map((name) => [name, ""])));
    setParams({});
  }

  function goToPage(number) {
    const next = new URLSearchParams(params);
    if (number > 1) next.set("page", number);
    else next.delete("page");
    setParams(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const { data, error, loading } = results;
  const categories = lookups.data?.categories || [];
  const locations = lookups.data?.locations || [];
  const filtered = FILTERS.some((name) => applied[name]);

  return (
    <>
      <section className="card search-panel">
        <div className="search-panel-head">
          <span className="icon-tile"><Icon name={kind === "found" ? "shield" : "search"} size={22} /></span>
          <div>
            <h1>{text.title}</h1>
            <p>{text.subtitle}</p>
          </div>
        </div>
        <form className="filters" onSubmit={search} role="search" aria-label={text.title}>
          <Field label="Keyword" name="keyword" type="search" placeholder="Search for item…"
            value={form.keyword} onChange={onChange} maxLength={100} />
          <Field as="select" label="Category" name="category" value={form.category} onChange={onChange}>
            <option value="">All categories</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </Field>
          <Field as="select" label="Location" name="location" value={form.location} onChange={onChange}>
            <option value="">All locations</option>
            {locations.map((location) => (
              <option key={location.id} value={location.id}>{location.name}</option>
            ))}
          </Field>
          <Field label={text.dateLabel} name="date" type="date" max={todayISO()} value={form.date} onChange={onChange} />
          <div className="filter-actions">
            <button type="submit" className="btn btn-primary">
              <Icon name="search" size={18} /> Search
            </button>
            <button type="button" className="btn btn-light" onClick={clear}>
              Clear
            </button>
          </div>
        </form>
      </section>

      {lookups.error && <ErrorAlert error={lookups.error} />}

      <section className={loading && data ? "results is-loading" : "results"} aria-live="polite">
        {loading && !data && <Spinner label="Searching…" />}

        {error && error.status === 404 && (
          <Alert kind="warning">
            That page does not exist (there are fewer results now).{" "}
            <button type="button" className="link-button" onClick={() => goToPage(1)}>Go to the first page</button>
          </Alert>
        )}
        {error && error.status !== 404 && <ErrorAlert error={error} onRetry={results.reload} />}

        {data && (
          <>
            <p className="result-count">{pluralize(data.count, "item")} found</p>
            {data.results.length === 0 ? (
              <EmptyState icon="search" title={filtered ? text.empty : `There are no ${kind} items yet`}>
                <p>{filtered ? "Try other words, or clear some of the filters." : text.tip}</p>
              </EmptyState>
            ) : (
              <div className="grid">
                {data.results.map((item) => (
                  <ItemCard key={item.id} item={item} />
                ))}
              </div>
            )}
            <Pagination data={data} page={page} onPage={goToPage} />
          </>
        )}
      </section>
    </>
  );
}
