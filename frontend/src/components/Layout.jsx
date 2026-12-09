import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { NOTIFICATIONS_CHANGED } from "../utils";
import Brand from "./Brand";
import Icon from "./Icon";

const linkClass = ({ isActive }) => (isActive ? "nav-link active" : "nav-link");

// The frame around every page: the top bar with the menu, and the footer.
export default function Layout() {
  const { user, isStaff, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const mainRef = useRef(null);

  // On every new page: close the phone menu, go to the top and put the keyboard focus on the content.
  useEffect(() => {
    setMenuOpen(false);
    window.scrollTo(0, 0);
    mainRef.current?.focus({ preventScroll: true });
  }, [pathname]);

  // The number on the bell: checked on every new page, every minute, and when
  // the notifications page says something was read.
  const [unread, setUnread] = useState(0);
  useEffect(() => {
    if (!user) return undefined;
    let ignore = false;
    const check = () =>
      api("/notifications/unread-count/")
        .then((data) => { if (!ignore) setUnread(data.unread); })
        .catch(() => {}); // the bell is not important enough to show an error
    check();
    const timer = setInterval(check, 60000);
    window.addEventListener(NOTIFICATIONS_CHANGED, check);
    return () => {
      ignore = true;
      clearInterval(timer);
      window.removeEventListener(NOTIFICATIONS_CHANGED, check);
    };
  }, [user, pathname]);

  // Does the whole menu fit next to the logo? It is measured, not guessed from
  // the screen width, because the width it needs depends on the links shown
  // (staff see one more), the user's name, the number on the bell and the font
  // the browser has. If it does not fit, the menu moves behind the menu button
  // (class "nav-compact"), so nothing, not even Log out, is ever cut off.
  const headerRef = useRef(null);
  useLayoutEffect(() => {
    let frame = 0;
    const fit = () => {
      const header = headerRef.current;
      const inner = header?.querySelector(".header-inner");
      if (!inner) return;
      header.classList.remove("nav-compact"); // lay out the full menu, measure, decide; all before the screen is painted
      header.classList.toggle("nav-compact", inner.scrollWidth > inner.clientWidth + 1);
    };
    const onResize = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(fit);
    };
    fit();
    document.fonts?.ready.then(fit); // the web font can change the widths after it loads
    window.addEventListener("resize", onResize);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", onResize);
    };
  }, [user, isStaff, unread]);

  async function handleLogout() {
    await logout();
    navigate("/", { replace: true });
  }

  return (
    <div className="app">
      <a href="#main" className="skip-link">
        Skip to the content
      </a>
      <header className="site-header" ref={headerRef}>
        <div className="container header-inner">
          <Link to={user ? "/dashboard" : "/"} className="brand" aria-label="University Lost & Found, The University of Lahore: home">
            <Brand />
          </Link>

          <button
            type="button"
            className="menu-toggle"
            aria-expanded={menuOpen}
            aria-controls="site-nav"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            <Icon name={menuOpen ? "x" : "menu"} size={22} />
            <span className="sr-only">{menuOpen ? "Close the menu" : "Open the menu"}</span>
          </button>

          <nav id="site-nav" className={`site-nav${menuOpen ? " open" : ""}`} aria-label="Main">
            {user ? (
              <>
                {isStaff ? (
                  // Administrators get their own menu: the work they do, not the student pages.
                  <>
                    <NavLink to="/dashboard" className={linkClass}>Dashboard</NavLink>
                    <NavLink to="/staff/reports" className={linkClass}>Approve Reports</NavLink>
                    <NavLink to="/staff/claims" className={linkClass}>Verify Claims</NavLink>
                    <NavLink to="/items" end className={linkClass}>Search Items</NavLink>
                    <NavLink to="/staff/activity" className={linkClass}>Activity Log</NavLink>
                  </>
                ) : (
                  <>
                    <NavLink to="/dashboard" className={linkClass}>Dashboard</NavLink>
                    <NavLink to="/items" end className={linkClass}>Search Items</NavLink>
                    <NavLink to="/found" className={linkClass}>Found Items</NavLink>
                    <NavLink to="/report/lost" className={linkClass}>Report Lost</NavLink>
                    <NavLink to="/report/found" className={linkClass}>Report Found</NavLink>
                    <NavLink to="/my/reports" className={linkClass}>My Reports</NavLink>
                    <NavLink to="/my/claims" className={linkClass}>My Claims</NavLink>
                  </>
                )}
                <span className="nav-spacer" />
                <NavLink to="/notifications" className={({ isActive }) => `bell-link${isActive ? " active" : ""}`}
                  aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}>
                  <Icon name="bell" size={20} />
                  {unread > 0 && <span className="bell-count" aria-hidden="true">{unread > 99 ? "99+" : unread}</span>}
                  <span className="bell-text">Notifications</span>
                </NavLink>
                <span className="user-chip" title={`${user.full_name} (${user.email})${isStaff ? " · Administrator" : ""}`}>
                  <span className="user-avatar"><Icon name={isStaff ? "shield" : "user"} size={17} /></span>
                  <span className="user-name">{user.full_name.split(" ")[0]}</span>
                  {isStaff && <span className="role-tag">Admin</span>}
                </span>
                <button type="button" className="btn btn-secondary btn-sm logout-btn" onClick={handleLogout}>
                  <Icon name="logout" size={16} /> Log out
                </button>
              </>
            ) : (
              <>
                <NavLink to="/" end className={linkClass}>Home</NavLink>
                <NavLink to="/login" className={linkClass}>Login</NavLink>
                <Link to="/register" className="btn btn-primary nav-cta">Create Account</Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main id="main" className="container main" ref={mainRef} tabIndex={-1}>
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="container footer-inner">
          <span><strong>University Lost &amp; Found</strong> · The University of Lahore</span>
          <span>Lost and Found Management System</span>
        </div>
      </footer>
    </div>
  );
}
