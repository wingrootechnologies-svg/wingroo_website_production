import { useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { api, errorText, pdfBlob } from "../../services/api";
import {
  Loading,
  Notice,
  Status,
  Pagination,
  Confirm,
  dateLabel,
} from "../../components/Common";
import { PROJECT_OPTIONS, BRANCH_OPTIONS, DURATION_OPTIONS, sortCandidatesByStatus } from "../../components/StudentFields";

const CANDIDATE_SEGMENTS = [
  { key: "REGULAR", label: "Candidates", icon: "people-fill" },
  { key: "IIE", label: "IIE Candidate Intern", icon: "mortarboard-fill" },
];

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

export default function Students() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filters, setFilters] = useState(() => readFiltersFromParams(searchParams)),
    [data, setData] = useState(null),
    [error, setError] = useState(""),
    [successMsg, setSuccessMsg] = useState(""),
    [actionBusy, setActionBusy] = useState({}),
    [deleteTarget, setDeleteTarget] = useState(null);
  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";
  const rawSegment = (searchParams.get("segment") || "REGULAR").trim().toUpperCase();
  const activeSegment = rawSegment === "IIE" ? "IIE" : "REGULAR";
  const page = Math.max(1, parseInt(searchParams.get("page") || "1", 10) || 1);
  const paramsKey = searchParams.toString();

  function applyQuery(nextFilters, nextPage = 1, nextSegment = activeSegment) {
    const params = new URLSearchParams();
    if (nextSegment === "IIE") params.set("segment", "IIE");
    for (const key of FILTER_KEYS) {
      const val = (nextFilters[key] || "").trim();
      if (val) params.set(key, val);
    }
    if (nextPage > 1) params.set("page", String(nextPage));
    setSearchParams(params);
  }

  function switchSegment(segKey) {
    setError("");
    setSuccessMsg("");
    applyQuery(filters, 1, segKey);
  }

  function updateImmediateFilter(key, value) {
    const next = { ...filters, [key]: value };
    setFilters(next);
    applyQuery(next, 1, activeSegment);
  }

  function refreshStudentsSilent() {
    const currentFilters = readFiltersFromParams(searchParams);
    api
      .get("/admin/students/", { params: { ...currentFilters, segment: activeSegment, page } })
      .then((r) => setData(r.data))
      .catch(() => {});
  }

  async function handleApprove(studentId) {
    if (!studentId) return;
    setActionBusy((prev) => ({ ...prev, [studentId]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/students/${studentId}/approve/`);
      setSuccessMsg(res.data?.message || "Candidate approved successfully! Official appointment letter sent.");
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          results: sortCandidatesByStatus(
            prev.results.map((cand) =>
              cand.id === studentId
                ? { ...cand, ...(res.data?.student || {}), status: res.data?.student?.status || "IN_PROGRESS" }
                : cand
            )
          ),
        };
      });
      refreshStudentsSilent();
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [studentId]: false }));
    }
  }

  async function handleReject(studentId) {
    if (!studentId) return;
    if (!window.confirm("Are you sure you want to reject this candidate's registration?")) return;
    setActionBusy((prev) => ({ ...prev, [studentId]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/students/${studentId}/reject/`);
      setSuccessMsg(res.data?.message || "Candidate registration has been rejected. No email sent.");
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          results: sortCandidatesByStatus(
            prev.results.map((cand) =>
              cand.id === studentId
                ? { ...cand, ...(res.data?.student || {}), status: "REJECTED" }
                : cand
            )
          ),
        };
      });
      refreshStudentsSilent();
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [studentId]: false }));
    }
  }

  async function handleResendLetter(studentId) {
    if (!studentId) return;
    setActionBusy((prev) => ({ ...prev, [studentId]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/students/${studentId}/resend-letter/`);
      setSuccessMsg(res.data?.message || "Appointment letter has been resent successfully.");
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [studentId]: false }));
    }
  }

  async function handleResendReceipt(studentId) {
    if (!studentId) return;
    setActionBusy((prev) => ({ ...prev, [studentId]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/students/${studentId}/resend-receipt/`);
      setSuccessMsg(res.data?.message || "Payment receipt has been resent to candidate email.");
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [studentId]: false }));
    }
  }

  async function handleResendCertificate(studentId) {
    if (!studentId) return;
    setActionBusy((prev) => ({ ...prev, [studentId]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/students/${studentId}/resend-certificate/`);
      setSuccessMsg(res.data?.message || "Certificate has been resent to candidate email.");
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [studentId]: false }));
    }
  }

  async function handleViewLetter(studentId) {
    if (!studentId) return;
    setError("");
    try {
      const blob = await pdfBlob(`/admin/students/${studentId}/appointment-letter/`);
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
    } catch (e) {
      setError(await errorText(e));
    }
  }

  async function handleViewReceipt(studentId) {
    if (!studentId) return;
    setError("");
    try {
      const blob = await pdfBlob(`/admin/students/${studentId}/receipt/`);
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
    } catch (e) {
      setError(await errorText(e));
    }
  }

  async function handleGenerateCertificate(student) {
    if (!student?.internship_id) return;
    setActionBusy((prev) => ({ ...prev, [student.id]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/certificates/generate/${student.internship_id}/`);
      const certData = res.data;
      setSuccessMsg(`Certificate ${certData?.certificate_id || ""} generated for ${student.full_name}!`);
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          results: sortCandidatesByStatus(
            prev.results.map((cand) =>
              cand.id === student.id
                ? { ...cand, status: "CERTIFICATE_ISSUED", certificate: certData }
                : cand
            )
          ),
        };
      });
      refreshStudentsSilent();
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [student.id]: false }));
    }
  }

  async function handleRegenerateCertificate(student) {
    if (!student?.internship_id) return;
    setActionBusy((prev) => ({ ...prev, [student.id]: true }));
    setError("");
    setSuccessMsg("");
    try {
      const res = await api.post(`/admin/certificates/regenerate/${student.internship_id}/`);
      const certData = res.data?.certificate || res.data;
      const updatedStudent = res.data?.student;
      setSuccessMsg(
        res.data?.message ||
          `Certificate ${certData?.certificate_id || ""} regenerated for ${student.full_name}! Updated across Candidate Portal & Counseller Panel.`
      );
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          results: sortCandidatesByStatus(
            prev.results.map((cand) =>
              cand.id === student.id
                ? {
                    ...cand,
                    ...(updatedStudent || {}),
                    status: "CERTIFICATE_ISSUED",
                    certificate: certData,
                  }
                : cand
            )
          ),
        };
      });
      refreshStudentsSilent();
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((prev) => ({ ...prev, [student.id]: false }));
    }
  }

  async function handleDeleteCandidate(student) {
    if (!student?.id) return;
    setError("");
    setSuccessMsg("");
    setActionBusy((b) => ({ ...b, [student.id]: true }));
    const moveToPrevPage = data?.results?.length === 1 && page > 1;
    try {
      await api.delete(`/admin/students/${student.id}/`);
      setDeleteTarget(null);
      setSuccessMsg(`Candidate "${student.full_name}" deleted.`);
      if (moveToPrevPage) {
        applyQuery(filters, Math.max(1, page - 1));
      } else {
        setData((prev) =>
          prev
            ? {
                ...prev,
                count: Math.max(0, (prev.count || 0) - 1),
                total_candidates:
                  typeof prev.total_candidates === "number"
                    ? Math.max(0, prev.total_candidates - 1)
                    : prev.total_candidates,
                results: prev.results.filter((cand) => cand.id !== student.id),
              }
            : prev
        );
      }
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setActionBusy((b) => ({ ...b, [student.id]: false }));
    }
  }

  useEffect(() => {
    let live = true;
    const currentFilters = readFiltersFromParams(searchParams);
    setFilters(currentFilters);
    try {
      sessionStorage.setItem(
        "wingroo_admin_students_search",
        paramsKey ? `?${paramsKey}` : ""
      );
    } catch {}
    setData(null);
    setError("");
    api
      .get("/admin/students/", { params: { ...currentFilters, segment: activeSegment, page } })
      .then((r) => {
        if (live) setData(r.data);
      })
      .catch(async (e) => {
        const message = await errorText(e);
        if (live) setError(message);
      });
    return () => {
      live = false;
    };
  }, [paramsKey, page, activeSegment]);
  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3 mb-3">
        <div>
          <div className="eyebrow">MANAGEMENT</div>
          <h1 className="mt-2 mb-1">
            {location.pathname.endsWith("internships") ? "Internships" : "Candidates"}
          </h1>
          <p className="text-secondary mb-0">
            Review details and guide each internship through approval.
          </p>
        </div>
        {data && (
          <div className="d-flex align-items-center gap-2 flex-wrap">
            <div className="bg-primary-subtle text-primary border border-primary-subtle rounded-pill px-3 py-2 fw-semibold">
              <i className="bi bi-people-fill me-2" aria-hidden="true"></i>
              Total Candidates: {data.total_candidates ?? data.count}
            </div>
            {data.segment_counts?.[activeSegment] != null && data.count !== data.segment_counts[activeSegment] ? (
              <div className="bg-light text-dark border rounded-pill px-3 py-2 fw-semibold">
                Filtered: {data.count}
              </div>
            ) : activeSegment === "IIE" ? (
              <div className="bg-info-subtle text-info-emphasis border border-info-subtle rounded-pill px-3 py-2 fw-semibold">
                IIE Candidate Intern: {data.count}
              </div>
            ) : null}
          </div>
        )}
      </div>

      {/* Segmented Tabs: Regular Candidates vs IIE Candidate Intern */}
      <div
        className="d-inline-flex flex-wrap gap-1 p-1 bg-light border rounded-3 mb-3 shadow-sm"
        role="tablist"
        aria-label="Candidate categories"
      >
        {CANDIDATE_SEGMENTS.map((seg) => {
          const isActive = activeSegment === seg.key;
          const cnt = data?.segment_counts?.[seg.key] ?? 0;
          return (
            <button
              key={seg.key}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={`btn btn-sm d-inline-flex align-items-center gap-2 px-3 py-2 rounded-2 ${
                isActive ? "btn-primary fw-semibold shadow-sm" : "btn-light text-secondary border-0"
              }`}
              onClick={() => switchSegment(seg.key)}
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
            applyQuery(filters, 1);
          }}
        >
          <div className="col-lg-3">
            <label className="form-label" htmlFor="search">
              Search candidates
            </label>
            <input
              id="search"
              className="form-control"
              placeholder="Name, register number or email"
              value={filters.search || ""}
              onChange={(e) =>
                setFilters({ ...filters, search: e.target.value })
              }
            />
          </div>
          <div className="col-lg-3">
            <label className="form-label" htmlFor="project">
              Project
            </label>
            <select
              id="project"
              className="form-select"
              value={filters.project_name || ""}
              onChange={(e) =>
                updateImmediateFilter("project_name", e.target.value)
              }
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
            <label className="form-label" htmlFor="branch">
              Branch / Location
            </label>
            <select
              id="branch"
              className="form-select"
              value={filters.branch || ""}
              onChange={(e) =>
                updateImmediateFilter("branch", e.target.value)
              }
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
            <label className="form-label" htmlFor="status">
              Status
            </label>
            <select
              id="status"
              className="form-select"
              value={filters.status || ""}
              onChange={(e) =>
                updateImmediateFilter("status", e.target.value)
              }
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
            <label className="form-label" htmlFor="duration">
              Program Duration
            </label>
            <select
              id="duration"
              className="form-select"
              value={filters.duration || ""}
              onChange={(e) =>
                updateImmediateFilter("duration", e.target.value)
              }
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
            <label className="form-label" htmlFor="candidate_type">
              Candidate Type
            </label>
            <select
              id="candidate_type"
              className="form-select"
              value={filters.candidate_type || ""}
              onChange={(e) =>
                updateImmediateFilter("candidate_type", e.target.value)
              }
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
              <label className="form-label" htmlFor={key}>
                {label}
              </label>
              <input
                id={key}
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
                applyQuery({}, 1, activeSegment);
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
                        "Dates",
                        "Status & Approval",
                        "Certificate",
                        "Receipt",
                        "Actions",
                      ].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.results.map((s) => (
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
                        <td className="text-nowrap">
                          {dateLabel(s.start_date)}
                          <small className="d-block">
                            to {dateLabel(s.end_date)}
                          </small>
                        </td>
                        <td>
                          {(!s.status || s.status === "REGISTERED" || s.status === "PENDING_APPROVAL" || s.status === "PENDING") ? (
                            <div className="d-flex flex-column gap-1">
                              <span className="badge text-bg-warning text-dark mb-1 d-inline-flex align-items-center gap-1" style={{ width: "fit-content", fontSize: "0.75rem" }}>
                                <i className="bi bi-clock-history"></i> Pending Approval
                              </span>
                              {s.sent_to_admin ? (
                                (s.payment_method || s.payment_amount) && (
                                  <small className="text-success fw-semibold d-block" style={{ fontSize: "0.72rem" }}>
                                    <i className="bi bi-cash-coin me-1"></i>
                                    {s.payment_method || "Paid"}{s.payment_amount ? (s.payment_amount === "Not needed" ? " · Not needed" : ` · ₹${s.payment_amount}`) : ""}
                                  </small>
                                )
                              ) : (
                                <small className="text-secondary fw-semibold d-block" style={{ fontSize: "0.72rem" }}>
                                  <i className="bi bi-lock-fill me-1 text-warning"></i>Locked (Awaiting Counseller)
                                </small>
                              )}
                              <div className="d-flex gap-1">
                                <button
                                  type="button"
                                  className={`btn btn-sm ${s.sent_to_admin ? "btn-success shadow-sm" : "btn-secondary"} px-2 py-1 d-flex align-items-center gap-1`}
                                  title={
                                    s.sent_to_admin
                                      ? "Approve candidate and send official appointment letter"
                                      : "Locked: Counseller must enter payment details and send to Admin first"
                                  }
                                  onClick={() => handleApprove(s.id)}
                                  disabled={actionBusy[s.id] || !s.sent_to_admin}
                                  style={{ fontSize: "0.78rem" }}
                                >
                                  {actionBusy[s.id] ? (
                                    <span className="spinner-border spinner-border-sm" />
                                  ) : s.sent_to_admin ? (
                                    <>
                                      <i className="bi bi-check-circle-fill"></i> Approve
                                    </>
                                  ) : (
                                    <>
                                      <i className="bi bi-lock-fill"></i> Approve
                                    </>
                                  )}
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-sm btn-outline-danger px-2 py-1 d-flex align-items-center gap-1"
                                  title="Reject registration"
                                  onClick={() => handleReject(s.id)}
                                  disabled={actionBusy[s.id]}
                                  style={{ fontSize: "0.78rem" }}
                                >
                                  <i className="bi bi-x-circle"></i> Reject
                                </button>
                              </div>
                            </div>
                          ) : (s.status === "APPROVED" || s.status === "IN_PROGRESS" || s.status === "CERTIFICATE_ISSUED" || s.status === "COMPLETED") ? (
                            <div className="d-flex flex-column gap-1">
                              {(s.status === "CERTIFICATE_ISSUED" || s.status === "COMPLETED") ? (
                                <Status value={s.status} />
                              ) : (
                                <span className="badge text-bg-success mb-1 d-inline-flex align-items-center gap-1" style={{ width: "fit-content", fontSize: "0.75rem" }}>
                                  <i className="bi bi-check-circle-fill"></i> {s.status === "APPROVED" ? "Approved" : "In Progress"}
                                </span>
                              )}
                              <div className="d-flex gap-1 flex-wrap">
                                <button
                                  type="button"
                                  className="btn btn-outline-secondary d-inline-flex align-items-center gap-1"
                                  style={{ fontSize: "0.72rem", padding: "2px 6px" }}
                                  title="Resend Appointment Letter Email"
                                  onClick={() => handleResendLetter(s.id)}
                                  disabled={actionBusy[s.id]}
                                >
                                  {actionBusy[s.id] ? (
                                    <span className="spinner-border spinner-border-sm" />
                                  ) : (
                                    <>
                                      <i className="bi bi-envelope-check"></i> Resend Email
                                    </>
                                  )}
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-outline-primary d-inline-flex align-items-center gap-1"
                                  style={{ fontSize: "0.72rem", padding: "2px 6px" }}
                                  title="Download / View Appointment Letter PDF"
                                  onClick={() => handleViewLetter(s.id)}
                                >
                                  <i className="bi bi-file-earmark-pdf"></i> PDF
                                </button>
                              </div>
                            </div>
                          ) : s.status === "REJECTED" ? (
                            <div className="d-flex flex-column gap-1">
                              <span className="badge text-bg-danger mb-1 d-inline-flex align-items-center gap-1" style={{ width: "fit-content", fontSize: "0.75rem" }}>
                                <i className="bi bi-x-circle-fill"></i> Rejected
                              </span>
                              <button
                                type="button"
                                className={`btn ${s.sent_to_admin ? "btn-outline-success" : "btn-outline-secondary"} d-inline-flex align-items-center gap-1`}
                                style={{ fontSize: "0.72rem", padding: "2px 6px", width: "fit-content" }}
                                title={
                                  s.sent_to_admin
                                    ? "Re-approve candidate and send appointment letter"
                                    : "Locked: Counseller must send candidate to Admin first"
                                }
                                onClick={() => handleApprove(s.id)}
                                disabled={actionBusy[s.id] || !s.sent_to_admin}
                              >
                                {!s.sent_to_admin && <i className="bi bi-lock-fill"></i>}
                                Approve Now
                              </button>
                            </div>
                          ) : (
                            <Status value={s.status} />
                          )}
                        </td>
                        <td>
                          {s.certificate ? (
                            <div className="d-flex flex-column gap-1">
                              <div className="d-flex align-items-center gap-1 flex-wrap">
                                <Status value={s.certificate.status} />
                                {s.certificate.certificate_id && (
                                  <small className="text-secondary fw-semibold" style={{ fontSize: "0.7rem" }}>
                                    {s.certificate.certificate_id}
                                  </small>
                                )}
                              </div>
                              <div className="d-flex gap-1 flex-wrap">
                                <button
                                  type="button"
                                  className="btn btn-sm btn-outline-primary text-nowrap d-inline-flex align-items-center gap-1"
                                  style={{ fontSize: "0.72rem", padding: "2px 8px", width: "fit-content" }}
                                  title="Regenerate certificate with latest candidate & internship details"
                                  disabled={Boolean(actionBusy[s.id])}
                                  onClick={() => handleRegenerateCertificate(s)}
                                >
                                  {actionBusy[s.id] ? (
                                    <span className="spinner-border spinner-border-sm" />
                                  ) : (
                                    <>
                                      <i className="bi bi-arrow-clockwise"></i> Regenerate Certificate
                                    </>
                                  )}
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-sm btn-outline-secondary text-nowrap d-inline-flex align-items-center gap-1"
                                  style={{ fontSize: "0.72rem", padding: "2px 8px", width: "fit-content" }}
                                  title="Resend Official Certificate PDF to Candidate Email"
                                  disabled={Boolean(actionBusy[s.id])}
                                  onClick={() => handleResendCertificate(s.id)}
                                >
                                  <i className="bi bi-envelope-check"></i> Resend Email
                                </button>
                              </div>
                            </div>
                          ) : (s.status === "IN_PROGRESS" || s.status === "APPROVED") && s.sent_to_admin && s.end_date ? (
                            <div className="d-flex flex-column gap-1">
                              <small className="text-success fw-semibold" style={{ fontSize: "0.72rem" }}>
                                <i className="bi bi-calendar-check me-1"></i>End Date Ready
                              </small>
                              <button
                                type="button"
                                className="btn btn-sm btn-primary text-nowrap d-inline-flex align-items-center gap-1 shadow-sm"
                                style={{ fontSize: "0.75rem", width: "fit-content" }}
                                disabled={Boolean(actionBusy[s.id])}
                                onClick={() => handleGenerateCertificate(s)}
                              >
                                {actionBusy[s.id] ? (
                                  <span className="spinner-border spinner-border-sm" />
                                ) : (
                                  <>
                                    <i className="bi bi-patch-check-fill"></i> Generate Certificate
                                  </>
                                )}
                              </button>
                            </div>
                          ) : (s.status === "IN_PROGRESS" || s.status === "APPROVED") ? (
                            <div className="d-flex flex-column gap-1">
                              <Status value={s.certificate?.status} />
                              <small className="text-secondary" style={{ fontSize: "0.7rem" }}>
                                Awaiting Counseller End Date
                              </small>
                            </div>
                          ) : (
                            <Status value={s.certificate?.status} />
                          )}
                        </td>
                        <td>
                          {s.sent_to_admin && s.receipt_number ? (
                            <div className="d-flex flex-column gap-1">
                              <small className="fw-semibold text-dark text-nowrap" style={{ fontSize: "0.75rem" }}>
                                {s.receipt_number}
                              </small>
                              <div className="d-flex gap-1 flex-wrap">
                                <button
                                  type="button"
                                  className="btn btn-outline-success btn-sm text-nowrap d-inline-flex align-items-center gap-1"
                                  style={{ fontSize: "0.72rem", padding: "2px 7px", width: "fit-content" }}
                                  onClick={() => handleViewReceipt(s.id)}
                                >
                                  <i className="bi bi-receipt"></i> View Receipt
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-outline-secondary btn-sm text-nowrap d-inline-flex align-items-center gap-1"
                                  style={{ fontSize: "0.72rem", padding: "2px 7px", width: "fit-content" }}
                                  title="Resend Payment Receipt PDF to Candidate Email"
                                  disabled={Boolean(actionBusy[s.id])}
                                  onClick={() => handleResendReceipt(s.id)}
                                >
                                  <i className="bi bi-envelope-check"></i> Resend Email
                                </button>
                              </div>
                            </div>
                          ) : (
                            <span className="badge text-bg-light text-secondary border" style={{ fontSize: "0.72rem" }}>
                              Not generated
                            </span>
                          )}
                        </td>
                        <td>
                          <div className="d-flex gap-2 align-items-center">
                            <Link
                              className="btn btn-sm btn-outline-primary text-nowrap"
                              to={`${prefix}/admin/students/${s.id}`}
                              state={{ backSearch: location.search }}
                            >
                              View / Review
                            </Link>
                            <button
                              type="button"
                              className="btn btn-sm btn-outline-danger text-nowrap"
                              disabled={Boolean(actionBusy[s.id])}
                              onClick={() => setDeleteTarget(s)}
                            >
                              Delete
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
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
      {deleteTarget && (
        <Confirm
          title="Delete Candidate"
          label="Delete"
          danger
          busy={Boolean(actionBusy[deleteTarget.id])}
          onCancel={() => setDeleteTarget(null)}
          onConfirm={() => handleDeleteCandidate(deleteTarget)}
        >
          Are you sure you want to permanently delete{" "}
          <strong>{deleteTarget.full_name}</strong> (
          {deleteTarget.register_number || deleteTarget.email})? This removes
          their profile, internship, and certificate records.
        </Confirm>
      )}
    </>
  );
}
