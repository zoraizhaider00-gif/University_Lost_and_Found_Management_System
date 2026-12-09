import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import heroImage from "../assets/campus-hero.jpg";
import Icon from "../components/Icon";
import { Field } from "../components/ui";
import { usePageTitle } from "../hooks";
import { EMAIL_DOMAIN } from "../config";

const STEPS = [
  { icon: "search", title: "Search", text: "Look for your lost item using our search system." },
  { icon: "file-plus", title: "Report", text: "Report a lost or found item in a few clicks." },
  { icon: "shield", title: "Claim", text: "Submit a claim and verify ownership to recover your item." },
];

// The first page a visitor sees.
export default function Home() {
  usePageTitle("Lost or found something on campus?");
  const navigate = useNavigate();
  const [keyword, setKeyword] = useState("");

  // The search page needs a login: a visitor is asked to log in and then lands on the results.
  function quickSearch(event) {
    event.preventDefault();
    const text = keyword.trim() ? `?${new URLSearchParams({ keyword: keyword.trim() })}` : "";
    navigate(`/items${text}`);
  }

  return (
    <>
      <section className="home-hero" aria-labelledby="hero-title">
        <div className="home-hero-copy">
          <span className="eyebrow">The University of Lahore</span>
          <h1 id="hero-title">University<br />Lost &amp; Found</h1>
          <p className="lead">
            Find lost items or report found items easily and help keep our campus community connected.
          </p>
          <div className="hero-actions">
            <Link className="btn btn-primary btn-lg" to="/items">
              Search Items <Icon name="arrow-right" size={18} />
            </Link>
            <Link className="btn btn-ghost-light btn-lg" to="/report">Report an Item</Link>
          </div>
          <p className="hero-note">
            New here? <Link to="/register">Create an account</Link> with your university e-mail (@{EMAIL_DOMAIN}).
          </p>
        </div>
        <div className="home-hero-visual" aria-hidden="true">
          <img src={heroImage} alt="" />
        </div>
      </section>

      <section className="how" aria-labelledby="how-it-works">
        <h2 id="how-it-works" className="section-title">How It Works?</h2>
        <ol className="steps">
          {STEPS.map((step, index) => (
            <StepCard key={step.title} number={index + 1} {...step} last={index === STEPS.length - 1} />
          ))}
        </ol>
      </section>

      <section className="card quick-search" aria-labelledby="quick-search-title">
        <div className="quick-search-head">
          <span className="icon-tile"><Icon name="search" size={22} /></span>
          <div>
            <h2 id="quick-search-title">Quick search</h2>
            <p>Search the approved lost item reports. You will be asked to log in first.</p>
          </div>
        </div>
        <form onSubmit={quickSearch} role="search" aria-label="Quick search">
          <Field label="Keyword" name="quick_keyword" type="search" icon="search" placeholder="Search for item…"
            value={keyword} maxLength={100} onChange={(event) => setKeyword(event.target.value)} />
          <button type="submit" className="btn btn-primary btn-lg">Search</button>
        </form>
      </section>
    </>
  );
}

function StepCard({ number, icon, title, text, last }) {
  return (
    <>
      <li className="card step">
        <div className="step-top">
          <span className="step-number">{number}</span>
          <span className="step-icon"><Icon name={icon} size={30} /></span>
        </div>
        <h3>{title}</h3>
        <p>{text}</p>
      </li>
      {!last && (
        <li className="step-arrow" aria-hidden="true">
          <Icon name="arrow-right" size={28} />
        </li>
      )}
    </>
  );
}
