import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api, errorText } from "../../services/api";
import { Loading, Notice } from "../../components/Common";

export default function CounsellerDashboard() {
  const [data, setData] = useState(null),
    [error, setError] = useState("");
  const location = useLocation();
  const prefix = location.pathname.startsWith("/internship") ? "/internship" : "";

  useEffect(() => {
    api
      .get("/counseller/dashboard/")
      .then((r) => setData(r.data))
      .catch(async (e) => setError(await errorText(e)));
  }, []);

  if (error) return <Notice message={error} />;
  if (!data) return <Loading />;

  return (
    <>
      <div className="eyebrow">OVERVIEW</div>
      <h1 className="mt-2">Counseller dashboard</h1>
      <p className="text-secondary">
        Record candidate payment details and send candidates to Admin for approval.
      </p>
      <div className="row g-3 my-4">
        {Object.entries(data.counts).map(([label, count], i) => (
          <div className="col-sm-6 col-xl-3" key={label}>
            <section className="card stat-card">
              <i
                className={`bi bi-${["people", "hourglass-split", "send-check", "check-circle"][i] || "people"}`}
              />
              <strong>{count}</strong>
              <span>{label}</span>
            </section>
          </div>
        ))}
      </div>
      <section className="card p-4">
        <div className="d-flex justify-content-between mb-3">
          <h2 className="h5">Recent candidates</h2>
          <Link to={`${prefix}/counseller/candidates`}>View all</Link>
        </div>
        {data.recent_students.length ? (
          data.recent_students.map((s) => (
            <div className="activity-row" key={s.id}>
              <div>
                <Link to={`${prefix}/counseller/candidates?search=${encodeURIComponent(s.email || s.full_name)}`}>
                  {s.full_name}
                </Link>
                <small>
                  {s.project_name} · {s.college_name}
                </small>
              </div>
              {s.sent_to_admin ? (
                <span className="badge text-bg-success d-inline-flex align-items-center gap-1">
                  <i className="bi bi-check-circle-fill"></i> Sent to Admin
                </span>
              ) : (
                <span className="badge text-bg-warning text-dark d-inline-flex align-items-center gap-1">
                  <i className="bi bi-clock-history"></i> Pending Send
                </span>
              )}
            </div>
          ))
        ) : (
          <p className="text-secondary">New registrations will appear here.</p>
        )}
      </section>
    </>
  );
}
