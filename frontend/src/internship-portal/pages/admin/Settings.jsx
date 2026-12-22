import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/Auth";
import AdminCredentialsOtpForm from "../../../components/AdminCredentialsOtpForm";

export default function AdminSettings() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleUpdated() {
    setTimeout(async () => {
      try {
        await logout();
      } finally {
        navigate("/internship/admin-login");
      }
    }, 1500);
  }

  return (
    <div className="container-fluid py-3" style={{ maxWidth: 680 }}>
      <div className="mb-3">
        <div className="text-uppercase small fw-semibold text-primary">Security & Access</div>
        <h1 className="h3 fw-bold mb-1">Admin Settings</h1>
        <p className="text-secondary small mb-0">
          Update the shared Administrator username and password used across both the Certificate Portal and Main Website Admin Center.
        </p>
      </div>

      <div className="card border-0 shadow-sm rounded-4 p-4">
        <div className="d-flex align-items-center justify-content-between p-3 mb-4 rounded-3 bg-light border">
          <div>
            <div className="small text-secondary">Current Admin Username / Email</div>
            <div className="fw-bold text-dark">{user?.email || "admin@wingroo.com"}</div>
          </div>
          <span className="badge bg-primary-subtle text-primary border border-primary-subtle">
            OTP Protected
          </span>
        </div>

        <h2 className="h5 fw-bold mb-1">Change Username & Password</h2>
        <p className="text-secondary small mb-3">
          Verify your identity with an OTP sent to the authorized admin recovery email before setting new credentials.
        </p>

        <AdminCredentialsOtpForm onSuccess={handleUpdated} />
      </div>
    </div>
  );
}
