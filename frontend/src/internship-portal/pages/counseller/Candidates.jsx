import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, errorText } from "../../services/api";
import { Loading, Notice, Pagination, dateLabel } from "../../components/Common";
import { PROJECT_OPTIONS, BRANCH_OPTIONS, DURATION_OPTIONS, sortCandidatesByStatus } from "../../components/StudentFields";

const FILTER_KEYS = [
  "search",
  "project_name",
  "branch",
  "status",
  "duration",
  "candidate_type",
  "start_date",
  "end_date",
];

function readFiltersFromParams(searchParams) {
  const next = {};
  for (const key of FILTER_KEYS) {
    const val = searchParams.get(key);
    if (val) next[key] = val;
  }
  return next;
}

export default function CounsellerCandidates() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filters, setFilters] = useState(() => readFiltersFromParams(searchParams)),
    [data, setData] = useState(null),
    [error, setError] = useState(""),
    [successMsg, setSuccessMsg] = useState(""),
    [drafts, setDrafts] = useState({}),
    [busyRows, setBusyRows] = useState({}),
    [savedRows, setSavedRows] = useState({});

  const page = Math.max(1, parseInt(searchParams.get("page") || "1", 10) || 1);
  const paramsKey = searchParams.toString();

  function applyQuery(nextFilters, nextPage = 1) {
    const params = new URLSearchParams();
    for (const key of FILTER_KEYS) {
      const val = (nextFilters[key] || "").trim();
      if (val) params.set(key, val);
    }
    if (nextPage > 1) params.set("page", String(nextPage));
    setSearchParams(params);
  }

  function updateImmediateFilter(key, value) {
    const next = { ...filters, [key]: value };
    setFilters(next);
    applyQuery(next, 1);
  }

  useEffect(() => {
    let live = true;
    const currentFilters = readFiltersFromParams(searchParams);
    setFilters(currentFilters);
    setData(null);
    setError("");
    api
      .get("/counseller/students/", { params: { ...currentFilters, page } })
      .then((r) => {
        if (!live) return;
        setData(r.data);
        const initDrafts = {};
        for (const s of r.data.results || []) {
          initDrafts[s.id] = {
            payment_method: s.payment_method || "",
            payment_amount: s.payment_amount || "",
            end_date: s.end_date || "",
          };
        }
        setDrafts(initDrafts);
      })
      .catch(async (e) => {
        const message = await errorText(e);
        if (live) setError(message);
      });
    return () => {
      live = false;
    };
  }, [paramsKey, page]);

  useEffect(() => {
    const syncLatest = () => {
      if (document.visibilityState && document.visibilityState === "hidden") return;
      const currentFilters = readFiltersFromParams(searchParams);
      api
        .get("/counseller/students/", { params: { ...currentFilters, page } })
        .then((r) => setData(r.data))
        .catch(() => {});
    };
    window.addEventListener("focus", syncLatest);
    document.addEventListener("visibilitychange", syncLatest);
    return () => {
      window.removeEventListener("focus", syncLatest);
      document.removeEventListener("visibilitychange", syncLatest);
    };
  }, [paramsKey, page]);

  function updateStudentRow(updatedStudent) {
    setData((prev) =>
      prev
        ? {
            ...prev,
            results: sortCandidatesByStatus(
              prev.results.map((item) =>
                item.id === updatedStudent.id ? updatedStudent : item
              )
            ),
          }
        : prev
    );
    setDrafts((prev) => ({
      ...prev,
      [updatedStudent.id]: {
        payment_method: updatedStudent.payment_method || "",
        payment_amount: updatedStudent.payment_amount || "",
        end_date: updatedStudent.end_date || "",
      },
    }));
  }

  async function handleRadioChange(student, method) {
    const isIIE = method === "IIE Candidate Intern";
    const prevAmount = (drafts[student.id]?.payment_amount ?? student.payment_amount ?? "").toString().trim();
    const nextAmount = isIIE ? "Not needed" : (prevAmount.toLowerCase() === "not needed" ? "" : prevAmount);

    setDrafts((prev) => ({
      ...prev,
      [student.id]: { ...(prev[student.id] || {}), payment_method: method, payment_amount: nextAmount },
    }));
    setError("");
    setSuccessMsg("");
    setBusyRows((b) => ({ ...b, [student.id]: true }));
    try {
      const payload = { payment_method: method, payment_amount: nextAmount };
      const res = await api.patch(`/counseller/students/${student.id}/payment/`, payload);
      if (res.data?.student) updateStudentRow(res.data.student);
      setSavedRows((s) => ({ ...s, [student.id]: true }));
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusyRows((b) => ({ ...b, [student.id]: false }));
    }
  }

  function handleAmountChange(studentId, value) {
    setSavedRows((s) => ({ ...s, [studentId]: false }));
    setDrafts((prev) => ({
      ...prev,
      [studentId]: { ...(prev[studentId] || {}), payment_amount: value },
    }));
  }

  function handleEndDateChange(studentId, value) {
    setSavedRows((s) => ({ ...s, [studentId]: false }));
    setDrafts((prev) => ({
      ...prev,
      [studentId]: { ...(prev[studentId] || {}), end_date: value },
    }));
  }

  async function handleSavePayment(student) {
    const draft = drafts[student.id] || {};
    if (draft.payment_method === "IIE Candidate Intern") return;
    const amountStr = (draft.payment_amount ?? "").toString().trim();
    const num = Number(amountStr);
    if (!amountStr || Number.isNaN(num) || num <= 0) {
      setError(`Please enter a valid positive amount for ${student.full_name} before pressing Enter.`);
      return;
    }

    setError("");
    setSuccessMsg("");
    setBusyRows((b) => ({ ...b, [student.id]: true }));
    try {
      const payload = { payment_amount: amountStr };
      if (draft.payment_method) payload.payment_method = draft.payment_method;
      const res = await api.patch(`/counseller/students/${student.id}/payment/`, payload);
      if (res.data?.student) updateStudentRow(res.data.student);
      setSavedRows((s) => ({ ...s, [student.id]: true }));
      setSuccessMsg(res.data?.message || `Payment details saved for ${student.full_name}.`);
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusyRows((b) => ({ ...b, [student.id]: false }));
    }
  }

  async function handleSendToAdmin(student) {
    const draft = drafts[student.id] || {};
    const method = (draft.payment_method || student.payment_method || "").trim();
    const isIIE = method === "IIE Candidate Intern";
    const amountStr = isIIE
      ? "Not needed"
      : (draft.payment_amount ?? student.payment_amount ?? "").toString().trim();
    const num = Number(amountStr);

    if (!method) {
      setError(`Please select Payment Method (Cash, UPI, or IIE Candidate Intern) for ${student.full_name}.`);
      return;
    }
    if (!isIIE && (!amountStr || Number.isNaN(num) || num <= 0)) {
      setError(`Please enter a valid positive Amount for ${student.full_name}.`);
      return;
    }

    setError("");
    setSuccessMsg("");
    setBusyRows((b) => ({ ...b, [student.id]: true }));
    try {
      const payload = {
        payment_method: method,
        payment_amount: amountStr,
      };
      if (draft.end_date !== undefined) {
        payload.end_date = draft.end_date || "";
      }
      const res = await api.post(`/counseller/students/${student.id}/send-to-admin/`, payload);
      if (res.data?.student) updateStudentRow(res.data.student);
      setSavedRows((s) => ({ ...s, [student.id]: true }));
      setSuccessMsg(res.data?.message || `${student.full_name} sent to Admin!`);
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusyRows((b) => ({ ...b, [student.id]: false }));
    }
  }

  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3 mb-3">
        <div>
          <div className="eyebrow">COUNSELLER WORKSPACE</div>
          <h1 className="mt-2 mb-1">Candidates</h1>
          <p className="text-secondary mb-0">
            Select payment method, enter amount (press Enter to save), and send candidates to Admin for approval.
          </p>
        </div>
        {data && (
          <div className="d-flex align-items-center gap-2 flex-wrap">
            {data.assigned_branch && data.assigned_branch !== "ALL" && (
              <div className="bg-info-subtle text-info-emphasis border border-info-subtle rounded-pill px-3 py-2 fw-semibold">
                <i className="bi bi-geo-alt-fill me-1" aria-hidden="true"></i>
                Branch: {data.assigned_branch}
              </div>
            )}
            <div className="bg-primary-subtle text-primary border border-primary-subtle rounded-pill px-3 py-2 fw-semibold">
              <i className="bi bi-people-fill me-2" aria-hidden="true"></i>
              Total Candidates: {data.total_candidates ?? data.count}
            </div>
            {data.total_candidates != null && data.count !== data.total_candidates && (
              <div className="bg-light text-dark border rounded-pill px-3 py-2 fw-semibold">
                Filtered: {data.count}
              </div>
            )}
          </div>
        )}
      </div>

      <section className="card p-4">
        <form
          className="row g-3 mb-4"
          onSubmit={(e) => {
            e.preventDefault();
            applyQuery(filters, 1);
          }}
        >
          <div className="col-lg-3">
            <label className="form-label" htmlFor="c-search">
              Search candidates
            </label>
            <input
              id="c-search"
              className="form-control"
              placeholder="Name, register number or email"
              value={filters.search || ""}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            />
          </div>
          <div className="col-lg-3">
            <label className="form-label" htmlFor="c-project">
              Project
            </label>
            <select
              id="c-project"
              className="form-select"
              value={filters.project_name || ""}
              onChange={(e) => updateImmediateFilter("project_name", e.target.value)}
            >
              <option value="">All projects</option>
              {PROJECT_OPTIONS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </div>
          <div className="col-lg-3">
            <label className="form-label" htmlFor="c-branch">
              Branch / Location
            </label>
            <select
              id="c-branch"
              className="form-select"
              value={
                data?.assigned_branch && data.assigned_branch !== "ALL"
                  ? data.assigned_branch
                  : filters.branch || ""
              }
              disabled={Boolean(data?.assigned_branch && data.assigned_branch !== "ALL")}
              onChange={(e) => updateImmediateFilter("branch", e.target.value)}
            >
              <option value="">All branches</option>
              {BRANCH_OPTIONS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </div>
          <div className="col-lg-3">
            <label className="form-label" htmlFor="c-status">
              Status
            </label>
            <select
              id="c-status"
              className="form-select"
              value={filters.status || ""}
              onChange={(e) => updateImmediateFilter("status", e.target.value)}
            >
              <option value="">All statuses</option>
              {[
                ["REGISTERED", "REGISTERED"],
                ["APPOINTMENT_ISSUED", "Appointment Issued"],
                ["IN_PROGRESS", "IN_PROGRESS"],
                ["CERTIFICATE_ISSUED", "CERTIFICATE_ISSUED"],
              ].map(([val, lbl]) => (
                <option key={val} value={val}>
                  {lbl}
                </option>
              ))}
            </select>
          </div>
          <div className="col-lg-4">
            <label className="form-label" htmlFor="c-duration">
              Program Duration
            </label>
            <select
              id="c-duration"
              className="form-select"
              value={filters.duration || ""}
              onChange={(e) => updateImmediateFilter("duration", e.target.value)}
            >
              <option value="">All Durations</option>
              {DURATION_OPTIONS.map(([val, label]) => (
                <option key={val} value={val}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div className="col-lg-4">
            <label className="form-label" htmlFor="c-candidate-type">
              Candidate Type
            </label>
            <select
              id="c-candidate-type"
              className="form-select"
              value={filters.candidate_type || ""}
              onChange={(e) => updateImmediateFilter("candidate_type", e.target.value)}
            >
              <option value="">All Candidate Types</option>
              <option value="COLLEGE_INTERN">College Intern</option>
              <option value="SCHOOL_STUDENT">School Candidate Intern</option>
              <option value="COLLEGE_COMPLETED">College Completed Candidate Intern</option>
            </select>
          </div>
          {[
            ["start_date", "Start / From Date"],
            ["end_date", "End / To Date"],
          ].map(([key, label]) => (
            <div className="col-md-4" key={key}>
              <label className="form-label" htmlFor={`c-${key}`}>
                {label}
              </label>
              <input
                id={`c-${key}`}
                type="date"
                className="form-control"
                value={filters[key] || ""}
                onChange={(e) => updateImmediateFilter(key, e.target.value)}
              />
            </div>
          ))}
          <div className="col-md-4 d-flex align-items-end gap-2">
            <button className="btn btn-primary">Apply filters</button>
            <button
              type="button"
              className="btn btn-light"
              onClick={() => {
                setFilters({});
                setSearchParams({});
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
            <>
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      {[
                        "Candidate / Category",
                        "Mobile No",
                        "Branch",
                        "Institution / College",
                        "Project",
                        "Dates & End Date",
                        "Payment Method",
                        "Amount",
                        "Admin Approval",
                        "Status",
                      ].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.results.map((s) => {
                      const draft = drafts[s.id] || {
                        payment_method: s.payment_method || "",
                        payment_amount: s.payment_amount || "",
                        end_date: s.end_date || "",
                      };
                      const rowBusy = Boolean(busyRows[s.id]);
                      const isAdminApproved = ["IN_PROGRESS", "APPROVED", "CERTIFICATE_ISSUED", "COMPLETED"].includes(s.status);
                      const isRejected = s.status === "REJECTED";
                      const endDateChanged = Boolean((draft.end_date || "") && (draft.end_date || "") !== (s.end_date || ""));
                      return (
                        <tr key={s.id}>
                          <td>
                            <div className="d-flex align-items-center gap-2 mb-1 flex-wrap">
                              <strong>{s.full_name}</strong>
                              {s.candidate_type === "SCHOOL_STUDENT" && (
                                <span className="badge bg-warning-subtle text-warning-emphasis border border-warning-subtle py-1 px-2" style={{ fontSize: "0.72rem" }}>
                                  <i className="bi bi-backpack2 me-1"></i> School Intern
                                </span>
                              )}
                              {s.candidate_type === "COLLEGE_COMPLETED" && (
                                <span className="badge bg-info-subtle text-info-emphasis border border-info-subtle py-1 px-2" style={{ fontSize: "0.72rem" }}>
                                  <i className="bi bi-briefcase me-1"></i> Completed Intern
                                </span>
                              )}
                              {(!s.candidate_type || s.candidate_type === "COLLEGE_INTERN") && (
                                <span className="badge bg-primary-subtle text-primary border border-primary-subtle py-1 px-2" style={{ fontSize: "0.72rem" }}>
                                  <i className="bi bi-mortarboard me-1"></i> College Intern
                                </span>
                              )}
                            </div>
                            <small className="d-block text-secondary">
                              {s.register_number}
                            </small>
                          </td>
                          <td className="text-nowrap">
                            {s.mobile_number ? (
                              <span className="small fw-semibold text-dark">
                                <i className="bi bi-telephone me-1 text-secondary"></i>
                                {s.mobile_number}
                              </span>
                            ) : (
                              <span className="text-secondary small">—</span>
                            )}
                          </td>
                          <td>
                            <span className="badge bg-secondary-subtle text-dark border px-2 py-1">
                              <i className="bi bi-geo-alt me-1 text-primary"></i>
                              {s.branch || "100ft"}
                            </span>
                          </td>
                          <td>{s.college_name}</td>
                          <td>{s.project_name}</td>
                          <td>
                            <div className="text-nowrap small mb-1">
                              <strong>Start:</strong> {dateLabel(s.start_date)}
                            </div>
                            <div style={{ minWidth: "145px" }}>
                              <label className="form-label mb-0 text-secondary" style={{ fontSize: "0.7rem" }}>
                                End Date (for Certificate)
                              </label>
                              <input
                                type="date"
                                className="form-control form-control-sm"
                                min={s.start_date || undefined}
                                aria-label={`End date for ${s.full_name}`}
                                value={draft.end_date || ""}
                                disabled={rowBusy || Boolean(s.certificate)}
                                onChange={(e) => handleEndDateChange(s.id, e.target.value)}
                              />
                              {s.end_date && (
                                <small className="text-success d-block mt-1" style={{ fontSize: "0.68rem" }}>
                                  <i className="bi bi-calendar-check me-1"></i>Sent: {dateLabel(s.end_date)}
                                </small>
                              )}
                            </div>
                          </td>
                          <td>
                            <div className="d-flex flex-column gap-1 text-nowrap">
                              <div className="d-flex gap-3 align-items-center">
                                {["Cash", "UPI", "IIE Candidate Intern"].map((opt) => (
                                  <label
                                    key={opt}
                                    className="form-check form-check-inline mb-0 d-inline-flex align-items-center gap-1"
                                    style={{ cursor: rowBusy ? "wait" : "pointer" }}
                                  >
                                    <input
                                      type="radio"
                                      className="form-check-input mt-0"
                                      name={`payment-method-${s.id}`}
                                      value={opt}
                                      checked={draft.payment_method === opt}
                                      disabled={rowBusy}
                                      onChange={() => handleRadioChange(s, opt)}
                                    />
                                    <span className="small fw-semibold">{opt}</span>
                                  </label>
                                ))}
                              </div>
                            </div>
                          </td>
                          <td>
                            {(() => {
                              const isIIE = draft.payment_method === "IIE Candidate Intern";
                              return (
                                <div style={{ minWidth: "130px" }}>
                                  <input
                                    type={isIIE ? "text" : "number"}
                                    min={isIIE ? undefined : "1"}
                                    step={isIIE ? undefined : "any"}
                                    className={`form-control form-control-sm ${isIIE ? "bg-light text-secondary fw-semibold" : ""}`}
                                    placeholder={isIIE ? "Not needed" : "Enter amount"}
                                    aria-label={`Amount for ${s.full_name}`}
                                    value={isIIE ? "Not needed" : (draft.payment_amount ?? "")}
                                    disabled={rowBusy || isIIE}
                                    readOnly={isIIE}
                                    onChange={(e) => handleAmountChange(s.id, e.target.value)}
                                    onKeyDown={(e) => {
                                      if (!isIIE && e.key === "Enter") {
                                        e.preventDefault();
                                        handleSavePayment(s);
                                      }
                                    }}
                                  />
                                  <small className="text-secondary d-block mt-1" style={{ fontSize: "0.7rem" }}>
                                    {isIIE ? (
                                      <span className="text-secondary">
                                        <i className="bi bi-slash-circle me-1"></i>Not needed
                                      </span>
                                    ) : savedRows[s.id] ? (
                                      <span className="text-success fw-semibold">
                                        <i className="bi bi-check2-circle me-1"></i>Saved
                                      </span>
                                    ) : (
                                      "Press Enter to save"
                                    )}
                                  </small>
                                </div>
                              );
                            })()}
                          </td>
                          <td>
                            {isAdminApproved ? (
                              <div className="d-flex flex-column gap-1">
                                <span
                                  className="badge text-bg-success d-inline-flex align-items-center gap-1"
                                  style={{ width: "fit-content", fontSize: "0.75rem" }}
                                  title="Admin has approved this candidate"
                                >
                                  <i className="bi bi-bell-fill"></i> Admin Approved
                                </span>
                                <small className="text-success fw-semibold" style={{ fontSize: "0.7rem" }}>
                                  {s.status === "CERTIFICATE_ISSUED" ? "Certificate Issued" : "Appointment Issued"}
                                </small>
                                {s.certificate?.certificate_id && (
                                  <small className="text-primary fw-semibold d-block" style={{ fontSize: "0.68rem" }}>
                                    {s.certificate.certificate_id}
                                    {s.certificate.generated_at ? ` · Updated ${dateLabel(s.certificate.generated_at)}` : ""}
                                  </small>
                                )}
                              </div>
                            ) : isRejected ? (
                              <span
                                className="badge text-bg-danger d-inline-flex align-items-center gap-1"
                                style={{ width: "fit-content", fontSize: "0.75rem" }}
                              >
                                <i className="bi bi-x-circle-fill"></i> Rejected
                              </span>
                            ) : (
                              <span
                                className="badge text-bg-danger d-inline-flex align-items-center gap-1"
                                style={{ width: "fit-content", fontSize: "0.75rem" }}
                                title="Waiting for Admin approval"
                              >
                                <i className="bi bi-exclamation-circle-fill"></i> Not Approved
                              </span>
                            )}
                          </td>
                          <td>
                            {s.sent_to_admin ? (
                              <div className="d-flex flex-column gap-1">
                                <span className="badge text-bg-success d-inline-flex align-items-center gap-1" style={{ width: "fit-content", fontSize: "0.75rem" }}>
                                  <i className="bi bi-check-circle-fill"></i> Sent to Admin
                                </span>
                                {s.receipt_number && (
                                  <small className="text-dark fw-semibold" style={{ fontSize: "0.72rem" }}>
                                    Receipt: {s.receipt_number}
                                  </small>
                                )}
                                {endDateChanged && !s.certificate && (
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-primary text-nowrap d-inline-flex align-items-center gap-1 shadow-sm mt-1"
                                    style={{ width: "fit-content", fontSize: "0.75rem" }}
                                    disabled={rowBusy}
                                    onClick={() => handleSendToAdmin(s)}
                                  >
                                    <i className="bi bi-send-check"></i> Send End Date to Admin
                                  </button>
                                )}
                                {!endDateChanged && (
                                  <small className="text-success fw-semibold" style={{ fontSize: "0.72rem" }}>
                                    <i className="bi bi-unlock-fill me-1"></i>Unlocked for Admin
                                  </small>
                                )}
                              </div>
                            ) : (
                              <div className="d-flex flex-column gap-1">
                                <span className="badge text-bg-warning text-dark d-inline-flex align-items-center gap-1" style={{ width: "fit-content", fontSize: "0.75rem" }}>
                                  <i className="bi bi-clock-history"></i> Pending Send
                                </span>
                                <button
                                  type="button"
                                  className="btn btn-sm btn-primary text-nowrap d-inline-flex align-items-center gap-1 shadow-sm"
                                  style={{ width: "fit-content", fontSize: "0.78rem" }}
                                  disabled={rowBusy}
                                  onClick={() => handleSendToAdmin(s)}
                                >
                                  {rowBusy ? (
                                    <span className="spinner-border spinner-border-sm" />
                                  ) : (
                                    <>
                                      <i className="bi bi-send-check"></i> Send to Admin
                                    </>
                                  )}
                                </button>
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                {!data.results.length && (
                  <p className="text-center py-4 text-secondary">
                    {searchParams.get("start_date") || searchParams.get("end_date")
                      ? "No data matches this date."
                      : "No candidates match these filters."}
                  </p>
                )}
              </div>
              <Pagination
                page={page}
                count={data.count}
                showingCount={data.results.length}
                itemLabel="candidates"
                onChange={(nextPage) => applyQuery(filters, nextPage)}
              />
            </>
          )
        )}
      </section>
    </>
  );
}
