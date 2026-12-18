import { useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { api, downloadCertificate, errorText } from "../../services/api";
import {
  Loading,
  Notice,
  Status,
  Confirm,
  Pagination,
  dateLabel,
} from "../../components/Common";
import { BRANCH_OPTIONS } from "../../components/StudentFields";

export default function Certificates() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState(null),
    [search, setSearch] = useState(() => searchParams.get("search") || ""),
    [status, setStatus] = useState(() => searchParams.get("status") || ""),
    [branch, setBranch] = useState(() => searchParams.get("branch") || ""),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [confirm, setConfirm] = useState(null),
    [busy, setBusy] = useState(false),
    [revision, setRevision] = useState(0);
  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";
  const page = Math.max(1, parseInt(searchParams.get("page") || "1", 10) || 1);
  const paramsKey = searchParams.toString();

  function applyFilters(next = {}, nextPage = 1) {
    const params = new URLSearchParams();
    const s = (next.search !== undefined ? next.search : search).trim();
    const st = (next.status !== undefined ? next.status : status).trim();
    const br = (next.branch !== undefined ? next.branch : branch).trim();
    if (s) params.set("search", s);
    if (st) params.set("status", st);
    if (br) params.set("branch", br);
    if (nextPage > 1) params.set("page", String(nextPage));
    setSearchParams(params);
  }

  useEffect(() => {
    let live = true;
    const s = searchParams.get("search") || "";
    const st = searchParams.get("status") || "";
    const br = searchParams.get("branch") || "";
    setSearch(s);
    setStatus(st);
    setBranch(br);
    setData(null);
    setError("");
    const reqParams = { page };
    if (s) reqParams.search = s;
    if (st) reqParams.status = st;
    if (br) reqParams.branch = br;
    api
      .get("/admin/certificates/", { params: reqParams })
      .then((r) => {
        if (live) setData(r.data);
      })
      .catch(async (e) => {
        const msg = await errorText(e);
        if (live) setError(msg);
      });
    return () => {
      live = false;
    };
  }, [paramsKey, page, revision]);
  async function revoke() {
    setBusy(true);
    setError("");
    try {
      await api.patch(`/admin/certificates/${confirm.id}/revoke/`);
      setMessage("Certificate revoked. Public verification now shows Revoked.");
      setConfirm(null);
      setRevision(revision + 1);
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function download(c) {
    setBusy(true);
    try {
      await downloadCertificate(c);
      setMessage("Download started.");
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }
  async function resendCertificateEmail(c) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const res = await api.post(`/admin/certificates/${c.id}/resend/`);
      setMessage(res.data?.message || `Certificate ${c.certificate_id} resent to candidate email.`);
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="eyebrow">ISSUED RECORDS</div>
      <h1 className="mt-2">Certificates</h1>
      <p className="text-secondary">
        Access issued certificates and manage their validity.
      </p>
      <Notice message={error} />
      <Notice message={message} type="success" />
      <section className="card p-4">
        <form
          className="row g-2 mb-4"
          onSubmit={(e) => {
            e.preventDefault();
            applyFilters({}, 1);
          }}
        >
          <div className="col-md-4">
            <label className="form-label" htmlFor="cert-search">
              Certificate ID / Candidate / Reg No
            </label>
            <input
              id="cert-search"
              className="form-control"
              placeholder="Search ID, name, email, or reg no"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="col-md-3">
            <label className="form-label" htmlFor="cert-branch">
              Branch
            </label>
            <select
              id="cert-branch"
              className="form-select"
              value={branch}
              onChange={(e) => {
                const val = e.target.value;
                setBranch(val);
                applyFilters({ branch: val }, 1);
              }}
            >
              <option value="">All branches</option>
              {BRANCH_OPTIONS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </div>
          <div className="col-md-2">
            <label className="form-label" htmlFor="cert-status">
              Status
            </label>
            <select
              id="cert-status"
              className="form-select"
              value={status}
              onChange={(e) => {
                const val = e.target.value;
                setStatus(val);
                applyFilters({ status: val }, 1);
              }}
            >
              <option value="">All statuses</option>
              <option value="VALID">VALID</option>
              <option value="REVOKED">REVOKED</option>
            </select>
          </div>
          <div className="col-md-3 d-flex align-items-end gap-2">
            <button className="btn btn-primary">Filter</button>
            <button
              type="button"
              className="btn btn-light"
              onClick={() => {
                setSearch("");
                setStatus("");
                setBranch("");
                setSearchParams({});
              }}
            >
              Clear
            </button>
          </div>
        </form>
        {!data ? (
          <Loading />
        ) : (
          <>
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Certificate</th>
                    <th>Candidate / Project</th>
                    <th>Issued</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((c) => (
                    <tr key={c.id}>
                      <td>{c.certificate_id}</td>
                      <td>
                        {c.student_name}
                        <small className="d-block text-secondary">
                          {c.project_name}
                        </small>
                      </td>
                      <td>{dateLabel(c.issue_date)}</td>
                      <td>
                        <Status value={c.status} />
                      </td>
                      <td>
                        <div className="d-flex gap-2">
                          <Link
                            className="btn btn-sm btn-light"
                            to={c.verification_url?.startsWith('/') ? `${prefix}${c.verification_url}` : c.verification_url}
                          >
                            Verify
                          </Link>
                          <button
                            className="btn btn-sm btn-outline-primary"
                            disabled={busy || c.status === "REVOKED"}
                            onClick={() => download(c)}
                          >
                            Download
                          </button>
                          <button
                            className="btn btn-sm btn-outline-secondary"
                            disabled={busy || c.status === "REVOKED"}
                            onClick={() => resendCertificateEmail(c)}
                          >
                            Resend Email
                          </button>
                          {c.status === "VALID" && (
                            <button
                              className="btn btn-sm btn-outline-danger"
                              disabled={busy}
                              onClick={() => setConfirm(c)}
                            >
                              Revoke
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!data.results.length && (
                <p className="text-center py-4 text-secondary">
                  No certificates found.
                </p>
              )}
            </div>
            <Pagination
              page={page}
              count={data.count}
              showingCount={data.results.length}
              itemLabel="certificates"
              onChange={(nextPage) => applyFilters({}, nextPage)}
            />
          </>
        )}
      </section>
      {confirm && (
        <Confirm
          danger
          title="Revoke this certificate?"
          busy={busy}
          label="Revoke certificate"
          onConfirm={revoke}
          onCancel={() => setConfirm(null)}
        >
          <p>
            {confirm.certificate_id} will immediately show as revoked in public
            verification. This action cannot be undone in the portal.
          </p>
        </Confirm>
      )}
    </>
  );
}
