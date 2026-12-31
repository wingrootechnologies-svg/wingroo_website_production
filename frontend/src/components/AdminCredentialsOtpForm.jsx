import { useState } from "react";
import { API_BASE_URL } from "../config/api";

const API_BASE = API_BASE_URL || "";

const styles = {
  container: {
    width: "100%",
    textAlign: "left",
    boxSizing: "border-box",
  },
  alertError: {
    width: "100%",
    boxSizing: "border-box",
    padding: "11px 14px",
    borderRadius: "10px",
    backgroundColor: "#fef2f2",
    border: "1px solid #fecaca",
    color: "#b91c1c",
    fontSize: "0.86rem",
    lineHeight: 1.45,
    marginBottom: "16px",
  },
  alertSuccess: {
    width: "100%",
    boxSizing: "border-box",
    padding: "11px 14px",
    borderRadius: "10px",
    backgroundColor: "#ecfdf5",
    border: "1px solid #a7f3d0",
    color: "#047857",
    fontSize: "0.86rem",
    lineHeight: 1.45,
    marginBottom: "16px",
  },
  fieldGroup: {
    width: "100%",
    marginBottom: "16px",
    boxSizing: "border-box",
  },
  labelRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: "6px",
    gap: "8px",
  },
  label: {
    display: "block",
    fontSize: "0.85rem",
    fontWeight: 600,
    color: "#1e293b",
    marginBottom: "6px",
  },
  labelInline: {
    fontSize: "0.85rem",
    fontWeight: 600,
    color: "#1e293b",
    margin: 0,
  },
  input: {
    display: "block",
    width: "100%",
    boxSizing: "border-box",
    padding: "11px 14px",
    fontSize: "0.92rem",
    lineHeight: 1.4,
    color: "#0f172a",
    backgroundColor: "#ffffff",
    border: "1.5px solid #cbd5e1",
    borderRadius: "10px",
    outline: "none",
    transition: "border-color 0.2s ease, box-shadow 0.2s ease",
  },
  otpInput: {
    display: "block",
    width: "100%",
    boxSizing: "border-box",
    padding: "12px 14px",
    fontSize: "1.1rem",
    fontWeight: 700,
    letterSpacing: "0.3em",
    textAlign: "center",
    color: "#0f172a",
    backgroundColor: "#f8fafc",
    border: "1.5px solid #cbd5e1",
    borderRadius: "10px",
    outline: "none",
  },
  helperText: {
    fontSize: "0.79rem",
    lineHeight: 1.45,
    color: "#64748b",
    marginTop: "6px",
  },
  primaryBtn: {
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    width: "100%",
    boxSizing: "border-box",
    padding: "12px 18px",
    marginTop: "6px",
    border: "none",
    borderRadius: "9999px",
    background: "linear-gradient(135deg, #0284c7, #2563eb)",
    color: "#ffffff",
    fontSize: "0.94rem",
    fontWeight: 600,
    cursor: "pointer",
    boxShadow: "0 6px 16px rgba(37, 99, 235, 0.24)",
    transition: "opacity 0.2s ease, transform 0.15s ease",
  },
  linkBtn: {
    background: "none",
    border: "none",
    padding: 0,
    color: "#2563eb",
    fontSize: "0.82rem",
    fontWeight: 600,
    cursor: "pointer",
    textDecoration: "none",
  },
  secondaryRow: {
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    marginTop: "14px",
    gap: "12px",
  },
  backBtn: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    width: "100%",
    boxSizing: "border-box",
    padding: "10px 16px",
    border: "1px solid #e2e8f0",
    borderRadius: "9999px",
    backgroundColor: "#f8fafc",
    color: "#334155",
    fontSize: "0.88rem",
    fontWeight: 600,
    cursor: "pointer",
  },
  stepBadge: {
    display: "inline-block",
    padding: "4px 10px",
    borderRadius: "9999px",
    backgroundColor: "#eff6ff",
    color: "#1d4ed8",
    fontSize: "0.75rem",
    fontWeight: 700,
    letterSpacing: "0.02em",
    marginBottom: "14px",
  },
};

/**
 * Reusable 2-step OTP flow for changing an authorized Admin's username/email and password.
 * Step 1: Verify authorized admin email -> send 6-digit OTP.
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
    <div style={styles.container}>
      <div style={styles.stepBadge}>
        {step === "email" ? "Step 1 of 2 · Email Verification" : "Step 2 of 2 · OTP & New Credentials"}
      </div>

      {error && (
        <div style={styles.alertError} role="alert">
          {error}
        </div>
      )}
      {message && (
        <div style={styles.alertSuccess} role="status">
          {message}
        </div>
      )}

      {step === "email" ? (
        <form onSubmit={handleRequestOtp}>
          <div style={styles.fieldGroup}>
            <label style={styles.label}>Authorized Verification Email ID</label>
            <input
              type="email"
              style={styles.input}
              placeholder="Enter authorized admin email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <div style={styles.helperText}>
              We will verify this email and send a 6-digit OTP before allowing username &amp; password changes.
            </div>
          </div>

          <button
            type="submit"
            style={{ ...styles.primaryBtn, opacity: busy ? 0.7 : 1 }}
            disabled={busy}
          >
            {busy ? "Sending OTP…" : "Next (Send OTP)"}
          </button>
        </form>
      ) : (
        <form onSubmit={handleConfirmChange}>
          <div style={styles.fieldGroup}>
            <div style={styles.labelRow}>
              <label style={styles.labelInline}>6-Digit Email OTP</label>
              <button
                type="button"
                style={styles.linkBtn}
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
              style={styles.otpInput}
              placeholder="••••••"
              value={otp}
              onChange={(e) => setOtp(e.target.value)}
              required
            />
            <div style={styles.helperText}>
              Sent to <strong>{email.trim()}</strong>
            </div>
          </div>

          <div style={styles.fieldGroup}>
            <label style={styles.label}>New Admin Username / Email</label>
            <input
              type="text"
              style={styles.input}
              placeholder="Enter new admin username or email"
              value={newUsername}
              onChange={(e) => setNewUsername(e.target.value)}
              required
            />
          </div>

          <div style={styles.fieldGroup}>
            <label style={styles.label}>New Password (min 6 characters)</label>
            <input
              type="password"
              style={styles.input}
              placeholder="Enter new password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>

          <div style={styles.fieldGroup}>
            <label style={styles.label}>Confirm New Password</label>
            <input
              type="password"
              style={styles.input}
              placeholder="Re-enter new password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </div>

          <button
            type="submit"
            style={{ ...styles.primaryBtn, opacity: busy ? 0.7 : 1 }}
            disabled={busy}
          >
            {busy ? "Verifying & Updating…" : "Verify OTP & Save Credentials"}
          </button>

          <div style={styles.secondaryRow}>
            <button
              type="button"
              style={styles.linkBtn}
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
        <div style={{ marginTop: "14px" }}>
          <button
            type="button"
            onClick={onCancel}
            style={styles.backBtn}
          >
            &larr; {cancelLabel}
          </button>
        </div>
      )}
    </div>
  );
}
