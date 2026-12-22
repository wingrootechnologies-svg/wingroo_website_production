import { useState, useEffect } from "react";
import { NavLink, Link, Outlet, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/Auth";
import logo from "../assets/WINGROO.jpeg";

export function Brand({ prefix = "/internship" }) {
  return (
    <Link className="shell-brand" to={prefix || "/internship"} aria-label="Wingroo Internship Portal">
      <img src="/logo.png" alt="Wingroo Technologies" className="shell-brand-logo" />
      <div className="brand-text">
        <span className="brand-title">WINGROO</span>
        <span className="brand-subtitle">TECHNOLOGIES</span>
      </div>
      <span className="shell-brand-tag">PORTAL</span>
    </Link>
  );
}

export default function Shell() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const roleUpper = (user?.role || "").toUpperCase();
  const admin = roleUpper === "ADMIN";
  const counseller = roleUpper === "COUNSELLER";
  const staff = admin || counseller;
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";

  // Auto-close mobile menu on route change
  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  async function leave() {
    try {
      await logout();
    } finally {
      navigate(`${prefix || "/internship"}/login`);
    }
  }

  const adminLinks = [
    [`${prefix}/admin/dashboard`, "grid", "Dashboard"],
    [`${prefix}/admin/students`, "people", "Candidates"],
    [`${prefix}/admin/leads`, "megaphone", "Leads"],
    [`${prefix}/admin/counsellors`, "person-badge", "Counsellors"],
    [`${prefix}/admin/certificates`, "patch-check", "Certificates"],
    [`${prefix}/admin/reports`, "bar-chart-line", "Reports"],
    [`${prefix}/admin/settings`, "gear", "Settings"],
    [`${prefix}/verify`, "qr-code-scan", "Verify certificate"],
  ];

  const counsellerLinks = [
    [`${prefix}/counseller/dashboard`, "grid", "Dashboard"],
    [`${prefix}/counseller/candidates`, "people", "Candidates"],
    [`${prefix}/counseller/leads`, "megaphone", "Leads"],
  ];

  const staffLinks = counseller ? counsellerLinks : adminLinks;

  const userInitial = (user?.full_name || user?.email || 'U')[0]?.toUpperCase();

  return (
    <div className={`app-shell ${staff ? "admin-shell" : ""}`}>
      {/* Mobile Drawer Backdrop */}
      {open && (
        <div
          className="mobile-backdrop is-visible"
          onClick={() => setOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Top Navigation Bar */}
      <header className="topbar">
        <Brand prefix={prefix} />

        {/* Mobile Hamburger Toggle Button */}
        <button
          className="btn btn-light mobile-toggle"
          aria-label="Toggle navigation"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          <i aria-hidden="true" className={`bi bi-${open ? "x-lg" : "list"} fs-4`} />
        </button>

        {/* Desktop Top Links (Hidden on Mobile) */}
        <nav className="desktop-toplinks" aria-label="Desktop navigation">
          <a href="/" className="shell-link-btn" title="Back to Main Website">
            <i className="bi bi-arrow-left me-1"></i> Main Site
          </a>
          {!user ? (
            <>
              <NavLink to={prefix || "/internship"} end className="shell-nav-link">Home</NavLink>
              <NavLink to={`${prefix}/register`} className="shell-nav-link fw-semibold text-primary">
                <i className="bi bi-person-plus-fill me-1"></i> First Time Register
              </NavLink>
              <NavLink to={`${prefix}/login`} className="shell-nav-link">
                <i className="bi bi-box-arrow-in-right me-1"></i> View Status & Login
              </NavLink>
              <NavLink to={`${prefix}/verify`} className="shell-nav-link">Verify certificate</NavLink>
            </>
          ) : (
            <div className="d-flex align-items-center gap-3">
              <NavLink to={prefix || "/internship"} end className="shell-nav-link">Home</NavLink>
              <div className="shell-user-pill">
                <div className={`shell-user-avatar ${staff ? 'avatar-admin' : 'avatar-student'}`}>
                  {userInitial}
                </div>
                <div className="shell-user-info">
                  <span className="shell-user-name">{user.full_name?.split(' ')[0] || user.full_name}</span>
                  <span className="shell-user-role">{admin ? 'Admin' : counseller ? 'Counseller' : 'Candidate'}</span>
                </div>
              </div>
              <NavLink
                to={admin ? `${prefix}/admin/dashboard` : counseller ? `${prefix}/counseller/dashboard` : `${prefix}/student/dashboard`}
                className="shell-nav-link"
              >
                Dashboard
              </NavLink>
              {!counseller && (
                <NavLink to={`${prefix}/verify`} className="shell-nav-link">Verify certificate</NavLink>
              )}
              <button
                className="btn btn-outline-danger btn-sm rounded-pill px-3"
                onClick={leave}
              >
                Logout
              </button>
            </div>
          )}
        </nav>
      </header>

      {/* Mobile Navigation Drawer / Dropdown */}
      <nav
        className={`portal-mobile-drawer ${open ? "is-open" : ""}`}
        aria-label="Mobile navigation"
      >
        <div className="p-3 border-bottom d-flex justify-content-between align-items-center bg-light">
          <span className="small fw-bold text-uppercase text-secondary">Menu</span>
          <button
            type="button"
            className="btn-close"
            aria-label="Close"
            onClick={() => setOpen(false)}
          />
        </div>

        <div className="mobile-nav-content p-3">
          <a href="/" className="btn btn-outline-secondary btn-sm w-100 mb-3 text-start">
            <i className="bi bi-arrow-left me-2"></i> Return to Main Website
          </a>
          {!user ? (
            <div className="d-flex flex-column gap-2">
              <NavLink to={prefix || "/internship"} end className="mobile-nav-link" onClick={() => setOpen(false)}>
                <i className="bi bi-house me-2"></i> Home
              </NavLink>
              <NavLink to={`${prefix}/register`} className="mobile-nav-link fw-bold text-primary" onClick={() => setOpen(false)}>
                <i className="bi bi-person-plus-fill me-2"></i> First Time Register
              </NavLink>
              <NavLink to={`${prefix}/login`} className="mobile-nav-link" onClick={() => setOpen(false)}>
                <i className="bi bi-box-arrow-in-right me-2"></i> View Status & Login
              </NavLink>
              <NavLink to={`${prefix}/verify`} className="mobile-nav-link" onClick={() => setOpen(false)}>
                <i className="bi bi-qr-code-scan me-2"></i> Verify Certificate
              </NavLink>
            </div>
          ) : (
            <div className="d-flex flex-column gap-2">
              <div className="p-2 mb-2 bg-light rounded border">
                <div className="fw-bold text-dark">{user.full_name}</div>
                <small className="text-muted d-block">{user.email}</small>
                <span className="badge text-bg-primary mt-1">{user.role}</span>
              </div>

              <NavLink to={prefix || "/internship"} end className="mobile-nav-link" onClick={() => setOpen(false)}>
                <i className="bi bi-house me-2"></i> Home
              </NavLink>

              {staff ? (
                <>
                  <div className="eyebrow my-2 px-1">WORKSPACE</div>
                  {staffLinks.map(([to, icon, label]) => (
                    <NavLink
                      key={to}
                      to={to}
                      className="mobile-nav-link"
                      onClick={() => setOpen(false)}
                    >
                      <i className={`bi bi-${icon} me-2`}></i> {label}
                    </NavLink>
                  ))}
                </>
              ) : (
                <>
                  <NavLink
                    to={`${prefix}/student/dashboard`}
                    className="mobile-nav-link"
                    onClick={() => setOpen(false)}
                  >
                    <i className="bi bi-grid me-2"></i> Candidate Dashboard
                  </NavLink>
                  <NavLink
                    to={`${prefix}/verify`}
                    className="mobile-nav-link"
                    onClick={() => setOpen(false)}
                  >
                    <i className="bi bi-qr-code-scan me-2"></i> Verify Certificate
                  </NavLink>
                </>
              )}

              <hr className="my-2" />
              <button
                className="btn btn-outline-danger w-100 mt-1 d-flex align-items-center justify-content-center gap-2"
                onClick={() => {
                  setOpen(false);
                  leave();
                }}
              >
                <i className="bi bi-box-arrow-right"></i> Logout
              </button>
            </div>
          )}
        </div>
      </nav>

      {/* Desktop Admin / Counseller Sidebar (Visible only on desktop screens) */}
      {staff && (
        <aside className="sidebar desktop-only">
          <div className="eyebrow mb-4">WORKSPACE</div>
          {staffLinks.map(([to, icon, label]) => (
            <NavLink key={to} to={to}>
              <i aria-hidden="true" className={`bi bi-${icon}`} />
              {label}
            </NavLink>
          ))}
          <div className="sidebar-note">
            <i aria-hidden="true" className="bi bi-shield-check" />
            <p>
              Every certificate.
              <br />
              Accounted for.
            </p>
          </div>
        </aside>
      )}

      {/* Main Content Area */}
      <main className={staff ? "admin-main" : "container page-main"}>
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="page-footer">
        © {new Date().getFullYear()} Wingroo · Learn. Build. Achieve.
      </footer>
    </div>
  );
}

