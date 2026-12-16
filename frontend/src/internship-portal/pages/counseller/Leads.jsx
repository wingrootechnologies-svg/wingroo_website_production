import { useEffect, useState } from "react";
import { api, errorText } from "../../services/api";
import { Loading, Notice } from "../../components/Common";

const STATUS_BADGE = {
  NEW: { label: "New Lead", cls: "bg-secondary-subtle text-secondary-emphasis border" },
  FOLLOW_UP: { label: "Follow Up", cls: "bg-warning-subtle text-warning-emphasis border border-warning-subtle" },
  NOT_INTERESTED: { label: "Not Interested", cls: "bg-danger-subtle text-danger-emphasis border border-danger-subtle" },
  CONVERTED: { label: "Converted", cls: "bg-success-subtle text-success-emphasis border border-success-subtle" },
};

export default function CounsellerLeads() {
  const [data, setData] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [busyRows, setBusyRows] = useState({});
  const [search, setSearch] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  async function loadLeads(params = {}) {
    setError("");
    try {
      const res = await api.get("/counseller/leads/", {
        params: {
          search: params.search ?? search,
          source_type: params.source_type ?? sourceType,
          status: params.status ?? statusFilter,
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
    loadLeads({});
  }, []);

  function updateDraft(key, patch) {
    setDrafts((prev) => ({
      ...prev,
      [key]: { ...(prev[key] || {}), ...patch },
    }));
  }

  async function handleSaveLead(lead) {
    const draft = drafts[lead.key] || {
      status: lead.status || "NEW",
      followup_date: lead.followup_date || "",
      notes: lead.notes || "",
    };

    if (draft.status === "FOLLOW_UP") {
      if (!draft.followup_date) {
        setError(`Please choose a Follow-up Date for ${lead.name}.`);
        return;
      }
      if (!String(draft.notes || "").trim()) {
        setError(`Please enter Suggestion Notes for ${lead.name} before saving Follow Up.`);
        return;
      }
    } else if (draft.status === "NOT_INTERESTED") {
      if (!String(draft.notes || "").trim()) {
        setError(`Please enter a Reason for ${lead.name} before saving Not Interested.`);
        return;
      }
    }

    setError("");
    setSuccessMsg("");
    setBusyRows((b) => ({ ...b, [lead.key]: true }));
    try {
      await api.put(`/counseller/leads/${lead.source_type}/${lead.source_id}/`, {
        status: draft.status,
        followup_date: draft.status === "FOLLOW_UP" ? draft.followup_date : "",
        notes: draft.notes || "",
      });
      setSuccessMsg(`Lead "${lead.name}" updated to ${STATUS_BADGE[draft.status]?.label || draft.status}.`);
      await loadLeads({ search, source_type: sourceType, status: statusFilter });
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusyRows((b) => ({ ...b, [lead.key]: false }));
    }
  }

  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3 mb-3">
        <div>
          <div className="eyebrow">MAIN WEBSITE LEADS</div>
          <h1 className="mt-2 mb-1">Website Leads</h1>
          <p className="text-secondary mb-0">
            Track main website inquiries, internship applications, event registrations &amp; signups. Set Follow Up, Not Interested, or Converted.
          </p>
        </div>
        {data?.counts && (
          <div className="d-flex flex-wrap gap-2">
            <span className="badge bg-primary-subtle text-primary border border-primary-subtle rounded-pill px-3 py-2">
              Total: {data.counts.total}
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

      <section className="card p-4">
        <form
          className="row g-3 mb-4"
          onSubmit={(e) => {
            e.preventDefault();
            loadLeads({ search, source_type: sourceType, status: statusFilter });
          }}
        >
          <div className="col-md-4">
            <label className="form-label" htmlFor="lead-search">Search Leads</label>
            <input
              id="lead-search"
              className="form-control"
              placeholder="Name, email, phone or reference"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="col-md-3">
            <label className="form-label" htmlFor="lead-source">Website Form Source</label>
            <select
              id="lead-source"
              className="form-select"
              value={sourceType}
              onChange={(e) => {
                const v = e.target.value;
                setSourceType(v);
                loadLeads({ search, source_type: v, status: statusFilter });
              }}
            >
              <option value="">All Website Forms</option>
              <option value="INTERNSHIP">Internship Application</option>
              <option value="CONTACT">Contact / Project Enquiry</option>
              <option value="EVENT">Event Registration</option>
              <option value="WEBSITE_SIGNUP">Website Portal Signup</option>
            </select>
          </div>
          <div className="col-md-3">
            <label className="form-label" htmlFor="lead-status">Lead Status</label>
            <select
              id="lead-status"
              className="form-select"
              value={statusFilter}
              onChange={(e) => {
                const v = e.target.value;
                setStatusFilter(v);
                loadLeads({ search, source_type: sourceType, status: v });
              }}
            >
              <option value="">All Statuses</option>
              <option value="NEW">New</option>
              <option value="FOLLOW_UP">Follow Up</option>
              <option value="NOT_INTERESTED">Not Interested</option>
              <option value="CONVERTED">Converted</option>
            </select>
          </div>
          <div className="col-md-2 d-flex align-items-end gap-2">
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
                    <th>Form Source &amp; Topic</th>
                    <th>Lead Status &amp; Follow-up / Reason</th>
                    <th>Action</th>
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
                        <td>
                          <span className="badge bg-info-subtle text-info-emphasis border border-info-subtle mb-1">
                            {lead.source_label}
                          </span>
                          <div className="small fw-semibold">{lead.topic || "—"}</div>
                          {lead.college && (
                            <small className="text-secondary d-block">{lead.college}</small>
                          )}
                        </td>
                        <td style={{ minWidth: "280px" }}>
                          <div className="d-flex align-items-center gap-2 mb-2">
                            <span className={`badge ${badge.cls}`}>{badge.label}</span>
                            {lead.updated_by && (
                              <small className="text-muted" style={{ fontSize: "0.7rem" }}>
                                by {lead.updated_by}
                              </small>
                            )}
                          </div>
                          <select
                            className="form-select form-select-sm mb-2"
                            aria-label={`Status for ${lead.name}`}
                            value={draft.status}
                            disabled={busy}
                            onChange={(e) =>
                              updateDraft(lead.key, {
                                status: e.target.value,
                                followup_date: e.target.value === "FOLLOW_UP" ? draft.followup_date : "",
                              })
                            }
                          >
                            <option value="NEW">New</option>
                            <option value="FOLLOW_UP">Follow Up</option>
                            <option value="NOT_INTERESTED">Not Interested</option>
                            <option value="CONVERTED">Converted</option>
                          </select>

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
                              Marked as Converted. Click Save Changes to store.
                            </div>
                          )}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="btn btn-sm btn-primary text-nowrap"
                            disabled={busy}
                            onClick={() => handleSaveLead(lead)}
                          >
                            {busy ? (
                              <span className="spinner-border spinner-border-sm" />
                            ) : (
                              <>
                                <i className="bi bi-save me-1"></i> Save Changes
                              </>
                            )}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {!data.results.length && (
                <p className="text-center py-4 text-secondary">
                  No main website leads found matching these filters.
                </p>
              )}
            </div>
          )
        )}
      </section>
    </>
  );
}
