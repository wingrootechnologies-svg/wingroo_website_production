import { useEffect, useState } from "react";
import { api, errorText } from "../../services/api";
import { Confirm, Loading, Notice } from "../../components/Common";
import { BRANCH_OPTIONS } from "../../components/StudentFields";

export default function Counsellors() {
  const [list, setList] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    branch: "100ft",
    password: "",
  });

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
      setForm({ full_name: "", email: "", phone: "", branch: "100ft", password: "" });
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
      branch: c.branch || "100ft",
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
        <form className="row g-3" onSubmit={handleCreate}>
          <div className="col-md-4">
            <label className="form-label" htmlFor="cn-name">Full Name</label>
            <input
              id="cn-name"
              className="form-control"
              placeholder="e.g. Priya Sharma"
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
              placeholder="e.g. priya@wingrootech.com"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              required
            />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="cn-phone">Mobile Number</label>
            <input
              id="cn-phone"
              className="form-control"
              placeholder="e.g. 9876543210"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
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
              placeholder="Enter login password"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              required
            />
          </div>
          <div className="col-md-4 d-flex align-items-end">
            <button className="btn btn-primary w-100" disabled={busy}>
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
                  <th>Name</th>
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
                    <td><strong>{c.full_name}</strong></td>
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
          <section className="card dialog-card" role="dialog" aria-modal="true" aria-label="Edit Counseller Profile" style={{ maxWidth: "520px", width: "100%" }}>
            <h2 className="h5 mb-3">Edit Counseller Profile</h2>
            <form onSubmit={handleUpdate} className="row g-3">
              <div className="col-12">
                <label className="form-label">Full Name</label>
                <input
                  className="form-control"
                  value={editForm.full_name || ""}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  required
                />
              </div>
              <div className="col-12">
                <label className="form-label">Username / Email</label>
                <input
                  className="form-control"
                  value={editForm.email || ""}
                  onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                  required
                />
              </div>
              <div className="col-md-6">
                <label className="form-label">Mobile Number</label>
                <input
                  className="form-control"
                  value={editForm.phone || ""}
                  onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                />
              </div>
              <div className="col-md-6">
                <label className="form-label">Assigned Branch</label>
                <select
                  className="form-select"
                  value={editForm.branch || "100ft"}
                  onChange={(e) => setEditForm({ ...editForm, branch: e.target.value })}
                >
                  {BRANCH_OPTIONS.map(([val, label]) => (
                    <option key={val} value={val}>
                      {label}
                    </option>
                  ))}
                  <option value="ALL">All Branches</option>
                </select>
              </div>
              <div className="col-12">
                <label className="form-label">New Password (leave blank to keep current)</label>
                <input
                  type="password"
                  className="form-control"
                  placeholder="Optional new password"
                  value={editForm.password || ""}
                  onChange={(e) => setEditForm({ ...editForm, password: e.target.value })}
                />
              </div>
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
