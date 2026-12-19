import { useEffect, useState } from "react";
import { Link, useParams, useLocation } from "react-router-dom";
import { api, errorText, pdfBlob, resolveMediaUrl } from "../../services/api";
import { Loading, Notice, Status, Confirm } from "../../components/Common";
import CertificateActions from "../../components/CertificateActions";

export default function StudentDetail() {
  const { id } = useParams();
  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [preview, setPreview] = useState(""),
    [confirm, setConfirm] = useState(false),
    [endDateInput, setEndDateInput] = useState(""),
    [viewDoc, setViewDoc] = useState(null),
    [idImgError, setIdImgError] = useState(false),
    [selfieImgError, setSelfieImgError] = useState(false);

  async function load() {
    const { data } = await api.get(`/admin/students/${id}/`);
    setData(data);
    if (data.end_date) setEndDateInput(data.end_date);
  }

  useEffect(() => {
    let live = true;
    api
      .get(`/admin/students/${id}/`)
      .then((r) => {
        if (live) {
          setData(r.data);
          if (r.data.end_date) setEndDateInput(r.data.end_date);
        }
      })
      .catch(async (e) => {
        const msg = await errorText(e);
        if (live) setError(msg);
      });
    return () => {
      live = false;
    };
  }, [id]);

  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview);
    },
    [preview],
  );

  async function perform(action, success) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const res = await action();
      await load();
      setMessage(res?.data?.message || success);
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
      setConfirm(false);
    }
  }

  async function showPreview() {
    if (!data.internship_id) {
      setError("Internship record not found for this candidate. Please edit candidate details first.");
      return;
    }
    if (!data.end_date && !endDateInput) {
      setError("Please set and save the internship End Date before previewing the certificate.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      if (endDateInput && endDateInput !== data.end_date) {
        await api.patch(`/admin/internships/${data.internship_id}/end-date/`, {
          end_date: endDateInput,
        });
        await load();
      }
      setPreview(
        URL.createObjectURL(
          await pdfBlob(`/admin/certificates/preview/${data.internship_id}/`),
        ),
      );
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function showAppointmentLetter() {
    setBusy(true);
    setError("");
    try {
      const blob = await pdfBlob(`/admin/students/${data.id}/appointment-letter/`);
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function showPaymentReceipt() {
    setBusy(true);
    setError("");
    try {
      const blob = await pdfBlob(`/admin/students/${data.id}/receipt/`);
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank");
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }

  function handleStartGenerate() {
    setError("");
    if (!data.internship_id) {
      setError("Internship record not found for this candidate. Please edit candidate details first.");
      return;
    }
    if (!data.end_date && !endDateInput) {
      setError("Please set the internship End Date before generating the certificate.");
      return;
    }
    setConfirm(true);
  }

  if (!data) return error ? <Notice message={error} /> : <Loading />;

  let backSearch = location.state?.backSearch ?? "";
  if (!backSearch) {
    try {
      backSearch = sessionStorage.getItem("wingroo_admin_students_search") || "";
    } catch {
      backSearch = "";
    }
  }
  const backBranch = backSearch ? new URLSearchParams(backSearch).get("branch") : "";

  return (
    <>
      <Link to={`${prefix}/admin/students${backSearch}`} className="back-link">
        {backBranch
          ? `← Back to ${backBranch} candidates`
          : backSearch
            ? "← Back to filtered candidates"
            : "← All candidates"}
      </Link>
      <div className="d-flex justify-content-between align-items-center my-3 gap-3 flex-wrap">
        <div>
          <div className="d-flex align-items-center gap-2 flex-wrap">
            <h1 className="mb-0">{data.full_name}</h1>
            {data.candidate_type === "PROJECT_CLIENT" ? (
              <span className="badge border py-1 px-2" style={{ background: "#f3e8ff", color: "#7c3aed", borderColor: "#d8b4fe" }}>
                <i className="bi bi-laptop me-1"></i> Project Client Candidate
              </span>
            ) : (
              <span className="badge bg-primary-subtle text-primary border border-primary-subtle py-1 px-2">
                <i className="bi bi-mortarboard me-1"></i> Internship & Event Candidate
              </span>
            )}
          </div>
          <p className="text-secondary mb-0 mt-1">
            {data.register_number} · {data.email}
          </p>
        </div>
        <Status value={data.status} />
      </div>

      <Notice message={error} />
      <Notice message={message} type="success" />

      {/* Admin End Date Control Box */}
      {!data.certificate && (
        <section className="card p-3 mb-4 border-primary bg-light shadow-sm">
          <div className="row align-items-center g-3">
            <div className="col-lg-7">
              <h2 className="h6 mb-1 text-primary fw-bold">
                <i className="bi bi-calendar-check me-2"></i>Internship Schedule &amp; End Date (Counseller Controlled)
              </h2>
              <p className="text-secondary small mb-0">
                Candidate registered with Start date: <strong>{data.start_date || "Not set"}</strong>.
                {data.end_date ? (
                  <> End date set by Counseller: <strong className="text-success">{data.end_date}</strong> ({data.duration_days} days) — Ready to generate certificate.</>
                ) : (
                  <span className="text-warning-emphasis fw-semibold"> End date not yet sent by Counseller. Counseller must enter End Date and click Send to Admin to enable Generate Certificate.</span>
                )}
              </p>
            </div>
            <div className="col-lg-5">
              <div className="input-group">
                <input
                  type="date"
                  className="form-control"
                  value={endDateInput || ""}
                  min={data.start_date}
                  onChange={(e) => setEndDateInput(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busy || !endDateInput || endDateInput === data.end_date}
                  onClick={() => {
                    if (!data.internship_id) {
                      setError("Internship record not found for this candidate. Please edit candidate details first.");
                      return;
                    }
                    perform(async () => {
                      await api.patch(
                        `/admin/internships/${data.internship_id}/end-date/`,
                        { end_date: endDateInput },
                      );
                    }, "End date updated successfully.");
                  }}
                >
                  Save End Date
                </button>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Action Buttons */}
      <section className="card p-4 mb-4">
        {(!data.status || data.status === "REGISTERED" || data.status === "PENDING_APPROVAL" || data.status === "PENDING" || data.status === "REJECTED") && (
          data.sent_to_admin ? (
            <div className="alert alert-success py-2 px-3 small mb-3 d-flex align-items-center gap-2">
              <i className="bi bi-unlock-fill"></i>
              <span>
                Unlocked by Counseller
                {(data.payment_method || data.payment_amount) && (
                  <> — Payment: <strong>{data.payment_method || "Recorded"}</strong>{data.payment_amount ? (data.payment_amount === "Not needed" ? " · Not needed" : ` · ₹${data.payment_amount}`) : ""}</>
                )}
              </span>
            </div>
          ) : (
            <div className="alert alert-warning py-2 px-3 small mb-3 d-flex align-items-center gap-2">
              <i className="bi bi-lock-fill"></i>
              <span>
                <strong>Approval Locked:</strong> Counseller must enter Payment Method &amp; Amount and click <strong>Send to Admin</strong> before Admin can approve this candidate.
              </span>
            </div>
          )
        )}
        <div className="d-flex flex-wrap gap-2">
          {(!data.status || data.status === "REGISTERED" || data.status === "PENDING_APPROVAL" || data.status === "PENDING") && (
            <>
              <button
                className={`btn ${data.sent_to_admin ? "btn-success shadow-sm" : "btn-secondary"} d-flex align-items-center gap-2`}
                disabled={busy || !data.sent_to_admin}
                title={
                  data.sent_to_admin
                    ? "Approve candidate and send official appointment letter"
                    : "Locked until Counseller sends candidate to Admin"
                }
                onClick={() =>
                  perform(
                    () => api.post(`/admin/students/${data.id}/approve/`),
                    "Candidate approved successfully! Official appointment letter sent to candidate email.",
                  )
                }
              >
                <i className={`bi ${data.sent_to_admin ? "bi-check-circle-fill" : "bi-lock-fill"}`}></i>
                {data.sent_to_admin ? "Approve & Send Appointment Letter" : "Approve Locked (Awaiting Counseller)"}
              </button>
              <button
                className="btn btn-outline-danger d-flex align-items-center gap-2"
                disabled={busy}
                onClick={() =>
                  perform(
                    () => api.post(`/admin/students/${data.id}/reject/`),
                    "Candidate registration has been rejected. No email sent.",
                  )
                }
              >
                <i className="bi bi-x-circle"></i> Reject Application
              </button>
            </>
          )}

          {(data.status === "APPROVED" || data.status === "IN_PROGRESS" || data.status === "CERTIFICATE_ISSUED" || data.status === "COMPLETED") && (
            <>
              <button
                className="btn btn-outline-secondary d-flex align-items-center gap-2"
                disabled={busy}
                onClick={() =>
                  perform(
                    () => api.post(`/admin/students/${data.id}/resend-letter/`),
                    "Appointment letter has been resent to candidate email.",
                  )
                }
              >
                <i className="bi bi-envelope-check"></i> Resend Appointment Letter
              </button>
              <button
                className="btn btn-outline-primary d-flex align-items-center gap-2"
                disabled={busy}
                onClick={showAppointmentLetter}
              >
                <i className="bi bi-file-earmark-pdf-fill"></i> Appointment Letter (PDF)
              </button>
            </>
          )}

          {data.status === "REJECTED" && (
            <button
              className={`btn ${data.sent_to_admin ? "btn-outline-success" : "btn-outline-secondary"} d-flex align-items-center gap-2`}
              disabled={busy || !data.sent_to_admin}
              title={
                data.sent_to_admin
                  ? "Approve candidate now"
                  : "Locked until Counseller sends candidate to Admin"
              }
              onClick={() =>
                perform(
                  () => api.post(`/admin/students/${data.id}/approve/`),
                  "Candidate approved successfully! Official appointment letter sent.",
                )
              }
            >
              <i className={`bi ${data.sent_to_admin ? "bi-check-circle-fill" : "bi-lock-fill"}`}></i>
              {data.sent_to_admin ? "Approve Candidate Now" : "Approve Locked (Awaiting Counseller)"}
            </button>
          )}

          {data.sent_to_admin && data.receipt_number && (
            <>
              <button
                type="button"
                className="btn btn-outline-success d-flex align-items-center gap-2"
                disabled={busy}
                onClick={showPaymentReceipt}
              >
                <i className="bi bi-receipt"></i> Payment Receipt ({data.receipt_number})
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary d-flex align-items-center gap-2"
                disabled={busy}
                onClick={() =>
                  perform(
                    () => api.post(`/admin/students/${data.id}/resend-receipt/`),
                    `Payment receipt (${data.receipt_number}) resent to candidate email.`,
                  )
                }
              >
                <i className="bi bi-envelope-check"></i> Resend Payment Receipt
              </button>
            </>
          )}

          {!data.certificate ? (
            <>
              <button
                className="btn btn-outline-primary"
                disabled={busy}
                onClick={showPreview}
              >
                {busy ? "Please wait…" : "Preview certificate"}
              </button>
              <button
                className="btn btn-success"
                disabled={busy || !data.end_date || !data.sent_to_admin || (data.status !== "IN_PROGRESS" && data.status !== "APPROVED")}
                title={!data.end_date ? "Counseller must enter End Date and click Send to Admin first" : "Generate final certificate"}
                onClick={handleStartGenerate}
              >
                <i className="bi bi-patch-check me-1"></i> Generate certificate
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className="btn btn-outline-primary d-flex align-items-center gap-2"
                disabled={busy}
                onClick={() =>
                  perform(
                    () => api.post(`/admin/certificates/regenerate/${data.internship_id}/`),
                    "Certificate regenerated successfully! Updated in Candidate Portal & Counseller Panel.",
                  )
                }
              >
                <i className="bi bi-arrow-clockwise"></i>
                {busy ? "Regenerating…" : "Regenerate Certificate"}
              </button>
              <button
                type="button"
                className="btn btn-outline-secondary d-flex align-items-center gap-2"
                disabled={busy}
                onClick={() =>
                  perform(
                    () => api.post(`/admin/students/${data.id}/resend-certificate/`),
                    `Certificate (${data.certificate.certificate_id}) resent to candidate email.`,
                  )
                }
              >
                <i className="bi bi-envelope-check"></i> Resend Certificate Email
              </button>
            </>
          )}
        </div>

        <dl className="details-grid mt-4">
              {[
                ["Category / Role", data.candidate_type_display || "College Intern"],
                [
                  data.candidate_type === "SCHOOL_STUDENT"
                    ? "School Name"
                    : data.candidate_type === "COLLEGE_COMPLETED"
                    ? "Graduated College"
                    : "College",
                  data.college_name,
                ],
                [
                  data.candidate_type === "SCHOOL_STUDENT"
                    ? "Board / Stream"
                    : "Department",
                  data.department,
                ],
                [
                  data.candidate_type === "SCHOOL_STUDENT"
                    ? "Class / Standard"
                    : data.candidate_type === "COLLEGE_COMPLETED"
                    ? "Qualification / Degree"
                    : "Course / Degree",
                  data.course,
                ],
                [
                  data.candidate_type === "SCHOOL_STUDENT"
                    ? "School Roll Number"
                    : data.candidate_type === "COLLEGE_COMPLETED"
                    ? "Member / Reg ID"
                    : "Register Number",
                  data.register_number,
                ],
                ["Gender", data.gender],
                ["Internship Mode", data.internship_mode || "Offline"],
                ["Branch / Location", data.branch || "100ft"],
                ["Reporting Time", data.reporting_time || "11:00 AM"],
                ["Mobile", data.mobile_number],
                ["Project", data.project_name],
                ["Start date", data.start_date],
                ["End date", data.end_date || "Not fixed yet (Admin must set)"],
                ["Program Duration", data.duration || "15 Days Internship Program"],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>

            {/* Candidate Verification Documents Section */}
            {(() => {
              const collegeIdUrl = resolveMediaUrl(data.college_id_card);
              const isPdf =
                collegeIdUrl &&
                (collegeIdUrl.toLowerCase().includes(".pdf") ||
                  collegeIdUrl.startsWith("data:application/pdf"));
              const selfieUrl = resolveMediaUrl(data.selfie_photo);
              const docTitle =
                data.candidate_type === "SCHOOL_STUDENT"
                  ? "School ID Card / Student Proof"
                  : data.candidate_type === "COLLEGE_COMPLETED"
                  ? "Any ID Proof"
                  : "College ID Card";

              return (
                <div className="mt-4 pt-3 border-top">
                  <h2 className="h6 fw-bold mb-3 text-secondary text-uppercase tracking-wide">
                    <i className="bi bi-shield-check me-2 text-primary"></i>Candidate Registration Documents
                  </h2>
                  <div className="row g-4">
                    {/* College ID Card */}
                    <div className="col-md-6">
                      <div className="card p-3 h-100 bg-white border shadow-sm">
                        <div className="d-flex justify-content-between align-items-center mb-2">
                          <span className="small fw-bold text-uppercase text-secondary">
                            <i className="bi bi-person-badge me-1"></i> {docTitle}
                          </span>
                          {collegeIdUrl && (
                            <span className="badge text-bg-success">
                              <i className="bi bi-check-circle me-1"></i> Attached
                            </span>
                          )}
                        </div>

                        {collegeIdUrl ? (
                          <div>
                            {isPdf ? (
                              <div className="p-4 border rounded bg-light text-center mb-3">
                                <i className="bi bi-file-earmark-pdf-fill text-danger fs-1 d-block mb-2"></i>
                                <span className="fw-semibold text-dark d-block mb-1">
                                  College ID Card (PDF)
                                </span>
                                <small className="text-muted d-block mb-3">
                                  Document is attached in PDF format.
                                </small>
                                <div className="d-flex justify-content-center gap-2">
                                  <a
                                    href={collegeIdUrl}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="btn btn-sm btn-primary"
                                  >
                                    <i className="bi bi-box-arrow-up-right me-1"></i> View PDF in New Tab ↗
                                  </a>
                                </div>
                              </div>
                            ) : (
                              <div>
                                <div
                                  className="border rounded p-1 mb-3 bg-light text-center"
                                  style={{ cursor: "pointer", overflow: "hidden" }}
                                  onClick={() =>
                                    setViewDoc({
                                      title: "College ID Card",
                                      url: collegeIdUrl,
                                      isPdf: false,
                                    })
                                  }
                                  title="Click to view full image"
                                >
                                  {idImgError ? (
                                    <div className="p-3 bg-light text-center border rounded">
                                      <i className="bi bi-exclamation-triangle text-warning fs-3 d-block mb-1"></i>
                                      <span className="small text-danger fw-semibold d-block">Document file not found on server (404)</span>
                                      <small className="text-muted d-block">File may have been moved or removed during redeployment.</small>
                                    </div>
                                  ) : (
                                    <img
                                      src={collegeIdUrl}
                                      alt="College ID Card"
                                      onError={() => setIdImgError(true)}
                                      style={{
                                        maxHeight: "180px",
                                        maxWidth: "100%",
                                        objectFit: "contain",
                                        borderRadius: "4px",
                                      }}
                                    />
                                  )}
                                </div>
                                <div className="d-flex gap-2">
                                  {!idImgError && (
                                    <button
                                      type="button"
                                      className="btn btn-sm btn-outline-primary"
                                      onClick={() =>
                                        setViewDoc({
                                          title: "College ID Card",
                                          url: collegeIdUrl,
                                          isPdf: false,
                                        })
                                      }
                                    >
                                      <i className="bi bi-arrows-fullscreen me-1"></i> Enlarge ID
                                    </button>
                                  )}
                                  <a
                                    href={collegeIdUrl}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="btn btn-sm btn-link text-decoration-none"
                                  >
                                    Open Full ID ↗
                                  </a>
                                </div>
                              </div>
                            )}
                          </div>
                        ) : (
                          <div className="p-4 text-center text-muted border border-dashed rounded bg-light">
                            <i className="bi bi-file-earmark-x fs-2 d-block mb-1 text-secondary"></i>
                            <small>No College ID card uploaded for this candidate.</small>
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Selfie Photo */}
                    <div className="col-md-6">
                      <div className="card p-3 h-100 bg-white border shadow-sm">
                        <div className="d-flex justify-content-between align-items-center mb-2">
                          <span className="small fw-bold text-uppercase text-secondary">
                            <i className="bi bi-camera me-1"></i> Candidate Selfie Photo
                          </span>
                          {selfieUrl && (
                            <span className="badge text-bg-success">
                              <i className="bi bi-check-circle me-1"></i> Attached
                            </span>
                          )}
                        </div>

                        {selfieUrl ? (
                          <div className="d-flex align-items-center gap-3">
                            <div
                              style={{ cursor: "pointer" }}
                              onClick={() => {
                                if (!selfieImgError) {
                                  setViewDoc({
                                    title: `${data.full_name} - Selfie Photo`,
                                    url: selfieUrl,
                                    isPdf: false,
                                  });
                                }
                              }}
                              title={selfieImgError ? "Selfie not found on server" : "Click to enlarge"}
                            >
                              {selfieImgError ? (
                                <div
                                  style={{
                                    width: "100px",
                                    height: "100px",
                                    borderRadius: "50%",
                                    background: "#fff3cd",
                                    border: "3px dashed #ffc107",
                                    display: "flex",
                                    flexDirection: "column",
                                    alignItems: "center",
                                    justifyContent: "center",
                                    color: "#856404",
                                  }}
                                  title="Selfie photo not found on server (404)"
                                >
                                  <i className="bi bi-person-x fs-2"></i>
                                  <span style={{ fontSize: "10px", fontWeight: "bold" }}>Not found</span>
                                </div>
                              ) : (
                                <img
                                  src={selfieUrl}
                                  alt="Candidate Selfie"
                                  onError={() => setSelfieImgError(true)}
                                  style={{
                                    width: "110px",
                                    height: "110px",
                                    objectFit: "cover",
                                    borderRadius: "50%",
                                    border: "4px solid #198754",
                                    boxShadow: "0 2px 8px rgba(0,0,0,0.12)",
                                  }}
                                />
                              )}
                            </div>
                            <div>
                              <h3 className="h6 mb-1 text-dark">{data.full_name}</h3>
                              <small className="text-muted d-block mb-3">
                                Selfie captured during candidate registration.
                              </small>
                              <div className="d-flex gap-2">
                                <button
                                  type="button"
                                  className="btn btn-sm btn-outline-success"
                                  onClick={() =>
                                    setViewDoc({
                                      title: `${data.full_name} - Selfie Photo`,
                                      url: selfieUrl,
                                      isPdf: false,
                                    })
                                  }
                                >
                                  <i className="bi bi-arrows-fullscreen me-1"></i> Enlarge Photo
                                </button>
                                <a
                                  href={selfieUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="btn btn-sm btn-link text-decoration-none"
                                >
                                  Open Full Selfie ↗
                                </a>
                              </div>
                            </div>
                          </div>
                        ) : (
                          <div className="p-4 text-center text-muted border border-dashed rounded bg-light">
                            <i className="bi bi-person-x fs-2 d-block mb-1 text-secondary"></i>
                            <small>No selfie photo uploaded for this candidate.</small>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })()}
      </section>

      {/* Certificate Preview (Watermarked) */}
      {preview && (
        <section className="card p-4 mb-4">
          <h2 className="h4">Certificate preview</h2>
          <p className="text-secondary">
            Review the spelling, dates, title and pronouns. This preview is not
            a valid certificate.
          </p>
          <iframe
            className="pdf-frame"
            src={preview}
            title="Certificate preview"
          />
          <div className="d-flex gap-2 mt-3">
            <button
              className="btn btn-light"
              onClick={() => setPreview("")}
            >
              Close preview
            </button>
            <button
              className="btn btn-success"
              disabled={busy}
              onClick={handleStartGenerate}
            >
              Generate final certificate
            </button>
          </div>
        </section>
      )}

      {/* Issued Certificate Section */}
      {data.certificate && (
        <section className="card p-4">
          <div className="d-flex justify-content-between align-items-center mb-3">
            <h2 className="h4 mb-0">Issued Certificate: {data.certificate.certificate_id}</h2>
            <Status value={data.certificate.status} />
          </div>
          <p className="text-secondary">
            Certificate is active and published. The candidate can now download and view this certificate.
          </p>
          <div className="d-flex flex-wrap align-items-center gap-2">
            <CertificateActions cert={data.certificate} />
            <button
              type="button"
              className="btn btn-outline-primary d-inline-flex align-items-center gap-1"
              disabled={busy}
              onClick={() =>
                perform(
                  () => api.post(`/admin/certificates/regenerate/${data.internship_id}/`),
                  "Certificate regenerated successfully! Updated in Candidate Portal & Counseller Panel.",
                )
              }
            >
              <i className="bi bi-arrow-clockwise"></i>
              {busy ? "Regenerating…" : "Regenerate Certificate"}
            </button>
            <button
              type="button"
              className="btn btn-outline-secondary d-inline-flex align-items-center gap-1"
              disabled={busy}
              onClick={() =>
                perform(
                  () => api.post(`/admin/students/${data.id}/resend-certificate/`),
                  `Certificate (${data.certificate.certificate_id}) resent to candidate email.`,
                )
              }
            >
              <i className="bi bi-envelope-check"></i> Resend Email
            </button>
          </div>
        </section>
      )}

      {/* Confirmation Modal */}
      {confirm && (
        <Confirm
          title="Approve and Issue Certificate?"
          busy={busy}
          label="Generate final certificate"
          onCancel={() => setConfirm(false)}
          onConfirm={() =>
            perform(async () => {
              if (endDateInput && endDateInput !== data.end_date) {
                await api.patch(
                  `/admin/internships/${data.internship_id}/end-date/`,
                  { end_date: endDateInput },
                );
              }
              await api.post(
                `/admin/certificates/generate/${data.internship_id}/`,
              );
              setPreview("");
            }, "Certificate generated successfully.")
          }
        >
          <p>
            The certificate will be officially issued for candidate <strong>{data.full_name}</strong> from <strong>{data.start_date}</strong> to <strong>{endDateInput || data.end_date}</strong>.
          </p>
          {data.selfie_photo ? (
            <div className="d-flex align-items-center gap-2 p-2 mb-2 bg-success-subtle text-success-emphasis rounded border border-success-subtle small">
              <i className="bi bi-person-check-fill fs-5"></i>
              <span><strong>Candidate Photo Attached:</strong> Candidate's passport photo will be officially printed in the top-right corner of the certificate.</span>
            </div>
          ) : (
            <div className="d-flex align-items-center gap-2 p-2 mb-2 bg-warning-subtle text-warning-emphasis rounded border border-warning-subtle small">
              <i className="bi bi-exclamation-triangle-fill fs-5"></i>
              <span><strong>No Candidate Photo Attached:</strong> The certificate will be generated without a candidate photo. You can attach a photo under "Edit details" first if needed.</span>
            </div>
          )}
          <p className="text-secondary small mb-0">
            Once generated, the candidate will immediately see the certificate download option in their dashboard, and the QR code will be publicly verifiable.
          </p>
        </Confirm>
      )}

      {/* Document Lightbox Modal */}

      {viewDoc && (
        <div
          className="modal fade show d-block"
          tabIndex="-1"
          style={{ backgroundColor: "rgba(0,0,0,0.75)", zIndex: 1055 }}
          onClick={() => setViewDoc(null)}
        >
          <div
            className="modal-dialog modal-dialog-centered modal-lg"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-content shadow-lg border-0">
              <div className="modal-header py-2 px-3 bg-light">
                <h5 className="modal-title h6 mb-0 fw-bold">{viewDoc.title}</h5>
                <button
                  type="button"
                  className="btn-close"
                  onClick={() => setViewDoc(null)}
                />
              </div>
              <div
                className="modal-body p-3 text-center bg-dark d-flex justify-content-center align-items-center"
                style={{ minHeight: "350px" }}
              >
                {viewDoc.isPdf ? (
                  <iframe
                    src={viewDoc.url}
                    title={viewDoc.title}
                    style={{ width: "100%", height: "550px", border: "none" }}
                  />
                ) : (
                  <img
                    src={viewDoc.url}
                    alt={viewDoc.title}
                    style={{
                      maxHeight: "75vh",
                      maxWidth: "100%",
                      objectFit: "contain",
                      borderRadius: "6px",
                    }}
                  />
                )}
              </div>
              <div className="modal-footer py-2 px-3 bg-light d-flex justify-content-between">
                <a
                  href={viewDoc.url}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-sm btn-outline-primary"
                >
                  <i className="bi bi-box-arrow-up-right me-1"></i> Open Full in New Tab
                </a>
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  onClick={() => setViewDoc(null)}
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

