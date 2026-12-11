import { useEffect, useState } from "react";
import { api, errorText } from "../../services/api";
import { Confirm, Loading, Notice } from "../../components/Common";
import { BRANCH_OPTIONS } from "../../components/StudentFields";

const EMPTY_FORM = {
  full_name: "",
  email: "",
  phone: "",
  branch: "",
  password: "",
  dob: "",
  gender: "",
  designation: "",
  qualification: "",
  joining_date: "",
  address: "",
};

function OptionalProfileFields({ values, onChange, idPrefix, colClass = "col-md-4" }) {
  return (
    <>
      <div className={colClass}>
        <label className="form-label" htmlFor={`${idPrefix}-phone`}>
          Mobile Number <small className="text-secondary">(Optional)</small>
        </label>
        <input
          id={`${idPrefix}-phone`}
          className="form-control"
          placeholder="Enter mobile number"
          value={values.phone || ""}
          onChange={(e) => onChange({ ...values, phone: e.target.value })}
        />
      </div>
      <div className={colClass}>
        <label className="form-label" htmlFor={`${idPrefix}-dob`}>
          Date of Birth <small className="text-secondary">(Optional)</small>
        </label>
        <input
          id={`${idPrefix}-dob`}
          type="date"
          className="form-control"
          value={values.dob || ""}
          onChange={(e) => onChange({ ...values, dob: e.target.value })}
        />
      </div>
      <div className={colClass}>
        <label className="form-label" htmlFor={`${idPrefix}-gender`}>
          Gender <small className="text-secondary">(Optional)</small>
        </label>
        <select
          id={`${idPrefix}-gender`}
          className="form-select"
          value={values.gender || ""}
          onChange={(e) => onChange({ ...values, gender: e.target.value })}
        >
          <option value="">Select gender</option>
          <option value="Male">Male</option>
          <option value="Female">Female</option>
          <option value="Other">Other</option>
        </select>
      </div>
      <div className={colClass}>
        <label className="form-label" htmlFor={`${idPrefix}-designation`}>
          Designation <small className="text-secondary">(Optional)</small>
        </label>
        <input
          id={`${idPrefix}-designation`}
          className="form-control"
          placeholder="Enter designation"
          value={values.designation || ""}
          onChange={(e) => onChange({ ...values, designation: e.target.value })}
        />
      </div>
      <div className={colClass}>
        <label className="form-label" htmlFor={`${idPrefix}-qualification`}>
          Qualification <small className="text-secondary">(Optional)</small>
        </label>
        <input
          id={`${idPrefix}-qualification`}
          className="form-control"
          placeholder="Enter qualification"
          value={values.qualification || ""}
          onChange={(e) => onChange({ ...values, qualification: e.target.value })}
        />
      </div>
      <div className={colClass}>
        <label className="form-label" htmlFor={`${idPrefix}-joining`}>
          Joining Date <small className="text-secondary">(Optional)</small>
        </label>
        <input
          id={`${idPrefix}-joining`}
          type="date"
          className="form-control"
          value={values.joining_date || ""}
          onChange={(e) => onChange({ ...values, joining_date: e.target.value })}
        />
      </div>
      <div className="col-12">
        <label className="form-label" htmlFor={`${idPrefix}-address`}>
          Address <small className="text-secondary">(Optional)</small>
        </label>
        <input
          id={`${idPrefix}-address`}
          className="form-control"
          placeholder="Enter address"
          value={values.address || ""}
          onChange={(e) => onChange({ ...values, address: e.target.value })}
        />
      </div>
    </>
  );
}

export default function Counsellors() {
  const [list, setList] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const [form, setForm] = useState(EMPTY_FORM);
  const [editTarget, setEditTarget] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [deleteTarget, setDeleteTarget] = useState(null);

  async function loadCounsellors() {
    try {
      const res = await api.get("/admin/counsellors/");
      setList(res.data.results || []);
    } catch (e) {
      setError(await errorText(e));
    }
  }

  useEffect(() => {
    loadCounsellors();
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await api.post("/admin/counsellors/", form);
      setMessage(res.data?.message || "Counseller created & credentials email sent.");
      setForm(EMPTY_FORM);
      await loadCounsellors();
    } catch (e2) {
      setError(await errorText(e2));
    } finally {
      setBusy(false);
    }
  }

  function openEdit(c) {
    setEditTarget(c);
    setEditForm({
      full_name: c.full_name || "",
      email: c.email || "",
      phone: c.phone || "",
      branch: c.branch || "",
      dob: c.dob || "",
      gender: c.gender || "",
      designation: c.designation || "",
      qualification: c.qualification || "",
      joining_date: c.joining_date || "",
      address: c.address || "",
      password: "",
      is_active: c.is_active !== false,
      resend_email: false,
    });
  }

  async function handleUpdate(e) {
    e.preventDefault();
    if (!editTarget) return;
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await api.put(`/admin/counsellors/${editTarget.id}/`, editForm);
      setMessage(res.data?.message || "Counseller profile updated.");
      setEditTarget(null);
      await loadCounsellors();
    } catch (e2) {
      setError(await errorText(e2));
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await api.delete(`/admin/counsellors/${deleteTarget.id}/`);
      setMessage(res.data?.message || "Counseller removed.");
      setDeleteTarget(null);
      await loadCounsellors();
    } catch (e2) {
      setError(await errorText(e2));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="eyebrow">TEAM ACCESS</div>
      <h1 className="mt-2 mb-1">Counsellors</h1>
      <p className="text-secondary">
        Create branch-specific counsellor accounts, send login credentials by email, and edit counsellor profiles.
      </p>

      <Notice message={error} />
      <Notice message={message} type="success" />

      <section className="card p-4 mb-4">
        <h2 className="h5 mb-3">
          <i className="bi bi-person-plus-fill me-2 text-primary"></i>Add New Counseller
        </h2>
        <form className="row g-3" onSubmit={handleCreate} autoComplete="off">
          <div className="col-md-4">
            <label className="form-label" htmlFor="cn-name">Full Name</label>
            <input
              id="cn-name"
              className="form-control"
              placeholder="Enter full name"
              autoComplete="off"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              required
            />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="cn-email">Username / Email (Login &amp; Mail)</label>
            <input
              id="cn-email"
              type="text"
              className="form-control"
              placeholder="Enter username or email"
              autoComplete="off"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              required
            />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="cn-branch">Assigned Branch</label>
            <select
              id="cn-branch"
              className="form-select"
              value={form.branch}
              onChange={(e) => setForm({ ...form, branch: e.target.value })}
              required
            >
              <option value="">Select branch</option>
              {BRANCH_OPTIONS.map(([val, label]) => (
                <option key={val} value={val}>
                  {label}
                </option>
              ))}
              <option value="ALL">All Branches</option>
            </select>
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="cn-pass">Password</label>
            <input
              id="cn-pass"
              type="password"
              className="form-control"
              placeholder="Enter password"
              autoComplete="new-password"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              required
            />
          </div>
          <OptionalProfileFields values={form} onChange={setForm} idPrefix="cn" colClass="col-md-4" />
          <div className="col-12 d-flex justify-content-end">
            <button className="btn btn-primary px-4" disabled={busy}>
              <i className="bi bi-envelope-paper me-2"></i>
              {busy ? "Creating…" : "Create & Send Email"}
            </button>
          </div>
        </form>
      </section>

      <section className="card p-4">
        <div className="d-flex justify-content-between align-items-center mb-3">
          <h2 className="h5 mb-0">Registered Counsellors</h2>
          {list && <span className="badge bg-primary-subtle text-primary px-3 py-2">{list.length} Counsellors</span>}
        </div>
        {!list ? (
          <Loading />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Name &amp; Details</th>
                  <th>Username / Email</th>
                  <th>Phone</th>
                  <th>Assigned Branch</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {list.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <strong>{c.full_name}</strong>
                      {(c.designation || c.dob || c.gender || c.qualification) && (
                        <small className="d-block text-secondary">
                          {[
                            c.designation,
                            c.qualification,
                            c.gender,
                            c.dob ? `DOB: ${c.dob}` : "",
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </small>
                      )}
                    </td>
                    <td>{c.email}</td>
                    <td>{c.phone || "—"}</td>
                    <td>
                      <span className="badge bg-secondary-subtle text-dark border px-2 py-1">
                        <i className="bi bi-geo-alt me-1 text-primary"></i>
                        {c.branch === "ALL" ? "All Branches" : c.branch}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${c.is_active ? "text-bg-success" : "text-bg-secondary"}`}>
                        {c.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>
                      <div className="d-flex gap-2">
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-primary text-nowrap"
                          onClick={() => openEdit(c)}
                        >
                          <i className="bi bi-pencil me-1"></i>Edit Profile
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-danger text-nowrap"
                          onClick={() => setDeleteTarget(c)}
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!list.length && (
              <p className="text-center py-4 text-secondary">No counsellors created yet.</p>
            )}
          </div>
        )}
      </section>

      {editTarget && (
        <div className="dialog-backdrop">
          <section
            className="card dialog-card"
            role="dialog"
            aria-modal="true"
            aria-label="Edit Counseller Profile"
            style={{ maxWidth: "680px", width: "100%", maxHeight: "90vh", overflowY: "auto" }}
          >
            <h2 className="h5 mb-3">Edit Counseller Profile</h2>
            <form onSubmit={handleUpdate} className="row g-3" autoComplete="off">
              <div className="col-md-6">
                <label className="form-label">Full Name</label>
                <input
                  className="form-control"
                  placeholder="Enter full name"
                  value={editForm.full_name || ""}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  required
                />
              </div>
              <div className="col-md-6">
                <label className="form-label">Username / Email</label>
                <input
                  className="form-control"
                  placeholder="Enter username or email"
                  value={editForm.email || ""}
                  onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                  required
                />
              </div>
              <div className="col-md-6">
                <label className="form-label">Assigned Branch</label>
                <select
                  className="form-select"
                  value={editForm.branch || ""}
                  onChange={(e) => setEditForm({ ...editForm, branch: e.target.value })}
                  required
                >
                  <option value="">Select branch</option>
                  {BRANCH_OPTIONS.map(([val, label]) => (
                    <option key={val} value={val}>
                      {label}
                    </option>
                  ))}
                  <option value="ALL">All Branches</option>
                </select>
              </div>
              <div className="col-md-6">
                <label className="form-label">New Password <small className="text-secondary">(Optional)</small></label>
                <input
                  type="password"
                  className="form-control"
                  placeholder="Enter new password"
                  autoComplete="new-password"
                  value={editForm.password || ""}
                  onChange={(e) => setEditForm({ ...editForm, password: e.target.value })}
                />
              </div>
              <OptionalProfileFields values={editForm} onChange={setEditForm} idPrefix="ed" colClass="col-md-6" />
              <div className="col-12 d-flex gap-4">
                <label className="form-check">
                  <input
                    type="checkbox"
                    className="form-check-input"
                    checked={Boolean(editForm.is_active)}
                    onChange={(e) => setEditForm({ ...editForm, is_active: e.target.checked })}
                  />
                  <span className="form-check-label">Account Active</span>
                </label>
                <label className="form-check">
                  <input
                    type="checkbox"
                    className="form-check-input"
                    checked={Boolean(editForm.resend_email)}
                    onChange={(e) => setEditForm({ ...editForm, resend_email: e.target.checked })}
                  />
                  <span className="form-check-label">Send credentials email</span>
                </label>
              </div>
              <div className="col-12 d-flex gap-2 justify-content-end mt-2">
                <button type="button" className="btn btn-light" disabled={busy} onClick={() => setEditTarget(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={busy}>
                  {busy ? "Saving…" : "Save Changes"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {deleteTarget && (
        <Confirm
          danger
          title="Delete Counseller"
          label="Delete"
          busy={busy}
          onCancel={() => setDeleteTarget(null)}
          onConfirm={handleDelete}
        >
          Are you sure you want to remove counsellor <strong>{deleteTarget.full_name}</strong> ({deleteTarget.email})?
        </Confirm>
      )}
    </>
  );
}
