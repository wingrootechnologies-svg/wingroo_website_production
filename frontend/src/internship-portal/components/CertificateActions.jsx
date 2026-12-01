import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { downloadCertificate, errorText, pdfBlob } from "../services/api";
import { Notice } from "./Common";
export default function CertificateActions({ cert }) {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState("");

  async function action(view) {
    setBusy(true);
    setError("");
    try {
      if (view) {
        const blob = await pdfBlob(`/certificates/${cert.id}/download/?view=1`);
        const fileUrl = URL.createObjectURL(blob);
        window.open(fileUrl, "_blank", "noopener,noreferrer");
      } else {
        await downloadCertificate(cert);
        setMessage("Download started.");
      }
    } catch (e) {
      setError(await errorText(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="d-flex flex-wrap gap-2">
        <button
          className="btn btn-outline-primary"
          disabled={busy || cert.status === "REVOKED"}
          onClick={() => action(true)}
        >
          {busy ? "Opening…" : "View certificate ↗"}
        </button>
        <button
          className="btn btn-primary"
          disabled={busy || cert.status === "REVOKED"}
          onClick={() => action(false)}
        >
          Download certificate
        </button>
        <Link className="btn btn-light" to={cert.verification_url}>
          Verify certificate
        </Link>
      </div>
      <div className="mt-2">
        <Notice message={error} />
        <Notice message={message} type="success" />
      </div>
    </>
  );
}
