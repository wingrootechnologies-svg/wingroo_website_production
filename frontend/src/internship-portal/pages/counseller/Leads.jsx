import { useEffect, useState } from "react";
import { useAuth } from "../../context/Auth";
import { api, errorText } from "../../services/api";
import { Loading, Notice } from "../../components/Common";
import { BRANCH_OPTIONS } from "../../components/StudentFields";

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

const EMPTY_FILTERS = {
  search: "",
  branch: "",
  status: "",
  start_date: "",
  end_date: "",
};

export default function CounsellerLeads() {
  const { user } = useAuth();
  const isAdmin = (user?.role || "").toUpperCase() === "ADMIN";
  const segments = isAdmin ? ADMIN_SEGMENTS : SHARED_SEGMENTS;

  const [activeTab, setActiveTab] = useState(() => (isAdmin ? "JOB" : "INTERNSHIP"));
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [analyticsScope, setAnalyticsScope] = useState("overall");
  const [data, setData] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [busyRows, setBusyRows] = useState({});
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const apiBase = isAdmin ? "/admin/leads" : "/counseller/leads";

  async function loadLeads(params = {}) {
    const tabVal = params.tab ?? activeTab;
    const f = params.filters ?? filters;
    setError("");
    try {
      const res = await api.get(`${apiBase}/`, {
        params: {
          tab: tabVal,
          search: f.search || "",
          branch: f.branch || "",
          status: f.status || "",
          start_date: f.start_date || "",
          end_date: f.end_date || "",
        },
      });
      setData(res.data);
      const init = {};
      for (const item of res.data.results || []) {
        init[item.key] = {
          status: item.status || "NEW",
          branch: item.branch || "100ft",
          email: item.email || "",
          phone: item.phone || "",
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
    loadLeads({ tab: targetTab, filters });
  }, [activeTab, isAdmin]);

  function updateFilterAndLoad(key, val) {
    const next = { ...filters, [key]: val };
    setFilters(next);
    loadLeads({ tab: activeTab, filters: next });
  }

  function updateDraft(key, patch) {
    setDrafts((prev) => ({
      ...prev,
      [key]: { ...(prev[key] || {}), ...patch },
    }));
  }

  const assignedBranch = data?.assigned_branch || user?.branch || "ALL";
  const isBranchLocked = !isAdmin && Boolean(assignedBranch && assignedBranch !== "ALL");
  const canEditContactBranch = Boolean(
    isAdmin ||
      data?.can_edit_contact_branch ||
      assignedBranch.trim().toLowerCase() === "100ft" ||
      assignedBranch.trim().toUpperCase() === "ALL"
  );

  async function submitLeadUpdate(lead, overrideStatus = null) {
    const current = drafts[lead.key] || {
      status: lead.status || "NEW",
      branch: lead.branch || "100ft",
      email: lead.email || "",
      phone: lead.phone || "",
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
      const payload = {
        status: nextStatus,
        followup_date: nextStatus === "FOLLOW_UP" ? current.followup_date : "",
        notes: nextStatus === "CONVERTED" ? (current.notes || "Converted") : (current.notes || ""),
      };
      if (canEditContactBranch) {
        payload.branch = current.branch || lead.branch || "100ft";
        payload.email = current.email ?? lead.email ?? "";
        payload.phone = current.phone ?? lead.phone ?? "";
      }
      const res = await api.put(`${apiBase}/${lead.source_type}/${lead.source_id}/`, payload);
      setSuccessMsg(
        res.data?.message ||
          `Lead "${lead.name}" updated to ${STATUS_BADGE[nextStatus]?.label || nextStatus}.`
      );
      await loadLeads({ tab: activeTab, filters });
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusyRows((b) => ({ ...b, [lead.key]: false }));
    }
  }

  const tabCounts = data?.tab_counts || {};
  const analyticsRows =
    analyticsScope === "tab"
      ? (data?.branch_analytics || [])
      : (data?.overall_branch_analytics || data?.branch_analytics || []);

  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3 mb-3">
        <div>
          <div className="eyebrow">{isAdmin ? "ADMIN LEADS OVERVIEW" : "MAIN WEBSITE LEADS"}</div>
          <h1 className="mt-2 mb-1">Website Leads</h1>
          <p className="text-secondary mb-0">
            {isAdmin
              ? "View branch-wise lead conversion analytics and manage Counseller-synced leads across all categories."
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

      {/* Admin-Only Branch-Wise Leads Percentage Analytics */}
      {isAdmin && analyticsRows.length > 0 && (
        <section className="card p-4 mb-4 border-primary-subtle shadow-sm">
          <div className="d-flex justify-content-between align-items-center flex-wrap gap-2 mb-3">
            <div>
              <h2 className="h5 mb-0">
                <i className="bi bi-pie-chart-fill me-2 text-primary"></i>
                Branch-Wise Leads &amp; Percentage Summary
              </h2>
              <small className="text-secondary">
                Total leads, Converted %, Not Interested %, and Follow Up % calculated per branch
              </small>
            </div>
            <div className="btn-group btn-group-sm" role="group" aria-label="Branch analytics scope">
              <button
                type="button"
                className={`btn ${analyticsScope === "overall" ? "btn-primary" : "btn-outline-primary"}`}
                onClick={() => setAnalyticsScope("overall")}
              >
                All Leads Overall
              </button>
              <button
                type="button"
                className={`btn ${analyticsScope === "tab" ? "btn-primary" : "btn-outline-primary"}`}
                onClick={() => setAnalyticsScope("tab")}
              >
                Current Tab Filtered
              </button>
            </div>
          </div>

          <div className="row g-3">
            {analyticsRows.map((b) => (
              <div className="col-md-4" key={b.branch}>
                <div className="p-3 rounded-3 border bg-light h-100">
                  <div className="d-flex justify-content-between align-items-center mb-2">
                    <span className="fw-bold text-dark fs-6">
                      <i className="bi bi-geo-alt-fill me-1 text-primary"></i>
                      {b.branch}
                    </span>
                    <span className="badge bg-primary rounded-pill px-3 py-1">
                      Total Leads: {b.total}
                    </span>
                  </div>
                  <div className="d-flex flex-column gap-2 small">
                    <div className="d-flex justify-content-between align-items-center">
                      <span className="text-success fw-semibold">Converted</span>
                      <span className="fw-bold text-success">
                        {b.converted_count} ({b.converted_pct}%)
                      </span>
                    </div>
                    <div className="d-flex justify-content-between align-items-center">
                      <span className="text-warning-emphasis fw-semibold">Follow Up</span>
                      <span className="fw-bold text-warning-emphasis">
                        {b.follow_up_count} ({b.follow_up_pct}%)
                      </span>
                    </div>
                    <div className="d-flex justify-content-between align-items-center">
                      <span className="text-danger fw-semibold">Not Interested</span>
                      <span className="fw-bold text-danger">
                        {b.not_interested_count} ({b.not_interested_pct}%)
                      </span>
                    </div>
                    <div className="d-flex justify-content-between align-items-center">
                      <span className="text-secondary fw-semibold">New / Pending</span>
                      <span className="fw-semibold text-secondary">
                        {b.new_count} ({b.new_pct}%)
                      </span>
                    </div>
                  </div>
                  {b.total > 0 && (
                    <div className="progress mt-2" style={{ height: "8px" }}>
                      <div
                        className="progress-bar bg-success"
                        style={{ width: `${b.converted_pct}%` }}
                        title={`Converted: ${b.converted_pct}%`}
                      />
                      <div
                        className="progress-bar bg-warning"
                        style={{ width: `${b.follow_up_pct}%` }}
                        title={`Follow Up: ${b.follow_up_pct}%`}
                      />
                      <div
                        className="progress-bar bg-danger"
                        style={{ width: `${b.not_interested_pct}%` }}
                        title={`Not Interested: ${b.not_interested_pct}%`}
                      />
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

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
        {/* Candidates-style Filters */}
        <form
          className="row g-3 mb-4"
          onSubmit={(e) => {
            e.preventDefault();
            loadLeads({ tab: activeTab, filters });
          }}
        >
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-search">
              Search leads
            </label>
            <input
              id="lead-search"
              className="form-control"
              placeholder="Name, email, phone or topic"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-branch">
              Branch / Location
            </label>
            <select
              id="lead-branch"
              className="form-select pe-4"
              value={isBranchLocked ? assignedBranch : filters.branch}
              disabled={isBranchLocked}
              onChange={(e) => updateFilterAndLoad("branch", e.target.value)}
            >
              <option value="">All branches</option>
              {BRANCH_OPTIONS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-status">
              Lead Status
            </label>
            <select
              id="lead-status"
              className="form-select pe-4"
              value={filters.status}
              onChange={(e) => updateFilterAndLoad("status", e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="NEW">New</option>
              <option value="FOLLOW_UP">Follow Up</option>
              <option value="NOT_INTERESTED">Not Interested</option>
              <option value="CONVERTED">Converted</option>
            </select>
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-start-date">
              Start / From Date
            </label>
            <input
              id="lead-start-date"
              type="date"
              className="form-control"
              value={filters.start_date}
              onChange={(e) => updateFilterAndLoad("start_date", e.target.value)}
            />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-end-date">
              End / To Date
            </label>
            <input
              id="lead-end-date"
              type="date"
              className="form-control"
              value={filters.end_date}
              onChange={(e) => updateFilterAndLoad("end_date", e.target.value)}
            />
          </div>
          <div className="col-md-4 d-flex align-items-end gap-2">
            <button className="btn btn-primary text-nowrap">Apply filters</button>
            <button
              type="button"
              className="btn btn-light border text-nowrap"
              onClick={() => {
                setFilters(EMPTY_FILTERS);
                loadLeads({ tab: activeTab, filters: EMPTY_FILTERS });
              }}
            >
              Clear
            </button>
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
                    <th>Contact &amp; Branch</th>
                    <th>Topic / Info</th>
                    <th>Follow Up / Reason / Status</th>
                    <th>Save / Action</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((lead) => {
                    const draft = drafts[lead.key] || {
                      status: lead.status || "NEW",
                      branch: lead.branch || "100ft",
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
                        <td style={{ minWidth: "180px" }}>
                          {canEditContactBranch ? (
                            <div className="d-flex flex-column gap-1">
                              <input
                                type="email"
                                className="form-control form-control-sm"
                                aria-label={`Email for ${lead.name}`}
                                placeholder="Email address"
                                value={draft.email ?? ""}
                                disabled={busy}
                                onChange={(e) => updateDraft(lead.key, { email: e.target.value })}
                              />
                              <input
                                type="text"
                                className="form-control form-control-sm"
                                aria-label={`Phone for ${lead.name}`}
                                placeholder="Phone number"
                                value={draft.phone ?? ""}
                                disabled={busy}
                                onChange={(e) => updateDraft(lead.key, { phone: e.target.value })}
                              />
                              <select
                                className="form-select form-select-sm pe-4"
                                aria-label={`Branch for ${lead.name}`}
                                value={draft.branch || "100ft"}
                                disabled={busy}
                                onChange={(e) => updateDraft(lead.key, { branch: e.target.value })}
                              >
                                {BRANCH_OPTIONS.map(([v, l]) => (
                                  <option key={v} value={v}>
                                    {l}
                                  </option>
                                ))}
                              </select>
                            </div>
                          ) : (
                            <div className="d-flex flex-column gap-1">
                              <div className="small">{lead.email || "—"}</div>
                              <small className="text-secondary d-block">{lead.phone || "—"}</small>
                              <span
                                className="badge bg-secondary-subtle text-dark border px-2 py-1"
                                style={{ width: "fit-content" }}
                                title="Contact & Branch editing is restricted to 100ft branch"
                              >
                                <i className="bi bi-geo-alt me-1 text-primary"></i>
                                {lead.branch || "100ft"}
                              </span>
                            </div>
                          )}
                        </td>
                        <td style={{ maxWidth: "185px" }}>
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
                        <td style={{ minWidth: "265px" }}>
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

                          <div className="small text-secondary fw-semibold mb-1" style={{ fontSize: "0.72rem" }}>
                            Click an action button below:
                          </div>
                          <div className="d-flex flex-wrap gap-2 mb-2" role="group" aria-label={`Status buttons for ${lead.name}`}>
                            <button
                              type="button"
                              disabled={busy}
                              className={`btn btn-sm rounded-pill px-3 fw-semibold shadow-sm d-inline-flex align-items-center gap-1 ${
                                draft.status === "FOLLOW_UP"
                                  ? "btn-warning text-dark border border-warning"
                                  : "btn-outline-warning text-dark bg-white"
                              }`}
                              onClick={() => updateDraft(lead.key, { status: "FOLLOW_UP" })}
                            >
                              <i className="bi bi-calendar-plus"></i>
                              <span>Follow Up</span>
                            </button>

                            <button
                              type="button"
                              disabled={busy}
                              className={`btn btn-sm rounded-pill px-3 fw-semibold shadow-sm d-inline-flex align-items-center gap-1 ${
                                draft.status === "NOT_INTERESTED"
                                  ? "btn-danger text-white"
                                  : "btn-outline-danger bg-white"
                              }`}
                              onClick={() => updateDraft(lead.key, { status: "NOT_INTERESTED", followup_date: "" })}
                            >
                              <i className="bi bi-x-circle"></i>
                              <span>Not Interested</span>
                            </button>

                            <button
                              type="button"
                              disabled={busy}
                              className={`btn btn-sm rounded-pill px-3 fw-semibold shadow-sm d-inline-flex align-items-center gap-1 ${
                                draft.status === "CONVERTED"
                                  ? "btn-success text-white"
                                  : "btn-outline-success bg-white"
                              }`}
                              onClick={() => updateDraft(lead.key, { status: "CONVERTED", followup_date: "" })}
                            >
                              <i className="bi bi-check-circle"></i>
                              <span>Converted</span>
                            </button>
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
                              Selected <strong>Converted</strong>. Click <strong>Save Changes</strong> or <strong>Mark Converted</strong> to save.
                            </div>
                          )}
                        </td>
                        <td>
                          <div className="d-flex flex-column gap-2">
                            <button
                              type="button"
                              className="btn btn-sm btn-primary text-nowrap shadow-sm"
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
                                className="btn btn-sm btn-success text-nowrap shadow-sm"
                                disabled={busy}
                                onClick={() => {
                                  updateDraft(lead.key, { status: "CONVERTED", followup_date: "" });
                                  submitLeadUpdate(lead, "CONVERTED");
                                }}
                              >
                                <i className="bi bi-check2-circle me-1"></i> Mark Converted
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
                  {filters.start_date || filters.end_date
                    ? "No data matches this date."
                    : `No leads found in ${segments.find((s) => s.key === activeTab)?.label || "this category"}.`}
                </p>
              )}
            </div>
          )
        )}
      </section>
    </>
  );
}
