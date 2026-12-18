from datetime import date
from flask import Blueprint, jsonify, g, request, current_app, make_response
from models import db, User, StudentProfile, Internship
from services.auth import student_required, student_data, certificate_data
from services.storage import save_base64_file

student_bp = Blueprint("student", __name__)


@student_bp.route("/api/student/profile/", methods=["GET", "PUT", "PATCH"])
@student_bp.route("/api/student/profile", methods=["GET", "PUT", "PATCH"])
@student_required
def profile():
    host_url = request.host_url.rstrip("/")
    user = g.current_user

    if request.method in ["PUT", "PATCH"]:
        data = request.get_json() or {}
        media_folder = current_app.config["MEDIA_FOLDER"]

        # 1. Update User basic info
        if "full_name" in data and data["full_name"]:
            user.full_name = str(data["full_name"]).strip()

        if "password" in data and data["password"]:
            if len(data["password"]) >= 6:
                user.set_password(data["password"])

        # 2. Update StudentProfile
        profile = user.profile
        if not profile:
            profile = StudentProfile(user=user)
            db.session.add(profile)

        for field in ["candidate_type", "gender", "mobile_number", "college_name", "department", "course", "register_number", "branch", "reporting_time", "internship_mode"]:
            if field in data and data[field] is not None:
                cleaned = str(data[field]).strip()
                if field == "register_number" and not cleaned:
                    continue
                setattr(profile, field, cleaned)

        if "college_id_card" in data and data["college_id_card"]:
            if str(data["college_id_card"]).startswith("data:"):
                saved = save_base64_file(data["college_id_card"], media_folder, "college_ids", "id_doc")
                if saved:
                    profile.college_id_card = saved
            elif data["college_id_card"] is None:
                profile.college_id_card = None

        if "selfie_photo" in data and data["selfie_photo"]:
            if str(data["selfie_photo"]).startswith("data:"):
                saved = save_base64_file(data["selfie_photo"], media_folder, "selfies", "selfie")
                if saved:
                    profile.selfie_photo = saved
            elif data["selfie_photo"] is None:
                profile.selfie_photo = None

        # 3. Update Internship
        internship = user.internship
        if not internship:
            internship = Internship(student=user, start_date=date.today())
            db.session.add(internship)

        if "project_name" in data and data["project_name"]:
            internship.project_name = str(data["project_name"]).strip()

        if "branch" in data and data["branch"]:
            internship.branch = str(data["branch"]).strip()

        if "reporting_time" in data and data["reporting_time"]:
            internship.reporting_time = str(data["reporting_time"]).strip()

        if "internship_mode" in data and data["internship_mode"]:
            internship.internship_mode = str(data["internship_mode"]).strip()

        if "duration" in data and data["duration"]:
            profile.duration = str(data["duration"]).strip()
            internship.duration = str(data["duration"]).strip()

        if "start_date" in data and data["start_date"]:
            try:
                internship.start_date = date.fromisoformat(str(data["start_date"]).split("T")[0])
                if internship.end_date and internship.start_date and internship.end_date <= internship.start_date:
                    internship.end_date = None
            except Exception:
                pass

        try:
            db.session.commit()
            try:
                from services.google_sheets import sync_student_registration_to_sheet
                sync_student_registration_to_sheet(user, host_url)
            except Exception as sheet_err:
                print(f"[Google Sheet Hook Notice] {sheet_err}")
        except Exception as e:
            db.session.rollback()
            return jsonify({"detail": f"Failed to save profile: {str(e)}"}), 500

    return jsonify(student_data(user, host_url))


@student_bp.route("/api/student/internship/", methods=["GET"])
@student_bp.route("/api/student/internship", methods=["GET"])
@student_required
def internship():
    host_url = request.host_url.rstrip("/")
    return jsonify(student_data(g.current_user, host_url))


@student_bp.route("/api/student/certificate/", methods=["GET"])
@student_bp.route("/api/student/certificate", methods=["GET"])
@student_required
def my_certificate():
    cert = getattr(g.current_user.internship, "certificate", None)
    return jsonify(certificate_data(cert))


@student_bp.route("/api/student/appointment-letter/", methods=["GET"])
@student_bp.route("/api/student/appointment-letter", methods=["GET"])
@student_required
def appointment_letter():
    user = g.current_user
    internship = user.internship
    if not internship or internship.status not in ["APPROVED", "IN_PROGRESS", "COMPLETED", "CERTIFICATE_ISSUED"]:
        return jsonify({
            "detail": "Appointment letter is not available yet. It will become available once your registration is approved by the admin.",
            "status": internship.status if internship else "REGISTERED",
            "approved": False,
        }), 403

    profile = user.profile
    duration = getattr(internship, "duration", None) or getattr(profile, "duration", None) or "15 Days Internship Program"

    candidate_data = {
        "name": user.full_name,
        "email": user.email,
        "register_number": getattr(profile, "register_number", "") if profile else "",
        "project_name": internship.project_name or "Artificial Intelligence and Machine Learning",
        "internship_mode": getattr(internship, "internship_mode", None) or getattr(profile, "internship_mode", "Offline"),
        "duration": duration,
        "branch": getattr(internship, "branch", None) or getattr(profile, "branch", "100ft"),
        "reporting_time": getattr(internship, "reporting_time", None) or getattr(profile, "reporting_time", "11:00 AM"),
        "start_date": internship.start_date,
        "issue_date": getattr(internship, "updated_at", None) or internship.start_date or date.today(),
    }

    try:
        from services.appointment_letter import render_appointment_letter_pdf
        pdf_bytes = render_appointment_letter_pdf(candidate_data)

        from services.filename_utils import build_wingroo_pdf_filename
        filename = build_wingroo_pdf_filename("Appointment-Letter", user.full_name)
        response = make_response(pdf_bytes)
        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = f'inline; filename="{filename}"'
        return response
    except Exception as e:
        return jsonify({"detail": f"Failed to generate appointment letter PDF: {str(e)}"}), 500


@student_bp.route("/api/student/receipt/", methods=["GET"])
@student_bp.route("/api/student/receipt", methods=["GET"])
@student_required
def my_receipt():
    user = g.current_user
    internship = user.internship
    if not internship or internship.status not in ["APPROVED", "IN_PROGRESS", "COMPLETED", "CERTIFICATE_ISSUED"]:
        return jsonify({
            "detail": "Payment receipt is not available yet. It will unlock once your registration is approved by Admin."
        }), 403
    if not getattr(internship, "sent_to_admin", False) and not getattr(internship, "receipt_number", None):
        return jsonify({"detail": "No payment receipt has been issued for this internship yet."}), 404
    if not getattr(internship, "receipt_number", None):
        from datetime import datetime, timezone
        internship.receipt_number = f"WR-RCP-{date.today().year}-{internship.id:04d}"
        internship.receipt_generated_at = internship.sent_to_admin_at or datetime.now(timezone.utc)
        db.session.commit()

    from services.receipt_pdf import render_internship_receipt_pdf
    from services.filename_utils import build_wingroo_pdf_filename

    pdf_bytes = render_internship_receipt_pdf(internship)
    fname = build_wingroo_pdf_filename("Payment-Receipt", user.full_name)
    response = make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f'inline; filename="{fname}"'
    response.headers["Cache-Control"] = "no-store"
    return response

