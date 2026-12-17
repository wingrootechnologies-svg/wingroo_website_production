import { useEffect, useState } from "react";
import { useAuth } from "../../context/Auth";
import { api, errorText } from "../../services/api";
import { Loading, Notice } from "../../components/Common";

const STATUS_BADGE = {
  NEW: { label: "New Lead", cls: "bg-secondary-subtle text-secondary-emphasis border" },
  FOLLOW_UP: { label: "Follow Up", cls: "bg-warning-subtle text-warning-emphasis border border-warning-subtle" },
  NOT_INTERESTED: { label: "Not Interested", cls: "bg-danger-subtle text-danger-emphasis border border-danger-subtle" },
  CONVERTED: { label: "Converted", cls: "bg-success-subtle text-success-emphasis border border-success-subtle" },
};

const SHARED_SEGMENTS = [
  { key: "INTERNSHIP", label: "Internship Leads", icon: "mortarboard-fill" },
  { key: "CONTACT", label: "Contact Enquiry", icon: "chat-dots-fill" },
  { key: "EVENT", label: "Event", icon: "calendar-event-fill" },
];

const ADMIN_SEGMENTS = [
  { key: "JOB", label: "Job Application", icon: "briefcase-fill" },
  ...SHARED_SEGMENTS,
  { key: "CLIENT_ENQUIRY", label: "Client Enquiry", icon: "building-fill" },
];

export default function CounsellerLeads() {
  const { user } = useAuth();
  const isAdmin = (user?.role || "").toUpperCase() === "ADMIN";
  const segments = isAdmin ? ADMIN_SEGMENTS : SHARED_SEGMENTS;

  const [activeTab, setActiveTab] = useState(() => (isAdmin ? "JOB" : "INTERNSHIP"));
  const [data, setData] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [busyRows, setBusyRows] = useState({});
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const apiBase = isAdmin ? "/admin/leads" : "/counseller/leads";

  async function loadLeads(params = {}) {
    const tabVal = params.tab ?? activeTab;
    const searchVal = params.search ?? search;
    const stVal = params.status ?? statusFilter;
    setError("");
    try {
      const res = await api.get(`${apiBase}/`, {
        params: {
          tab: tabVal,
          search: searchVal,
          status: stVal,
        },
      });
      setData(res.data);
      const init = {};
      for (const item of res.data.results || []) {
        init[item.key] = {
          status: item.status || "NEW",
          followup_date: item.followup_date || "",
          notes: item.notes || "",
        };
      }
      setDrafts(init);
    } catch (e) {
      setError(await errorText(e));
    }
  }

  useEffect(() => {
    const allowedKeys = segments.map((s) => s.key);
    const targetTab = allowedKeys.includes(activeTab) ? activeTab : allowedKeys[0];
    if (targetTab !== activeTab) {
      setActiveTab(targetTab);
      return;
    }
    loadLeads({ tab: targetTab });
  }, [activeTab, isAdmin]);

  function updateDraft(key, patch) {
    setDrafts((prev) => ({
      ...prev,
      [key]: { ...(prev[key] || {}), ...patch },
    }));
  }

  async function submitLeadUpdate(lead, overrideStatus = null) {
    const current = drafts[lead.key] || {
      status: lead.status || "NEW",
      followup_date: lead.followup_date || "",
      notes: lead.notes || "",
    };
    const nextStatus = overrideStatus || current.status;

    if (nextStatus === "FOLLOW_UP") {
      if (!current.followup_date) {
        setError(`Please choose a Follow-up Date for ${lead.name}.`);
        return;
      }
      if (!String(current.notes || "").trim()) {
        setError(`Please enter Suggestion Notes for ${lead.name} before saving Follow Up.`);
        return;
      }
    } else if (nextStatus === "NOT_INTERESTED") {
      if (!String(current.notes || "").trim()) {
        setError(`Please enter a Reason for ${lead.name} before saving Not Interested.`);
        return;
      }
    }

    setError("");
    setSuccessMsg("");
    setBusyRows((b) => ({ ...b, [lead.key]: true }));
    try {
      await api.put(`${apiBase}/${lead.source_type}/${lead.source_id}/`, {
        status: nextStatus,
        followup_date: nextStatus === "FOLLOW_UP" ? current.followup_date : "",
        notes: nextStatus === "CONVERTED" ? (current.notes || "Converted") : (current.notes || ""),
      });
      setSuccessMsg(`Lead "${lead.name}" updated to ${STATUS_BADGE[nextStatus]?.label || nextStatus}.`);
      await loadLeads({ tab: activeTab, search, status: statusFilter });
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusyRows((b) => ({ ...b, [lead.key]: false }));
    }
  }

  const tabCounts = data?.tab_counts || {};

  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3 mb-3">
        <div>
          <div className="eyebrow">{isAdmin ? "ADMIN LEADS OVERVIEW" : "MAIN WEBSITE LEADS"}</div>
          <h1 className="mt-2 mb-1">Website Leads</h1>
          <p className="text-secondary mb-0">
            {isAdmin
              ? "View Counseller lead follow-ups across Job Applications, Internship Leads, Contact Enquiries, Events & Client Enquiries."
              : "Manage main website leads by category. Updates sync automatically with Admin Panel."}
          </p>
        </div>
        {data?.counts && (
          <div className="d-flex flex-wrap gap-2">
            <span className="badge bg-primary-subtle text-primary border border-primary-subtle rounded-pill px-3 py-2">
              Tab Total: {data.counts.total}
            </span>
            <span className="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle rounded-pill px-3 py-2">
              Follow Up: {data.counts.follow_up}
            </span>
            <span className="badge bg-danger-subtle text-danger-emphasis border border-danger-subtle rounded-pill px-3 py-2">
              Not Interested: {data.counts.not_interested}
            </span>
            <span className="badge bg-success-subtle text-success-emphasis border border-success-subtle rounded-pill px-3 py-2">
              Converted: {data.counts.converted}
            </span>
          </div>
        )}
      </div>

      {/* Segmented Tabs Bar */}
      <div
        className="d-inline-flex flex-wrap gap-1 p-1 bg-light border rounded-3 mb-3 shadow-sm"
        role="tablist"
        aria-label="Website lead categories"
      >
        {segments.map((seg) => {
          const isActive = activeTab === seg.key;
          const cnt = tabCounts[seg.key] ?? 0;
          return (
            <button
              key={seg.key}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={`btn btn-sm d-inline-flex align-items-center gap-2 px-3 py-2 rounded-2 ${
                isActive ? "btn-primary fw-semibold shadow-sm" : "btn-light text-secondary border-0"
              }`}
              onClick={() => {
                setActiveTab(seg.key);
                setError("");
                setSuccessMsg("");
              }}
            >
              <i className={`bi bi-${seg.icon}`}></i>
              <span>{seg.label}</span>
              <span
                className={`badge rounded-pill ${
                  isActive ? "bg-white text-primary" : "bg-secondary-subtle text-dark"
                }`}
              >
                {cnt}
              </span>
            </button>
          );
        })}
      </div>

      <section className="card p-4">
        <form
          className="row g-3 mb-4"
          onSubmit={(e) => {
            e.preventDefault();
            loadLeads({ tab: activeTab, search, status: statusFilter });
          }}
        >
          <div className="col-md-6">
            <label className="form-label" htmlFor="lead-search">Search in {segments.find((s) => s.key === activeTab)?.label}</label>
            <input
              id="lead-search"
              className="form-control"
              placeholder="Name, email, phone, topic or reference"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-status">Lead Status</label>
            <select
              id="lead-status"
              className="form-select"
              value={statusFilter}
              onChange={(e) => {
                const v = e.target.value;
                setStatusFilter(v);
                loadLeads({ tab: activeTab, search, status: v });
              }}
            >
              <option value="">All Statuses</option>
              <option value="NEW">New</option>
              <option value="FOLLOW_UP">Follow Up</option>
              <option value="NOT_INTERESTED">Not Interested</option>
              <option value="CONVERTED">Converted</option>
            </select>
          </div>
          <div className="col-md-2 d-flex align-items-end">
            <button className="btn btn-primary w-100">Filter</button>
          </div>
        </form>

        <Notice message={error} />
        <Notice message={successMsg} type="success" />

        {!data && !error ? (
          <Loading />
        ) : (
          data && (
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Lead Details</th>
                    <th>Contact</th>
                    <th>Topic / Info</th>
                    <th>Follow Up / Reason / Status</th>
                    <th>Save / Mark</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((lead) => {
                    const draft = drafts[lead.key] || {
                      status: lead.status || "NEW",
                      followup_date: lead.followup_date || "",
                      notes: lead.notes || "",
                    };
                    const badge = STATUS_BADGE[lead.status] || STATUS_BADGE.NEW;
                    const busy = Boolean(busyRows[lead.key]);
                    return (
                      <tr key={lead.key}>
                        <td>
                          <strong>{lead.name || "—"}</strong>
                          <small className="d-block text-secondary">{lead.reference_no}</small>
                          {lead.created_at && (
                            <small className="d-block text-muted" style={{ fontSize: "0.72rem" }}>
                              {String(lead.created_at).slice(0, 10)}
                            </small>
                          )}
                        </td>
                        <td>
                          <div className="small">{lead.email || "—"}</div>
                          <small className="text-secondary d-block">{lead.phone || "—"}</small>
                        </td>
                        <td style={{ maxWidth: "240px" }}>
                          <span className="badge bg-info-subtle text-info-emphasis border border-info-subtle mb-1">
                            {lead.source_label}
                          </span>
                          <div className="small fw-semibold">{lead.topic || "—"}</div>
                          {lead.college && (
                            <small className="text-secondary d-block">{lead.college}</small>
                          )}
                          {lead.message && (
                            <small className="text-muted d-block text-truncate" title={lead.message}>
                              {lead.message}
                            </small>
                          )}
                        </td>
                        <td style={{ minWidth: "300px" }}>
                          <div className="d-flex align-items-center gap-2 mb-2 flex-wrap">
                            <span className={`badge ${badge.cls}`}>{badge.label}</span>
                            {lead.status === "FOLLOW_UP" && lead.followup_date && (
                              <small className="text-warning-emphasis fw-semibold">
                                <i className="bi bi-calendar-event me-1"></i>
                                {lead.followup_date}
                              </small>
                            )}
                            {lead.updated_by && (
                              <small className="text-muted" style={{ fontSize: "0.7rem" }}>
                                Updated by {lead.updated_by}
                              </small>
                            )}
                          </div>

                          {/* Status Selector Pills */}
                          <div className="btn-group btn-group-sm mb-2 w-100" role="group" aria-label={`Status options for ${lead.name}`}>
                            {[
                              ["FOLLOW_UP", "Follow Up", "outline-warning"],
                              ["NOT_INTERESTED", "Not Interested", "outline-danger"],
                              ["CONVERTED", "Converted", "outline-success"],
                            ].map(([stKey, stLbl, outlineCls]) => (
                              <button
                                key={stKey}
                                type="button"
                                disabled={busy}
                                className={`btn ${
                                  draft.status === stKey
                                    ? outlineCls.replace("outline-", "")
                                    : outlineCls
                                }`}
                                onClick={() =>
                                  updateDraft(lead.key, {
                                    status: stKey,
                                    followup_date: stKey === "FOLLOW_UP" ? draft.followup_date : "",
                                  })
                                }
                              >
                                {stLbl}
                              </button>
                            ))}
                          </div>

                          {draft.status === "FOLLOW_UP" && (
                            <div className="d-flex flex-column gap-2 p-2 rounded bg-warning-subtle border border-warning-subtle">
                              <div>
                                <label className="form-label mb-1 small fw-semibold">Follow-up Date</label>
                                <input
                                  type="date"
                                  className="form-control form-control-sm"
                                  aria-label={`Follow-up date for ${lead.name}`}
                                  value={draft.followup_date || ""}
                                  disabled={busy}
                                  onChange={(e) => updateDraft(lead.key, { followup_date: e.target.value })}
                                />
                              </div>
                              <div>
                                <label className="form-label mb-1 small fw-semibold">Suggestion Notes</label>
                                <textarea
                                  rows={2}
                                  className="form-control form-control-sm"
                                  placeholder="Enter follow-up suggestion / notes"
                                  aria-label={`Suggestion notes for ${lead.name}`}
                                  value={draft.notes || ""}
                                  disabled={busy}
                                  onChange={(e) => updateDraft(lead.key, { notes: e.target.value })}
                                />
                              </div>
                            </div>
                          )}

                          {draft.status === "NOT_INTERESTED" && (
                            <div className="p-2 rounded bg-danger-subtle border border-danger-subtle">
                              <label className="form-label mb-1 small fw-semibold">Reason (Not Interested)</label>
                              <textarea
                                rows={2}
                                className="form-control form-control-sm"
                                placeholder="Enter reason why lead is not interested"
                                aria-label={`Reason for ${lead.name}`}
                                value={draft.notes || ""}
                                disabled={busy}
                                onChange={(e) => updateDraft(lead.key, { notes: e.target.value })}
                              />
                            </div>
                          )}

                          {draft.status === "CONVERTED" && (
                            <div className="p-2 rounded bg-success-subtle border border-success-subtle small text-success-emphasis">
                              <i className="bi bi-check-circle-fill me-1"></i>
                              Marked as Converted. Click Converted / Save Changes to confirm.
                            </div>
                          )}
                        </td>
                        <td>
                          <div className="d-flex flex-column gap-2">
                            <button
                              type="button"
                              className="btn btn-sm btn-primary text-nowrap"
                              disabled={busy}
                              onClick={() => submitLeadUpdate(lead)}
                            >
                              {busy ? (
                                <span className="spinner-border spinner-border-sm" />
                              ) : (
                                <>
                                  <i className="bi bi-save me-1"></i> Save Changes
                                </>
                              )}
                            </button>
                            {lead.status !== "CONVERTED" && (
                              <button
                                type="button"
                                className="btn btn-sm btn-outline-success text-nowrap"
                                disabled={busy}
                                onClick={() => {
                                  updateDraft(lead.key, { status: "CONVERTED", followup_date: "" });
                                  submitLeadUpdate(lead, "CONVERTED");
                                }}
                              >
                                <i className="bi bi-check2-circle me-1"></i> Converted
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {!data.results.length && (
                <p className="text-center py-4 text-secondary">
                  No leads found in {segments.find((s) => s.key === activeTab)?.label || "this category"}.
                </p>
              )}
            </div>
          )
        )}
      </section>
    </>
  );
}
