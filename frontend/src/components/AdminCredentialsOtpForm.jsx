import { useState } from "react";
import { API_BASE_URL } from "../config/api";

const API_BASE = API_BASE_URL || "";

/**
 * Reusable 2-step OTP flow for changing the Admin username/email and password.
 * Step 1: Verify authorized admin email (sriyadhav08@gmail.com) -> send 6-digit OTP.
 * Step 2: Enter OTP + New Username/Email + New Password -> update DB credentials.
 */
export default function AdminCredentialsOtpForm({ onSuccess, onCancel, cancelLabel = "Back" }) {
  const [step, setStep] = useState("email"); // "email" | "otp"
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [newUsername, setNewUsername] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function handleRequestOtp(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    const trimmed = email.trim();
    if (!trimmed) {
      setError("Please enter the verification email address.");
      return;
    }
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/admin-change/request-otp/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: trimmed }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || data.message || "Email verification failed.");
      }
      setMessage(data.message || "OTP sent to your email. Please enter it below.");
      setStep("otp");
    } catch (err) {
      setError(err.message || "Unable to send OTP.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmChange(e) {
    e.preventDefault();
    setError("");
    setMessage("");

    if (!otp.trim()) {
      setError("Please enter the 6-digit OTP sent to your email.");
      return;
    }
    if (!newUsername.trim()) {
      setError("Please enter the new admin username / email.");
      return;
    }
    if (!newPassword || newPassword.length < 6) {
      setError("New password must be at least 6 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirm password do not match.");
      return;
    }

    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/admin-change/confirm/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim(),
          otp: otp.trim(),
          new_username: newUsername.trim(),
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || data.message || "Failed to update admin credentials.");
      }
      setMessage(data.message || "Admin username and password updated successfully!");
      if (onSuccess) {
        onSuccess({
          username: newUsername.trim(),
          password: newPassword,
          user: data.user,
          message: data.message,
        });
      }
    } catch (err) {
      setError(err.message || "Unable to update admin credentials.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      {error && (
        <div className="alert alert-danger py-2 px-3 small mb-3" role="alert">
          {error}
        </div>
      )}
      {message && (
        <div className="alert alert-success py-2 px-3 small mb-3" role="status">
          {message}
        </div>
      )}

      {step === "email" ? (
        <form onSubmit={handleRequestOtp}>
          <div className="mb-3">
            <label className="form-label fw-semibold small">
              Authorized Verification Email ID
            </label>
            <input
              type="email"
              className="form-control rounded-3"
              placeholder="Enter authorized admin email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <div className="form-text small">
              We will verify this email and send a 6-digit OTP before allowing username & password changes.
            </div>
          </div>
          <button
            type="submit"
            className="btn btn-primary w-100 rounded-pill py-2 fw-semibold"
            disabled={busy}
          >
            {busy ? "Sending OTP…" : "Next (Send OTP)"}
          </button>
        </form>
      ) : (
        <form onSubmit={handleConfirmChange}>
          <div className="mb-3">
            <div className="d-flex justify-content-between align-items-center mb-1">
              <label className="form-label fw-semibold small mb-0">6-Digit Email OTP</label>
              <button
                type="button"
                className="btn btn-link btn-sm p-0 text-decoration-none"
                disabled={busy}
                onClick={handleRequestOtp}
              >
                Resend OTP
              </button>
            </div>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              className="form-control rounded-3"
              placeholder="Enter 6-digit OTP"
              value={otp}
              onChange={(e) => setOtp(e.target.value)}
              required
            />
          </div>

          <div className="mb-3">
            <label className="form-label fw-semibold small">New Admin Username / Email</label>
            <input
              type="text"
              className="form-control rounded-3"
              placeholder="Enter new admin username or email"
              value={newUsername}
              onChange={(e) => setNewUsername(e.target.value)}
              required
            />
          </div>

          <div className="mb-3">
            <label className="form-label fw-semibold small">New Password (min 6 characters)</label>
            <input
              type="password"
              className="form-control rounded-3"
              placeholder="Enter new password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>

          <div className="mb-3">
            <label className="form-label fw-semibold small">Confirm New Password</label>
            <input
              type="password"
              className="form-control rounded-3"
              placeholder="Re-enter new password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary w-100 rounded-pill py-2 fw-semibold"
            disabled={busy}
          >
            {busy ? "Verifying & Updating…" : "Verify OTP & Save New Credentials"}
          </button>

          <div className="text-center mt-2">
            <button
              type="button"
              className="btn btn-link btn-sm text-muted text-decoration-none"
              onClick={() => {
                setStep("email");
                setOtp("");
                setError("");
                setMessage("");
              }}
            >
              Change verification email
            </button>
          </div>
        </form>
      )}

      {onCancel && (
        <div className="text-center mt-3">
          <button
            type="button"
            onClick={onCancel}
            className="btn btn-link text-decoration-none small text-muted p-0"
          >
            &larr; {cancelLabel}
          </button>
        </div>
      )}
    </div>
  );
}
