import { useEffect, useState } from "react";
import { api, errorText } from "../../services/api";
import { Loading, Notice, Status, dateLabel } from "../../components/Common";
import { BRANCH_OPTIONS } from "../../components/StudentFields";

const REPORT_SEGMENTS = [
  { key: "REGULAR", label: "Regular Candidates Report", icon: "cash-coin" },
  { key: "IIE", label: "IIE Candidate Intern", icon: "mortarboard-fill" },
];

export default function Reports() {
  const [activeSegment, setActiveSegment] = useState("REGULAR");
  const [filters, setFilters] = useState({
    search: "",
    branch: "",
    payment_method: "",
    start_date: "",
    end_date: "",
  });
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [downloading, setDownloading] = useState("");

  async function loadReport(currentFilters, seg = activeSegment) {
    setError("");
    setData(null);
    const params = { segment: seg };
    Object.entries(currentFilters).forEach(([k, v]) => {
      if (seg === "IIE" && k === "payment_method") return;
      const cleaned = typeof v === "string" ? v.trim() : v;
      if (cleaned) params[k] = cleaned;
    });
    try {
      const res = await api.get("/admin/reports/consolidated/", { params });
      setData(res.data);
    } catch (e) {
      setError(await errorText(e));
    }
  }

  useEffect(() => {
    loadReport(filters, activeSegment);
  }, []);

  function updateFilter(key, val) {
    const next = { ...filters, [key]: val };
    setFilters(next);
    loadReport(next, activeSegment);
  }

  function handleSegmentSwitch(segKey) {
    setActiveSegment(segKey);
    const nextFilters = segKey === "IIE" ? { ...filters, payment_method: "" } : filters;
    setFilters(nextFilters);
    loadReport(nextFilters, segKey);
  }

  async function handleDownload(format) {
    setDownloading(format);
    setError("");
    try {
      const params = { format, segment: activeSegment };
      Object.entries(filters).forEach(([k, v]) => {
        if (activeSegment === "IIE" && k === "payment_method") return;
        if (v) params[k] = v;
      });
      const res = await api.get("/admin/reports/consolidated/export/", {
        params,
        responseType: "blob",
      });
      const mime = format === "pdf" ? "application/pdf" : "text/csv;charset=utf-8;";
      const blob = new Blob([res.data], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const segSlug = activeSegment === "IIE" ? "IIE-Candidate-Intern-" : "";
      a.download = `Wingroo-${segSlug}Consolidated-Report-${new Date().toISOString().slice(0, 10)}.${format}`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setDownloading("");
    }
  }

  const s = data?.summary || {};

  return (
    <>
      <div className="d-flex justify-content-between align-items-end flex-wrap gap-3 mb-3">
        <div>
          <div className="eyebrow">ANALYTICS &amp; COLLECTIONS</div>
          <h1 className="mt-2 mb-1">Consolidated Report</h1>
          <p className="text-secondary mb-0">
            Total candidates, branch-wise collection summary, and downloadable CSV / PDF reports.
          </p>
        </div>
        <div className="d-flex gap-2 flex-wrap">
          <button
            type="button"
            className="btn btn-outline-primary d-inline-flex align-items-center gap-2"
            disabled={Boolean(downloading)}
            onClick={() => handleDownload("csv")}
          >
            <i className="bi bi-file-earmark-spreadsheet"></i>
            {downloading === "csv" ? "Exporting CSV…" : "Download CSV"}
          </button>
          <button
            type="button"
            className="btn btn-primary d-inline-flex align-items-center gap-2"
            disabled={Boolean(downloading)}
            onClick={() => handleDownload("pdf")}
          >
            <i className="bi bi-file-earmark-pdf-fill"></i>
            {downloading === "pdf" ? "Generating PDF…" : "Download PDF Report"}
          </button>
        </div>
      </div>

      {/* Segmented Tabs: Regular Candidates Report vs IIE Candidate Intern */}
      <div
        className="d-inline-flex flex-wrap gap-1 p-1 bg-light border rounded-3 mb-3 shadow-sm"
        role="tablist"
        aria-label="Report categories"
      >
        {REPORT_SEGMENTS.map((seg) => {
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
              onClick={() => handleSegmentSwitch(seg.key)}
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

      <section className="card p-4 mb-4">
        <form
          className="row g-3"
          onSubmit={(e) => {
            e.preventDefault();
            loadReport(filters, activeSegment);
          }}
        >
          <div className="col-md-3">
            <label className="form-label" htmlFor="rep-search">Candidate Name / Reg No</label>
            <input
              id="rep-search"
              className="form-control"
              placeholder="Enter candidate name, email or reg no"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            />
          </div>
          <div className="col-md-2">
            <label className="form-label" htmlFor="rep-branch">Branch</label>
            <select
              id="rep-branch"
              className="form-select"
              value={filters.branch}
              onChange={(e) => updateFilter("branch", e.target.value)}
            >
              <option value="">All Branches</option>
              {BRANCH_OPTIONS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
          </div>
          {activeSegment !== "IIE" && (
            <div className="col-md-2">
              <label className="form-label" htmlFor="rep-pm">Payment Method</label>
              <select
                id="rep-pm"
                className="form-select"
                value={filters.payment_method}
                onChange={(e) => updateFilter("payment_method", e.target.value)}
              >
                <option value="">All Methods</option>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
              </select>
            </div>
          )}
          <div className="col-md-2">
            <label className="form-label" htmlFor="rep-start">Start / From Date</label>
            <input
              id="rep-start"
              type="date"
              className="form-control"
              value={filters.start_date}
              onChange={(e) => updateFilter("start_date", e.target.value)}
            />
          </div>
          <div className="col-md-3">
            <label className="form-label" htmlFor="rep-end">End / To Date</label>
            <div className="d-flex gap-2">
              <input
                id="rep-end"
                type="date"
                className="form-control"
                value={filters.end_date}
                onChange={(e) => updateFilter("end_date", e.target.value)}
              />
              <button type="submit" className="btn btn-primary text-nowrap">
                Filter
              </button>
              <button
                type="button"
                className="btn btn-light"
                onClick={() => {
                  const reset = { search: "", branch: "", payment_method: "", start_date: "", end_date: "" };
                  setFilters(reset);
                  loadReport(reset, activeSegment);
                }}
              >
                Clear
              </button>
            </div>
          </div>
        </form>
      </section>

      <Notice message={error} />

      {!data && !error ? (
        <Loading />
      ) : (
        data && (
          <>
            <div className="row g-3 mb-4">
              {[
                ["Total Candidates", s.total_candidates ?? 0, "people", "text-primary"],
                ["Sent to Admin", s.sent_to_admin_count ?? 0, "send-check", "text-info-emphasis"],
                ["Approved Candidates", s.approved_count ?? 0, "check-circle", "text-success"],
                ["Cash Collected", `₹${Number(s.cash_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`, "cash-stack", "text-success"],
                ["UPI Collected", `₹${Number(s.upi_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`, "qr-code", "text-primary"],
                ["Total Collected", `₹${Number(s.total_amount_collected || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`, "currency-rupee", "text-dark"],
              ].map(([label, val, icon, cls]) => (
                <div className="col-sm-6 col-lg-4 col-xl-2" key={label}>
                  <section className="card stat-card h-100">
                    <i className={`bi bi-${icon} ${cls}`} />
                    <strong style={{ fontSize: "1.3rem" }}>{val}</strong>
                    <span>{label}</span>
                  </section>
                </div>
              ))}
            </div>

            <section className="card p-4 mb-4">
              <h2 className="h5 mb-3">Branch-Wise Consolidated Summary</h2>
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th>Branch</th>
                      <th className="text-end">Total Candidates</th>
                      <th className="text-end">Sent to Admin</th>
                      <th className="text-end">Approved</th>
                      <th className="text-end">Cash Count</th>
                      <th className="text-end">UPI Count</th>
                      <th className="text-end">Cash Amount (₹)</th>
                      <th className="text-end">UPI Amount (₹)</th>
                      <th className="text-end">Total Collected (₹)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.branch_wise.map((b) => (
                      <tr key={b.branch}>
                        <td>
                          <span className="badge bg-secondary-subtle text-dark border px-2 py-1">
                            {b.branch}
                          </span>
                        </td>
                        <td className="text-end">{b.total_candidates}</td>
                        <td className="text-end">{b.sent_to_admin_count}</td>
                        <td className="text-end">{b.approved_count}</td>
                        <td className="text-end">{b.cash_count}</td>
                        <td className="text-end">{b.upi_count}</td>
                        <td className="text-end">₹{Number(b.cash_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                        <td className="text-end">₹{Number(b.upi_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                        <td className="text-end fw-bold">₹{Number(b.total_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr className="table-light fw-bold">
                      <td>Grand Total</td>
                      <td className="text-end">{s.total_candidates ?? 0}</td>
                      <td className="text-end">{s.sent_to_admin_count ?? 0}</td>
                      <td className="text-end">{s.approved_count ?? 0}</td>
                      <td className="text-end">—</td>
                      <td className="text-end">—</td>
                      <td className="text-end">₹{Number(s.cash_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                      <td className="text-end">₹{Number(s.upi_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                      <td className="text-end text-primary">₹{Number(s.total_amount_collected || 0).toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
                    </tr>
                  </tfoot>
                </table>
              </div>
            </section>

            <section className="card p-4">
              <div className="d-flex justify-content-between align-items-center mb-3">
                <h2 className="h5 mb-0">Candidate-Wise Payment Records</h2>
                <span className="text-secondary small">{data.records.length} candidates</span>
              </div>
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th>Candidate</th>
                      <th>Branch</th>
                      <th>Date</th>
                      <th>Method</th>
                      <th className="text-end">Amount (₹)</th>
                      <th>Receipt No</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.records.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <strong>{r.full_name}</strong>
                          <small className="d-block text-secondary">{r.register_number}</small>
                        </td>
                        <td>{r.branch}</td>
                        <td>{dateLabel(r.start_date)}</td>
                        <td>{r.payment_method || "—"}</td>
                        <td className="text-end">
                          {r.payment_amount
                            ? r.payment_amount === "Not needed"
                              ? "Not needed"
                              : `₹${r.payment_amount}`
                            : "—"}
                        </td>
                        <td>{r.receipt_number || "—"}</td>
                        <td><Status value={r.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!data.records.length && (
                  <p className="text-center py-4 text-secondary">No candidate records match the selected filters.</p>
                )}
              </div>
            </section>
          </>
        )
      )}
    </>
  );
}
