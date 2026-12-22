import "bootstrap-icons/font/bootstrap-icons.css";
import "./styles.css";
import { useEffect } from "react";
import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth, AuthProvider } from "./context/Auth";
import { Loading } from "./components/Common";
import Shell from "./layouts/Shell";
import Home from "./pages/public/Home";
import { Login, Register } from "./pages/public/AuthPages";
import Verify from "./pages/public/Verify";
import StudentDashboard from "./pages/student/Dashboard";
import AdminDashboard from "./pages/admin/Dashboard";
import Students from "./pages/admin/Students";
import StudentDetail from "./pages/admin/StudentDetail";
import Certificates from "./pages/admin/Certificates";
import Counsellors from "./pages/admin/Counsellors";
import Reports from "./pages/admin/Reports";
import AdminSettings from "./pages/admin/Settings";
import CounsellerDashboard from "./pages/counseller/Dashboard";
import CounsellerCandidates from "./pages/counseller/Candidates";
import CounsellerLeads from "./pages/counseller/Leads";

function getEffectiveUser(contextUser) {
  const candidate = contextUser || (() => {
    try {
      const raw =
        sessionStorage.getItem("wingroo_counseller_user") ||
        localStorage.getItem("wingroo_counseller_user") ||
        sessionStorage.getItem("wingroo_student_user") ||
        localStorage.getItem("wingroo_student_user") ||
        sessionStorage.getItem("wingroo_admin_user") ||
        localStorage.getItem("wingroo_admin_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  })();
  if (candidate && (candidate.role || "").toUpperCase() === "WEBSITE") {
    return null;
  }
  return candidate;
}

function Protected({ role }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";
  const effectiveUser = getEffectiveUser(user);

  if (loading && !effectiveUser) return <Loading />;
  if (!effectiveUser) return <Navigate to="/internship" replace />;

  const normUserRole = (effectiveUser.role || "").toUpperCase();
  const targetRole = (role || "").toUpperCase();
  const isStudent = normUserRole === "STUDENT" || normUserRole === "CANDIDATE";
  const isAdmin = normUserRole === "ADMIN";
  const isCounseller = normUserRole === "COUNSELLER";

  const homeByRole = isAdmin
    ? `${prefix}/admin/dashboard`
    : isCounseller
    ? `${prefix}/counseller/dashboard`
    : `${prefix}/student/dashboard`;

  if (targetRole === "STUDENT" && !isStudent) {
    return <Navigate to={homeByRole} replace />;
  }
  if (targetRole === "ADMIN" && !isAdmin) {
    return <Navigate to={homeByRole} replace />;
  }
  if (targetRole === "COUNSELLER" && !isCounseller && !isAdmin) {
    return <Navigate to={homeByRole} replace />;
  }

  return <Outlet />;
}

function PublicOnly() {
  const { user, loading } = useAuth();
  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";
  const effectiveUser = getEffectiveUser(user);

  if (loading && !effectiveUser) return <Loading />;
  if (effectiveUser) {
    const norm = (effectiveUser.role || "").toUpperCase();
    return (
      <Navigate
        to={
          norm === "ADMIN"
            ? `${prefix}/admin/dashboard`
            : norm === "COUNSELLER"
            ? `${prefix}/counseller/dashboard`
            : `${prefix}/student/dashboard`
        }
        replace
      />
    );
  }
  return <Outlet />;
}

export default function InternshipApp() {
  useEffect(() => {
    const linkId = 'wingroo-bootstrap-styles';
    let link = document.getElementById(linkId);
    if (!link) {
      link = document.createElement('link');
      link.id = linkId;
      link.rel = 'stylesheet';
      link.href = 'https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css';
      document.head.appendChild(link);
    }
    return () => {
      const el = document.getElementById(linkId);
      if (el) el.remove();
    };
  }, []);
  return (
    <AuthProvider>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Home />} />
          <Route element={<PublicOnly />}>
            <Route path="login" element={<Login />} />
            <Route path="admin-login" element={<Login initialRole="admin" />} />
            <Route path="counseller-login" element={<Login initialRole="counseller" />} />
          </Route>
          <Route path="register" element={<Register />} />
          <Route path="verify" element={<Verify />} />
          <Route path="verify/:token" element={<Verify />} />
          <Route element={<Protected role="STUDENT" />}>
            <Route path="student/dashboard" element={<StudentDashboard />} />
          </Route>
          <Route element={<Protected role="ADMIN" />}>
            <Route path="admin/dashboard" element={<AdminDashboard />} />
            <Route path="admin/students" element={<Students />} />
            <Route path="admin/internships" element={<Students />} />
            <Route path="admin/students/:id" element={<StudentDetail />} />
            <Route path="admin/leads" element={<CounsellerLeads />} />
            <Route path="admin/counsellors" element={<Counsellors />} />
            <Route path="admin/certificates" element={<Certificates />} />
            <Route path="admin/reports" element={<Reports />} />
            <Route path="admin/settings" element={<AdminSettings />} />
          </Route>
          <Route element={<Protected role="COUNSELLER" />}>
            <Route path="counseller/dashboard" element={<CounsellerDashboard />} />
            <Route path="counseller/candidates" element={<CounsellerCandidates />} />
            <Route path="counseller/leads" element={<CounsellerLeads />} />
          </Route>
          <Route
            path="*"
            element={
              <div className="text-center py-5">
                <h1>Page not found</h1>
                <a href="/internship">Return to Internship Home</a>
              </div>
            }
          />
        </Route>
      </Routes>
    </AuthProvider>
  );
}
