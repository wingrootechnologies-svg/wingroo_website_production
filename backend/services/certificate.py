from datetime import date, datetime, timezone
from pathlib import Path
from flask import current_app
from models import db, Internship, Certificate, CertificateSequence
from .pdf import snapshot_data, render_certificate_pdf


def _render_and_store_certificate_pdf(cert, data, issue_date):
    """Render certificate PDF bytes, write to local media folder, and sync to S3."""
    verification_url = f"{current_app.config['FRONTEND_BASE_URL']}/verify/{cert.verification_token}"
    pdf_bytes = render_certificate_pdf(data, issue_date, cert.certificate_id, verification_url)

    media_folder = Path(current_app.config["MEDIA_FOLDER"])
    cert_folder = media_folder / "certificates"
    cert_folder.mkdir(parents=True, exist_ok=True)

    pdf_filename = f"{cert.certificate_id}.pdf"
    file_path = cert_folder / pdf_filename
    with open(file_path, "wb") as f:
        f.write(pdf_bytes)

    try:
        from services.storage import upload_to_s3
        upload_to_s3(pdf_bytes, f"certificates/{pdf_filename}", content_type="application/pdf")
    except Exception as e:
        print(f"Warning: S3 sync for certificate {pdf_filename} skipped: {e}")

    cert.pdf_file = f"certificates/{pdf_filename}"


def generate_certificate(internship_id):
    """
    Generate certificate for an internship:
    - Verifies internship is completed with valid end date
    - Increments CertificateSequence for current year
    - Formats certificate_id 'INT-YYYY-XXXXX'
    - Creates Certificate entry and generates PDF file
    - Sets internship status to 'CERTIFICATE_ISSUED'
    """
    internship = Internship.query.get(internship_id)
    if not internship:
        raise ValueError("Internship not found.")

    if internship.certificate:
        raise ValueError("Certificate has already been generated.")

    if not internship.end_date:
        raise ValueError("Please set the internship end date before generating the certificate.")

    if internship.status != "COMPLETED":
        internship.status = "COMPLETED"
        internship.completed_at = datetime.now(timezone.utc)

    data = snapshot_data(internship)
    today = date.today()

    try:
        sequence = CertificateSequence.query.filter_by(year=today.year).with_for_update().first()
    except Exception:
        sequence = CertificateSequence.query.filter_by(year=today.year).first()
    if not sequence:
        sequence = CertificateSequence(year=today.year, value=0)
        db.session.add(sequence)
        db.session.flush()

    sequence.value += 1
    cert_id = f"INT-{today.year}-{sequence.value:05d}"

    cert = Certificate(
        internship=internship,
        certificate_id=cert_id,
        issue_date=today,
        snapshot=data,
        status="VALID",
    )
    db.session.add(cert)
    db.session.flush()

    _render_and_store_certificate_pdf(cert, data, today)
    internship.status = "CERTIFICATE_ISSUED"

    db.session.commit()
    return cert


def regenerate_certificate(internship_id):
    """
    Regenerate an already-issued certificate with latest student/internship details:
    - Refreshes snapshot from current student profile & internship fields
    - Updates issue_date, generated_at, status='VALID', and overwrites PDF locally & on S3
    - Keeps internship status at 'CERTIFICATE_ISSUED'
    """
    internship = Internship.query.get(internship_id)
    if not internship:
        raise ValueError("Internship not found.")

    cert = internship.certificate
    if not cert:
        raise ValueError("Certificate has not been issued yet.")

    if not internship.end_date:
        snap_end_raw = (cert.snapshot or {}).get("end_date")
        if snap_end_raw:
            try:
                parsed_snap_end = date.fromisoformat(str(snap_end_raw).split("T")[0])
                if not internship.start_date or parsed_snap_end > internship.start_date:
                    internship.end_date = parsed_snap_end
            except ValueError:
                pass
    if not internship.end_date:
        raise ValueError("Please set the internship end date before regenerating the certificate.")

    data = snapshot_data(internship)
    today = date.today()
    cert.issue_date = today
    cert.snapshot = data
    cert.status = "VALID"
    cert.revoked_at = None
    cert.generated_at = datetime.now(timezone.utc)

    _render_and_store_certificate_pdf(cert, data, today)
    internship.status = "CERTIFICATE_ISSUED"
    if not internship.completed_at:
        internship.completed_at = datetime.now(timezone.utc)

    db.session.commit()
    return cert
