import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api, errorText } from "../../services/api";
import { Loading, Notice } from "../../components/Common";

export default function CounsellerDashboard() {
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [editingProfile, setEditingProfile] = useState(false),
    [profileForm, setProfileForm] = useState({
      full_name: "",
      phone: "",
      dob: "",
      gender: "",
      designation: "",
      qualification: "",
      address: "",
      password: "",
    }),
    [savingProfile, setSavingProfile] = useState(false);

  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";

  useEffect(() => {
    api
      .get("/counseller/dashboard/")
      .then((r) => setData(r.data))
      .catch(async (e) => setError(await errorText(e)));
    api
      .get("/counseller/profile/")
      .then((r) =>
        setProfileForm({
          full_name: r.data.full_name || "",
          phone: r.data.phone || "",
          dob: r.data.dob || "",
          gender: r.data.gender || "",
          designation: r.data.designation || "",
          qualification: r.data.qualification || "",
          address: r.data.address || "",
          password: "",
        })
      )
      .catch(() => {});
  }, []);

  async function handleSaveProfile(e) {
    e.preventDefault();
    setSavingProfile(true);
    setError("");
    setMessage("");
    try {
      const payload = {
        full_name: profileForm.full_name,
        phone: profileForm.phone,
        dob: profileForm.dob,
        gender: profileForm.gender,
        designation: profileForm.designation,
        qualification: profileForm.qualification,
        address: profileForm.address,
      };
      if (profileForm.password.trim()) payload.password = profileForm.password.trim();
      const res = await api.put("/counseller/profile/", payload);
      setProfileForm({
        full_name: res.data.full_name || "",
        phone: res.data.phone || "",
        dob: res.data.dob || "",
        gender: res.data.gender || "",
        designation: res.data.designation || "",
        qualification: res.data.qualification || "",
        address: res.data.address || "",
        password: "",
      });
      try {
        const stored = sessionStorage.getItem("wingroo_counseller_user") || localStorage.getItem("wingroo_counseller_user");
        if (stored) {
          const updated = { ...JSON.parse(stored), ...res.data };
          sessionStorage.setItem("wingroo_counseller_user", JSON.stringify(updated));
          window.dispatchEvent(new Event("wingroo_auth_state_changed"));
        }
      } catch {}
      setEditingProfile(false);
      setMessage("Counseller profile updated successfully.");
    } catch (err) {
      setError(await errorText(err));
    } finally {
      setSavingProfile(false);
    }
  }

  if (error && !data) return <Notice message={error} />;
  if (!data) return <Loading />;

  const branchLabel =
    !data.assigned_branch || data.assigned_branch === "ALL"
      ? "All Branches"
      : `${data.assigned_branch} Branch`;

  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3">
        <div>
          <div className="eyebrow">OVERVIEW</div>
          <h1 className="mt-2 mb-1">Counseller dashboard</h1>
          <p className="text-secondary mb-0">
            Record candidate payment details and send candidates to Admin for approval.
          </p>
        </div>
        <div className="d-flex align-items-center gap-2 flex-wrap">
          <span className="badge bg-primary-subtle text-primary border border-primary-subtle rounded-pill px-3 py-2 fs-6">
            <i className="bi bi-geo-alt-fill me-1"></i>
            {branchLabel}
          </span>
          <button
            type="button"
            className="btn btn-outline-primary btn-sm rounded-pill px-3"
            onClick={() => setEditingProfile(!editingProfile)}
          >
            <i className="bi bi-person-gear me-1"></i>
            {editingProfile ? "Close Profile" : "Edit Profile"}
          </button>
        </div>
      </div>

      <Notice message={error} />
      <Notice message={message} type="success" />

      {editingProfile && (
        <section className="card p-4 my-3 border-primary">
          <h2 className="h5 mb-3">My Counseller Profile</h2>
          <form onSubmit={handleSaveProfile} className="row g-3" autoComplete="off">
            <div className="col-md-4">
              <label className="form-label">Full Name</label>
              <input
                className="form-control"
                placeholder="Enter full name"
                value={profileForm.full_name}
                onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
                required
              />
            </div>
            <div className="col-md-4">
              <label className="form-label">Phone <small className="text-secondary">(Optional)</small></label>
              <input
                className="form-control"
                placeholder="Enter mobile number"
                value={profileForm.phone}
                onChange={(e) => setProfileForm({ ...profileForm, phone: e.target.value })}
              />
            </div>
            <div className="col-md-4">
              <label className="form-label">Date of Birth <small className="text-secondary">(Optional)</small></label>
              <input
                type="date"
                className="form-control"
                value={profileForm.dob}
                onChange={(e) => setProfileForm({ ...profileForm, dob: e.target.value })}
              />
            </div>
            <div className="col-md-3">
              <label className="form-label">Gender <small className="text-secondary">(Optional)</small></label>
              <select
                className="form-select"
                value={profileForm.gender}
                onChange={(e) => setProfileForm({ ...profileForm, gender: e.target.value })}
              >
                <option value="">Select gender</option>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
                <option value="Other">Other</option>
              </select>
            </div>
            <div className="col-md-3">
              <label className="form-label">Designation <small className="text-secondary">(Optional)</small></label>
              <input
                className="form-control"
                placeholder="Enter designation"
                value={profileForm.designation}
                onChange={(e) => setProfileForm({ ...profileForm, designation: e.target.value })}
              />
            </div>
            <div className="col-md-3">
              <label className="form-label">Qualification <small className="text-secondary">(Optional)</small></label>
              <input
                className="form-control"
                placeholder="Enter qualification"
                value={profileForm.qualification}
                onChange={(e) => setProfileForm({ ...profileForm, qualification: e.target.value })}
              />
            </div>
            <div className="col-md-3">
              <label className="form-label">New Password <small className="text-secondary">(Optional)</small></label>
              <input
                type="password"
                className="form-control"
                placeholder="Enter new password"
                autoComplete="new-password"
                value={profileForm.password}
                onChange={(e) => setProfileForm({ ...profileForm, password: e.target.value })}
              />
            </div>
            <div className="col-md-10">
              <label className="form-label">Address <small className="text-secondary">(Optional)</small></label>
              <input
                className="form-control"
                placeholder="Enter address"
                value={profileForm.address}
                onChange={(e) => setProfileForm({ ...profileForm, address: e.target.value })}
              />
            </div>
            <div className="col-md-2 d-flex align-items-end">
              <button className="btn btn-primary w-100" disabled={savingProfile}>
                {savingProfile ? "Saving…" : "Save"}
              </button>
            </div>
          </form>
        </section>
      )}

      <div className="row g-3 my-4">
        {Object.entries(data.counts).map(([label, count], i) => (
          <div className="col-sm-6 col-xl-3" key={label}>
            <section className="card stat-card">
              <i
                className={`bi bi-${["people", "hourglass-split", "send-check", "check-circle"][i] || "people"}`}
              />
              <strong>{count}</strong>
              <span>{label}</span>
            </section>
          </div>
        ))}
      </div>
      <section className="card p-4">
        <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
          <div>
            <h2 className="h5 mb-0">Recent candidates &amp; Admin approval notifications</h2>
            <small className="text-secondary">
              Green = Approved by Admin · Red = Waiting for Admin Approval
            </small>
          </div>
          <div className="d-flex gap-3">
            <Link to={`${prefix}/counseller/leads`}>Website Leads</Link>
            <Link to={`${prefix}/counseller/candidates`}>View all</Link>
          </div>
        </div>
        {data.recent_students.length ? (
          data.recent_students.map((s) => {
            const approved = ["IN_PROGRESS", "APPROVED", "CERTIFICATE_ISSUED", "COMPLETED"].includes(s.status);
            return (
              <div className="activity-row" key={s.id}>
                <div>
                  <Link to={`${prefix}/counseller/candidates?search=${encodeURIComponent(s.email || s.full_name)}`}>
                    {s.full_name}
                  </Link>
                  <small>
                    {s.project_name} · {s.college_name}
                  </small>
                </div>
                <div className="d-flex align-items-center gap-2 flex-wrap">
                  {approved ? (
                    <span className="badge text-bg-success d-inline-flex align-items-center gap-1">
                      <i className="bi bi-bell-fill"></i> Admin Approved
                    </span>
                  ) : (
                    <span className="badge text-bg-danger d-inline-flex align-items-center gap-1">
                      <i className="bi bi-exclamation-circle-fill"></i> Not Approved
                    </span>
                  )}
                  {s.sent_to_admin ? (
                    <span className="badge bg-success-subtle text-success border border-success-subtle d-inline-flex align-items-center gap-1">
                      <i className="bi bi-check-circle-fill"></i> Sent to Admin
                    </span>
                  ) : (
                    <span className="badge text-bg-warning text-dark d-inline-flex align-items-center gap-1">
                      <i className="bi bi-clock-history"></i> Pending Send
                    </span>
                  )}
                </div>
              </div>
            );
          })
        ) : (
          <p className="text-secondary">New registrations will appear here.</p>
        )}
      </section>
    </>
  );
}
