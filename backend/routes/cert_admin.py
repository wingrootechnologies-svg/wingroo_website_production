import csv
import io
from datetime import date, datetime, timezone
from flask import Blueprint, request, jsonify, make_response, current_app, g
from models import db, User, StudentProfile, Internship, Certificate, WebsiteLeadTracking
from services.auth import admin_required, counseller_required, student_data, certificate_data, ensure_student_records
from services.pdf import snapshot_data, render_certificate_pdf
from services.certificate import generate_certificate, regenerate_certificate
from services.storage import save_base64_file

cert_admin_bp = Blueprint("cert_admin", __name__)


@cert_admin_bp.route("/api/admin/dashboard/", methods=["GET"])
@cert_admin_bp.route("/api/admin/dashboard", methods=["GET"])
@admin_required
def dashboard():
    host_url = request.host_url.rstrip("/")
    students_query = User.query.filter_by(role="STUDENT").order_by(User.created_at.desc())
    recent_students = [student_data(u, host_url) for u in students_query.limit(5).all()]

    certs_query = Certificate.query.order_by(Certificate.created_at.desc())
    recent_certs = [certificate_data(c) for c in certs_query.limit(5).all()]

    counts = {
        "Total students": User.query.filter_by(role="STUDENT").count(),
        "Active internships": Internship.query.filter(
            Internship.status.in_(["IN_PROGRESS", "APPROVED"])
        ).count(),
        "Completed internships": Internship.query.filter(
            Internship.status.in_(["COMPLETED", "CERTIFICATE_ISSUED"])
        ).count(),
        "Certificates issued": Certificate.query.count(),
    }
    return jsonify({
        "counts": counts,
        "recent_students": recent_students,
        "recent_certificates": recent_certs,
    })


def _counseller_enforced_branch():
    u = getattr(g, "current_user", None)
    if u and getattr(u, "role", None) == "COUNSELLER":
        b = (getattr(u, "branch", None) or "").strip()
        if b and b.upper() != "ALL":
            return b
    return None


def _candidate_branch(user):
    p = getattr(user, "profile", None)
    i = getattr(user, "internship", None)
    return (getattr(p, "branch", None) or getattr(i, "branch", None) or "100ft").strip() or "100ft"


def _branch_filter_clause(branch_str):
    b_low = branch_str.strip().lower()
    conds = [
        db.func.lower(StudentProfile.branch) == b_low,
        db.func.lower(Internship.branch) == b_low,
    ]
    if b_low == "100ft":
        conds.extend([
            StudentProfile.branch.is_(None),
            StudentProfile.branch == "",
            Internship.branch.is_(None),
            Internship.branch == "",
        ])
    return db.or_(*conds)


def _candidate_status_priority_expr():
    status_norm = db.func.upper(db.func.trim(db.func.coalesce(Internship.status, "REGISTERED")))
    return db.case(
        (status_norm.in_(["REGISTERED", "PENDING_APPROVAL", "PENDING"]), 1),
        (status_norm.in_(["IN_PROGRESS", "APPROVED"]), 2),
        (status_norm.in_(["CERTIFICATE_ISSUED", "COMPLETED"]), 3),
        else_=4,
    )


def _is_iie_payment_expr():
    pm_norm = db.func.lower(db.func.trim(db.func.coalesce(Internship.payment_method, "")))
    return pm_norm == "iie candidate intern"


def _apply_candidate_segment_filter(query, segment):
    seg = (segment or "").strip().upper()
    if seg in ("IIE", "IIE_CANDIDATE_INTERN"):
        return query.filter(_is_iie_payment_expr())
    if seg in ("REGULAR", "PAID", "NON_IIE"):
        return query.filter(~_is_iie_payment_expr())
    return query


def _parse_iso_date(raw):
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw).strip().split("T")[0])
    except ValueError:
        return None


def _students_list_payload(host_url, enforced_branch=None):
    # Auto-initialize any student lacking profile or internship
    unlinked = User.query.filter_by(role="STUDENT").filter(
        db.or_(~User.profile.has(), ~User.internship.has())
    ).all()
    for u in unlinked:
        ensure_student_records(u)

    query = User.query.filter_by(role="STUDENT").join(StudentProfile, User.profile).join(Internship, User.internship)

    search = request.args.get("search", "").strip()
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            db.or_(
                User.full_name.ilike(search_term),
                User.email.ilike(search_term),
                StudentProfile.register_number.ilike(search_term),
            )
        )

    status_filter = (request.args.get("status") or "").strip().upper()
    if status_filter == "REGISTERED":
        query = query.filter(Internship.status.in_(["REGISTERED", "PENDING_APPROVAL", "PENDING"]))
    elif status_filter in ("IN_PROGRESS", "APPOINTMENT_ISSUED"):
        query = query.filter(Internship.status.in_(["IN_PROGRESS", "APPROVED", "COMPLETED"]))
    elif status_filter:
        query = query.filter(Internship.status == status_filter)

    cand_type = request.args.get("candidate_type")
    if cand_type:
        query = query.filter(StudentProfile.candidate_type == cand_type)

    project_filter = request.args.get("project_name", "").strip()
    if project_filter:
        query = query.filter(Internship.project_name.ilike(f"%{project_filter}%"))

    branch_filter = enforced_branch or request.args.get("branch", "").strip()
    if branch_filter:
        query = query.filter(_branch_filter_clause(branch_filter))

    duration_filter = request.args.get("duration", "").strip()
    if duration_filter:
        query = query.filter(
            db.or_(
                StudentProfile.duration.ilike(f"%{duration_filter}%"),
                Internship.duration.ilike(f"%{duration_filter}%"),
            )
        )

    start_d = _parse_iso_date(request.args.get("start_date", ""))
    end_d = _parse_iso_date(request.args.get("end_date", ""))
    if start_d and end_d:
        low, high = (start_d, end_d) if start_d <= end_d else (end_d, start_d)
        query = query.filter(Internship.start_date >= low, Internship.start_date <= high)
    elif start_d:
        query = query.filter(Internship.start_date == start_d)
    elif end_d:
        query = query.filter(
            db.or_(Internship.end_date == end_d, Internship.start_date == end_d)
        )

    total_base = User.query.filter_by(role="STUDENT").join(StudentProfile, User.profile).join(Internship, User.internship)
    if enforced_branch:
        total_base = total_base.filter(_branch_filter_clause(enforced_branch))
    total_candidates = total_base.count()
    iie_candidates = total_base.filter(_is_iie_payment_expr()).count()
    regular_candidates = max(0, total_candidates - iie_candidates)

    segment_filter = (request.args.get("segment") or "").strip().upper()
    query = _apply_candidate_segment_filter(query, segment_filter)
    total_count = query.count()

    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    page_size = 20

    priority_order = _candidate_status_priority_expr()
    users = (
        query.order_by(priority_order.asc(), User.created_at.desc(), User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    results = [student_data(u, host_url) for u in users]

    return {
        "count": total_count,
        "total_candidates": total_candidates,
        "segment_counts": {
            "REGULAR": regular_candidates,
            "IIE": iie_candidates,
            "ALL": total_candidates,
        },
        "page": page,
        "results": results,
    }


@cert_admin_bp.route("/api/admin/students/", methods=["GET"])
@cert_admin_bp.route("/api/admin/students", methods=["GET"])
@cert_admin_bp.route("/api/admin/internships/", methods=["GET"])
@cert_admin_bp.route("/api/admin/internships", methods=["GET"])
@admin_required
def students():
    return jsonify(_students_list_payload(request.host_url.rstrip("/")))


@cert_admin_bp.route("/api/admin/students/<int:pk>/", methods=["GET", "PUT", "DELETE"])
@cert_admin_bp.route("/api/admin/students/<int:pk>", methods=["GET", "PUT", "DELETE"])
@admin_required
def student_detail(pk):
    host_url = request.host_url.rstrip("/")
    user = User.query.filter_by(id=pk, role="STUDENT").first()
    if not user:
        return jsonify({"detail": "Student not found."}), 404

    if request.method == "DELETE":
        try:
            if user.internship:
                if user.internship.certificate:
                    db.session.delete(user.internship.certificate)
                db.session.delete(user.internship)
            if user.profile:
                db.session.delete(user.profile)
            db.session.delete(user)
            db.session.commit()
            return jsonify({"success": True, "message": f"Candidate #{pk} successfully deleted."}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"detail": f"Failed to delete candidate: {str(e)}"}), 500

    ensure_student_records(user)

    if request.method == "PUT":
        data = request.get_json() or {}
        media_folder = current_app.config["MEDIA_FOLDER"]

        if "full_name" in data and data["full_name"]:
            user.full_name = data["full_name"].strip()
        if "email" in data and data["email"]:
            user.email = data["email"].strip().lower()

        profile = user.profile
        if profile:
            for field in ["candidate_type", "gender", "mobile_number", "college_name", "department", "course", "register_number", "branch", "reporting_time", "internship_mode"]:
                if field in data and data[field] is not None:
                    setattr(profile, field, str(data[field]).strip())

            if "college_id_card" in data and data["college_id_card"]:
                saved = save_base64_file(data["college_id_card"], media_folder, "college_ids", "id_doc")
                if saved:
                    profile.college_id_card = saved
            if "selfie_photo" in data and data["selfie_photo"]:
                saved = save_base64_file(data["selfie_photo"], media_folder, "selfies", "selfie")
                if saved:
                    profile.selfie_photo = saved

        internship = user.internship
        if internship:
            if "project_name" in data and data["project_name"]:
                internship.project_name = data["project_name"].strip()
            if "branch" in data and data["branch"]:
                internship.branch = data["branch"].strip()
            if "reporting_time" in data and data["reporting_time"]:
                internship.reporting_time = data["reporting_time"].strip()
            if "internship_mode" in data and data["internship_mode"]:
                internship.internship_mode = data["internship_mode"].strip()
            if "duration" in data and data["duration"]:
                profile.duration = data["duration"].strip()
                internship.duration = data["duration"].strip()
            if "status" in data and data["status"]:
                internship.status = data["status"].strip()
            if "start_date" in data and data["start_date"]:
                try:
                    internship.start_date = date.fromisoformat(str(data["start_date"]).split("T")[0])
                except Exception:
                    pass
            if "end_date" in data:
                if data["end_date"]:
                    try:
                        internship.end_date = date.fromisoformat(str(data["end_date"]).split("T")[0])
                    except Exception:
                        pass
                else:
                    internship.end_date = None

            if internship.end_date and internship.start_date and internship.end_date <= internship.start_date:
                db.session.rollback()
                return jsonify({"detail": "End date must be after start date."}), 400

            # Sync certificate snapshot if already issued
            if internship.certificate:
                snap = dict(internship.certificate.snapshot or {})
                if "full_name" in data:
                    snap["student_name"] = data["full_name"]
                if "project_name" in data:
                    snap["project_name"] = data["project_name"]
                internship.certificate.snapshot = snap

        db.session.commit()

        try:
            from services.google_sheets import sync_student_registration_to_sheet
            sync_student_registration_to_sheet(user, host_url)
        except Exception as sheet_err:
            print(f"[Google Sheet Hook Notice] {sheet_err}")

    return jsonify(student_data(user, host_url))


def resolve_target_internship(pk):
    """
    Safely resolves the target Internship model.
    If called via a '/students/<pk>' route, pk is the User/Student ID.
    If called via an '/internships/<pk>' route, pk is the Internship ID.
    """
    if "/students/" in request.path:
        internship = Internship.query.filter_by(student_id=pk).first()
        if not internship:
            user = User.query.filter_by(id=pk, role="STUDENT").first()
            if user:
                ensure_student_records(user)
                internship = user.internship
        if not internship:
            internship = Internship.query.get(pk)
        return internship
    else:
        internship = Internship.query.get(pk)
        if not internship:
            internship = Internship.query.filter_by(student_id=pk).first()
        return internship


@cert_admin_bp.route("/api/admin/internships/<int:pk>/status/", methods=["PATCH"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/status/", methods=["PATCH"])
@admin_required
def update_status(pk):
    host_url = request.host_url.rstrip("/")
    internship = resolve_target_internship(pk)
    if not internship:
        return jsonify({"detail": "Internship not found."}), 404

    data = request.get_json() or {}
    target = data.get("status")
    allowed_statuses = ["REGISTERED", "PENDING_APPROVAL", "APPROVED", "REJECTED", "IN_PROGRESS", "COMPLETED"]
    if target not in allowed_statuses:
        return jsonify({"detail": "Invalid status target."}), 400

    prev_status = internship.status
    if target in ["APPROVED", "IN_PROGRESS"] and prev_status in ["REGISTERED", "PENDING_APPROVAL", "PENDING", "REJECTED"]:
        if not getattr(internship, "sent_to_admin", False):
            return jsonify({
                "detail": "Candidate approval is locked until Counseller enters payment details and sends to Admin."
            }), 403
    internship.status = target
    if target == "COMPLETED":
        internship.completed_at = datetime.now(timezone.utc)
    db.session.commit()

    # If transitioning to APPROVED or IN_PROGRESS from REGISTERED/REJECTED, send appointment letter
    if target in ["APPROVED", "IN_PROGRESS"] and prev_status in ["REGISTERED", "PENDING_APPROVAL", "REJECTED"]:
        try:
            from services.email_service import async_send_appointment_letter
            user = internship.student
            profile = user.profile
            password = getattr(profile, "initial_password", None) or "(Your registered password)"
            async_send_appointment_letter({
                "name": user.full_name,
                "email": user.email,
                "password": password,
                "register_number": getattr(profile, "register_number", "") if profile else "",
                "project_name": internship.project_name or "Artificial Intelligence and Machine Learning",
                "branch": getattr(profile, "branch", None) or getattr(internship, "branch", "100ft"),
                "start_date": internship.start_date,
                "reporting_time": getattr(internship, "reporting_time", None) or getattr(profile, "reporting_time", "11:00 AM"),
                "internship_mode": getattr(internship, "internship_mode", None) or getattr(profile, "internship_mode", "Offline"),
                "duration": getattr(internship, "duration", None) or getattr(profile, "duration", None) or "15 Days Internship Program",
            })
        except Exception as mail_err:
            print(f"[Approval Email Error] {mail_err}")

    return jsonify(student_data(internship.student, host_url))


@cert_admin_bp.route("/api/admin/internships/<int:pk>/approve/", methods=["POST"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/approve/", methods=["POST"])
@admin_required
def approve_candidate(pk):
    host_url = request.host_url.rstrip("/")
    internship = resolve_target_internship(pk)
    if not internship:
        return jsonify({"detail": "Candidate or Internship not found."}), 404

    if not getattr(internship, "sent_to_admin", False) and internship.status in ["REGISTERED", "PENDING_APPROVAL", "PENDING", "REJECTED"]:
        return jsonify({
            "detail": "Candidate approval is locked until Counseller enters payment details and sends to Admin."
        }), 403

    user = internship.student
    profile = user.profile
    internship.status = "IN_PROGRESS"
    db.session.commit()

    # Trigger official appointment letter email
    try:
        from services.email_service import async_send_appointment_letter
        password = getattr(profile, "initial_password", None) or "(Your registered password)"
        async_send_appointment_letter({
            "name": user.full_name,
            "email": user.email,
            "password": password,
            "register_number": getattr(profile, "register_number", "") if profile else "",
            "project_name": internship.project_name or "Artificial Intelligence and Machine Learning",
            "branch": getattr(profile, "branch", None) or getattr(internship, "branch", "100ft"),
            "start_date": internship.start_date,
            "reporting_time": getattr(internship, "reporting_time", None) or getattr(profile, "reporting_time", "11:00 AM"),
            "internship_mode": getattr(internship, "internship_mode", None) or getattr(profile, "internship_mode", "Offline"),
            "duration": getattr(internship, "duration", None) or getattr(profile, "duration", None) or "15 Days Internship Program",
        })
    except Exception as mail_err:
        print(f"[Approve Hook Error] {mail_err}")

    return jsonify({
        "success": True,
        "message": f"Candidate {user.full_name} has been approved! Official appointment letter sent to {user.email}.",
        "student": student_data(user, host_url)
    })


@cert_admin_bp.route("/api/admin/internships/<int:pk>/reject/", methods=["POST"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/reject/", methods=["POST"])
@admin_required
def reject_candidate(pk):
    host_url = request.host_url.rstrip("/")
    internship = resolve_target_internship(pk)
    if not internship:
        return jsonify({"detail": "Candidate or Internship not found."}), 404

    user = internship.student
    internship.status = "REJECTED"
    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Candidate {user.full_name} registration has been rejected. No email sent.",
        "student": student_data(user, host_url)
    })


@cert_admin_bp.route("/api/admin/internships/<int:pk>/resend-letter/", methods=["POST"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/resend-letter/", methods=["POST"])
@admin_required
def resend_letter(pk):
    host_url = request.host_url.rstrip("/")
    internship = resolve_target_internship(pk)
    if not internship:
        return jsonify({"detail": "Candidate or Internship not found."}), 404

    user = internship.student
    profile = user.profile

    try:
        from services.email_service import async_send_appointment_letter
        password = getattr(profile, "initial_password", None) or "(Your registered password)"
        async_send_appointment_letter({
            "name": user.full_name,
            "email": user.email,
            "password": password,
            "register_number": getattr(profile, "register_number", "") if profile else "",
            "project_name": internship.project_name or "Artificial Intelligence and Machine Learning",
            "branch": getattr(profile, "branch", None) or getattr(internship, "branch", "100ft"),
            "start_date": internship.start_date,
            "reporting_time": getattr(internship, "reporting_time", None) or getattr(profile, "reporting_time", "11:00 AM"),
            "internship_mode": getattr(internship, "internship_mode", None) or getattr(profile, "internship_mode", "Offline"),
            "duration": getattr(internship, "duration", None) or getattr(profile, "duration", None) or "15 Days Internship Program",
        })
        return jsonify({
            "success": True,
            "message": f"Appointment letter has been resent to {user.email}.",
            "student": student_data(user, host_url)
        })
    except Exception as mail_err:
        return jsonify({"detail": f"Failed to send email: {str(mail_err)}"}), 500


@cert_admin_bp.route("/api/admin/internships/<int:pk>/end-date/", methods=["PATCH", "POST"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/end-date/", methods=["PATCH", "POST"])
@admin_required
def set_end_date(pk):
    host_url = request.host_url.rstrip("/")
    internship = resolve_target_internship(pk)
    if not internship:
        return jsonify({"detail": "Internship not found."}), 404

    data = request.get_json() or {}
    end_date_str = data.get("end_date")
    if not end_date_str:
        return jsonify({"end_date": "End date is required."}), 400

    try:
        d = date.fromisoformat(end_date_str)
    except ValueError:
        return jsonify({"end_date": "Invalid date format (YYYY-MM-DD)."}), 400

    if internship.start_date and d <= internship.start_date:
        return jsonify({"end_date": "End date must be after start date."}), 400

    internship.end_date = d
    db.session.commit()
    return jsonify(student_data(internship.student, host_url))


@cert_admin_bp.route("/api/admin/certificates/", methods=["GET"])
@cert_admin_bp.route("/api/admin/certificates", methods=["GET"])
@admin_required
def certificates():
    query = (
        Certificate.query
        .outerjoin(Internship, Certificate.internship_id == Internship.id)
        .outerjoin(User, Internship.student_id == User.id)
        .outerjoin(StudentProfile, User.id == StudentProfile.user_id)
    )
    search = request.args.get("search", "").strip()
    if search:
        term = f"%{search}%"
        query = query.filter(
            db.or_(
                Certificate.certificate_id.ilike(term),
                User.full_name.ilike(term),
                User.email.ilike(term),
                StudentProfile.register_number.ilike(term),
                Internship.project_name.ilike(term),
            )
        )

    status_filter = (request.args.get("status") or "").strip().upper()
    if status_filter:
        query = query.filter(Certificate.status == status_filter)

    branch_filter = (request.args.get("branch") or "").strip()
    if branch_filter:
        query = query.filter(_branch_filter_clause(branch_filter))

    start_d = _parse_iso_date(request.args.get("start_date", ""))
    end_d = _parse_iso_date(request.args.get("end_date", ""))
    if start_d and end_d:
        low, high = (start_d, end_d) if start_d <= end_d else (end_d, start_d)
        query = query.filter(Certificate.issue_date >= low, Certificate.issue_date <= high)
    elif start_d:
        query = query.filter(Certificate.issue_date == start_d)
    elif end_d:
        query = query.filter(Certificate.issue_date == end_d)

    total = query.count()
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    page_size = 20

    certs = query.order_by(Certificate.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return jsonify({
        "count": total,
        "page": page,
        "results": [certificate_data(c) for c in certs],
    })


@cert_admin_bp.route("/api/admin/certificates/preview/<int:pk>/", methods=["GET"])
@admin_required
def preview(pk):
    internship = Internship.query.get(pk)
    if not internship:
        return jsonify({"detail": "Internship not found."}), 404

    data = snapshot_data(internship)
    pdf_bytes = render_certificate_pdf(data, date.today(), certificate_id="PREVIEW")

    from services.filename_utils import build_wingroo_pdf_filename
    preview_filename = build_wingroo_pdf_filename("Certificate-Preview", data.get("student_name") or "Candidate")

    response = make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f'inline; filename="{preview_filename}"'
    response.headers["Cache-Control"] = "no-store"
    return response


@cert_admin_bp.route("/api/admin/certificates/generate/<int:pk>/", methods=["POST"])
@admin_required
def issue(pk):
    try:
        cert = generate_certificate(pk)
        return jsonify(certificate_data(cert)), 201
    except ValueError as e:
        return jsonify({"detail": str(e)}), 400
    except Exception as e:
        return jsonify({"detail": f"Generation failed: {str(e)}"}), 500


@cert_admin_bp.route("/api/admin/certificates/regenerate/<int:pk>/", methods=["POST"])
@cert_admin_bp.route("/api/admin/certificates/regenerate/<int:pk>", methods=["POST"])
@admin_required
def regenerate(pk):
    host_url = request.host_url.rstrip("/")
    internship = Internship.query.get(pk) or resolve_target_internship(pk)
    if not internship:
        return jsonify({"detail": "Internship not found."}), 404
    try:
        cert = regenerate_certificate(internship.id)
        return jsonify({
            "success": True,
            "message": f"Certificate {cert.certificate_id} regenerated successfully!",
            "certificate": certificate_data(cert),
            "student": student_data(internship.student, host_url),
        }), 200
    except ValueError as e:
        return jsonify({"detail": str(e)}), 400
    except Exception as e:
        return jsonify({"detail": f"Regeneration failed: {str(e)}"}), 500


def _load_or_render_certificate_pdf_bytes(cert):
    """Load existing certificate PDF from disk/S3, or re-render if missing."""
    import os
    media_folder = current_app.config.get("MEDIA_FOLDER", "uploads")
    if cert.pdf_file:
        pdf_path = os.path.join(media_folder, cert.pdf_file)
        if not os.path.isfile(pdf_path):
            try:
                from services.storage import download_from_s3
                download_from_s3(cert.pdf_file, pdf_path)
            except Exception:
                pass
        if os.path.isfile(pdf_path):
            with open(pdf_path, "rb") as f:
                return f.read()

    snap = cert.snapshot or snapshot_data(cert.internship)
    verify_url = f"{current_app.config['FRONTEND_BASE_URL']}/verify/{cert.verification_token}"
    return render_certificate_pdf(snap, cert.issue_date or date.today(), cert.certificate_id, verify_url)


@cert_admin_bp.route("/api/admin/students/<int:pk>/resend-certificate/", methods=["POST"])
@cert_admin_bp.route("/api/admin/internships/<int:pk>/resend-certificate/", methods=["POST"])
@cert_admin_bp.route("/api/admin/certificates/<int:pk>/resend/", methods=["POST"])
@cert_admin_bp.route("/api/admin/certificates/<int:pk>/resend", methods=["POST"])
@admin_required
def resend_certificate(pk):
    host_url = request.host_url.rstrip("/")
    cert = None
    if "/certificates/" in request.path:
        cert = Certificate.query.get(pk)
    if not cert:
        internship = resolve_target_internship(pk)
        cert = internship.certificate if internship else None
    else:
        internship = cert.internship

    if not cert or not internship or not internship.student:
        return jsonify({"detail": "Issued certificate not found for this candidate."}), 404

    user = internship.student
    if not user.email or "@" not in user.email:
        return jsonify({"detail": "Candidate does not have a valid email address."}), 400

    try:
        from services.filename_utils import build_wingroo_pdf_filename
        from services.email_service import async_send_certificate_email
        pdf_bytes = _load_or_render_certificate_pdf_bytes(cert)
        fname = build_wingroo_pdf_filename("Certificate", user.full_name)
        verify_url = f"{current_app.config['FRONTEND_BASE_URL']}/internship/verify/{cert.verification_token}"
        async_send_certificate_email({
            "student_name": user.full_name,
            "email": user.email,
            "certificate_id": cert.certificate_id,
            "project_name": (cert.snapshot or {}).get("project_name") or internship.project_name or "",
            "issue_date": cert.issue_date.isoformat() if cert.issue_date else "",
            "verification_url": verify_url,
            "pdf_bytes": pdf_bytes,
            "pdf_filename": fname,
        })
        return jsonify({
            "success": True,
            "message": f"Certificate ({cert.certificate_id}) has been resent to {user.email}.",
            "student": student_data(user, host_url),
            "certificate": certificate_data(cert),
        }), 200
    except Exception as mail_err:
        return jsonify({"detail": f"Failed to resend certificate email: {str(mail_err)}"}), 500


@cert_admin_bp.route("/api/admin/certificates/<int:pk>/revoke/", methods=["PATCH"])
@admin_required
def revoke(pk):
    cert = Certificate.query.get(pk)
    if not cert:
        return jsonify({"detail": "Certificate not found."}), 404

    if cert.status != "REVOKED":
        cert.status = "REVOKED"
        cert.revoked_at = datetime.now(timezone.utc)
        db.session.commit()
    return jsonify(certificate_data(cert))


@cert_admin_bp.route("/api/admin/certificates/<int:pk>/", methods=["GET", "PUT", "DELETE"])
@cert_admin_bp.route("/api/admin/certificates/<int:pk>", methods=["GET", "PUT", "DELETE"])
@admin_required
def certificate_detail(pk):
    cert = Certificate.query.get(pk)
    if not cert:
        return jsonify({"detail": "Certificate not found."}), 404

    if request.method == "DELETE":
        try:
            if cert.internship:
                if cert.internship.status == "CERTIFICATE_ISSUED":
                    cert.internship.status = "COMPLETED"
            db.session.delete(cert)
            db.session.commit()
            return jsonify({"success": True, "message": f"Certificate #{pk} successfully deleted from registry."}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"detail": f"Failed to delete certificate: {str(e)}"}), 500

    if request.method == "PUT":
        data = request.get_json() or {}
        if "certificate_id" in data and data["certificate_id"]:
            cid = str(data["certificate_id"]).strip()
            existing = Certificate.query.filter(Certificate.certificate_id == cid, Certificate.id != pk).first()
            if existing:
                return jsonify({"detail": f"Certificate ID '{cid}' is already in use by another certificate."}), 400
            cert.certificate_id = cid

        if "issue_date" in data and data["issue_date"]:
            try:
                cert.issue_date = date.fromisoformat(str(data["issue_date"]).split("T")[0])
            except Exception:
                pass

        if "status" in data and data["status"]:
            new_st = str(data["status"]).strip().upper()
            if new_st in ["VALID", "REVOKED"]:
                cert.status = new_st
                if new_st == "REVOKED" and not cert.revoked_at:
                    cert.revoked_at = datetime.now(timezone.utc)
                elif new_st == "VALID":
                    cert.revoked_at = None

        # Update snapshot student_name and project_name
        snap = dict(cert.snapshot or {})
        if "student_name" in data and data["student_name"]:
            snap["student_name"] = str(data["student_name"]).strip()
        if "project_name" in data and data["project_name"]:
            snap["project_name"] = str(data["project_name"]).strip()
        cert.snapshot = snap

        db.session.commit()

    return jsonify(certificate_data(cert))


@cert_admin_bp.route("/api/admin/students/<int:pk>/appointment-letter/", methods=["GET"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/appointment-letter", methods=["GET"])
@cert_admin_bp.route("/api/admin/internships/<int:pk>/appointment-letter/", methods=["GET"])
@cert_admin_bp.route("/api/admin/internships/<int:pk>/appointment-letter", methods=["GET"])
@admin_required
def admin_appointment_letter(pk):
    internship = resolve_target_internship(pk)
    if not internship or not internship.student:
        return jsonify({"detail": "Candidate or internship not found."}), 404

    user = internship.student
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
        appt_filename = build_wingroo_pdf_filename("Appointment-Letter", user.full_name)
        response = make_response(pdf_bytes)
        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = f'inline; filename="{appt_filename}"'
        return response
    except Exception as e:
        return jsonify({"detail": f"Failed to generate appointment letter PDF: {str(e)}"}), 500


# =====================================================================
# COUNSELLER PORTAL ROUTES (Dashboard, Candidates, Payment & Send)
# =====================================================================

def _validate_counseller_payment(payment_method, payment_amount, require_both=False):
    pm = (str(payment_method).strip() if payment_method is not None else "")
    if pm:
        pm_norm = {
            "cash": "Cash",
            "upi": "UPI",
            "iie candidate intern": "IIE Candidate Intern",
        }.get(pm.lower())
        if not pm_norm:
            return None, None, "Payment method must be Cash, UPI, or IIE Candidate Intern."
    else:
        pm_norm = None

    if pm_norm == "IIE Candidate Intern":
        return pm_norm, "Not needed", None

    amt_raw = (str(payment_amount).strip() if payment_amount is not None else "")
    if amt_raw.lower() == "not needed":
        amt_raw = ""
    amt_val = None
    if amt_raw:
        try:
            num = float(amt_raw)
            if num <= 0:
                return None, None, "Amount must be greater than 0."
            amt_val = str(int(num)) if num.is_integer() else f"{num:.2f}"
        except ValueError:
            return None, None, "Please enter a valid numeric amount."

    if require_both and (not pm_norm or not amt_val):
        return None, None, "Please select Payment Method (Cash, UPI, or IIE Candidate Intern) and enter a valid Amount before sending to Admin."

    return pm_norm, amt_val, None


@cert_admin_bp.route("/api/counseller/dashboard/", methods=["GET"])
@cert_admin_bp.route("/api/counseller/dashboard", methods=["GET"])
@counseller_required
def counseller_dashboard():
    host_url = request.host_url.rstrip("/")
    enforced_branch = _counseller_enforced_branch()

    students_query = User.query.filter_by(role="STUDENT").join(StudentProfile, User.profile).join(Internship, User.internship)
    internships_query = Internship.query.join(User, Internship.student_id == User.id).outerjoin(StudentProfile, User.id == StudentProfile.user_id)

    if enforced_branch:
        branch_cond = _branch_filter_clause(enforced_branch)
        students_query = students_query.filter(branch_cond)
        internships_query = internships_query.filter(branch_cond)

    recent_students = [student_data(u, host_url) for u in students_query.order_by(User.created_at.desc()).limit(5).all()]

    counts = {
        "Total candidates": students_query.count(),
        "Pending send to admin": internships_query.filter(
            db.or_(Internship.sent_to_admin == False, Internship.sent_to_admin.is_(None))
        ).count(),
        "Sent to admin": internships_query.filter(Internship.sent_to_admin == True).count(),
        "Approved candidates": internships_query.filter(
            Internship.status.in_(["APPROVED", "IN_PROGRESS", "COMPLETED", "CERTIFICATE_ISSUED"])
        ).count(),
    }
    return jsonify({
        "counts": counts,
        "recent_students": recent_students,
        "assigned_branch": enforced_branch or "ALL",
    })


def _apply_optional_counseller_fields(user, data):
    for field in ("phone", "dob", "gender", "designation", "qualification", "joining_date", "address"):
        if field in data:
            val = (str(data[field]).strip() if data[field] is not None else "") or None
            setattr(user, field, val)


@cert_admin_bp.route("/api/counseller/profile/", methods=["GET", "PUT"])
@counseller_required
def counseller_self_profile():
    user = g.current_user
    if request.method == "PUT":
        data = request.get_json() or {}
        if data.get("full_name"):
            user.full_name = str(data["full_name"]).strip()
        _apply_optional_counseller_fields(user, data)
        if data.get("password"):
            new_pw = str(data["password"]).strip()
            if len(new_pw) < 3:
                return jsonify({"detail": "Password must be at least 3 characters."}), 400
            user.set_password(new_pw)
        db.session.commit()
    return jsonify({
        **_counseller_dict(user),
        "role": user.role,
    })


@cert_admin_bp.route("/api/counseller/students/", methods=["GET"])
@cert_admin_bp.route("/api/counseller/students", methods=["GET"])
@counseller_required
def counseller_students():
    enforced_branch = _counseller_enforced_branch()
    payload = _students_list_payload(request.host_url.rstrip("/"), enforced_branch=enforced_branch)
    payload["assigned_branch"] = enforced_branch or "ALL"
    return jsonify(payload)


def _parse_counseller_end_date(raw_date, start_date_obj):
    if raw_date is None or str(raw_date).strip() == "":
        return None, None
    try:
        parsed = date.fromisoformat(str(raw_date).strip().split("T")[0])
    except ValueError:
        return None, "Invalid End Date format. Use YYYY-MM-DD."
    if start_date_obj and parsed <= start_date_obj:
        return None, "End Date must be after Start Date."
    return parsed, None


@cert_admin_bp.route("/api/counseller/students/<int:pk>/payment/", methods=["PATCH", "POST"])
@counseller_required
def counseller_save_payment(pk):
    host_url = request.host_url.rstrip("/")
    user = User.query.filter_by(id=pk, role="STUDENT").first()
    if not user:
        return jsonify({"detail": "Candidate not found."}), 404
    ensure_student_records(user)
    enforced_branch = _counseller_enforced_branch()
    if enforced_branch and _candidate_branch(user).lower() != enforced_branch.lower():
        return jsonify({"detail": f"Access denied: candidate belongs to {_candidate_branch(user)}, not your branch ({enforced_branch})."}), 403
    internship = user.internship

    data = request.get_json() or {}
    pm_input = data["payment_method"] if "payment_method" in data else internship.payment_method
    amt_input = data["payment_amount"] if "payment_amount" in data else internship.payment_amount

    pm_norm, amt_val, err = _validate_counseller_payment(pm_input, amt_input, require_both=False)
    if err:
        return jsonify({"detail": err}), 400

    if "end_date" in data:
        end_d, end_err = _parse_counseller_end_date(data.get("end_date"), internship.start_date)
        if end_err:
            return jsonify({"detail": end_err}), 400
        internship.end_date = end_d

    if "payment_method" in data:
        internship.payment_method = pm_norm
        if pm_norm == "IIE Candidate Intern":
            internship.payment_amount = "Not needed"
        elif "payment_amount" not in data and (internship.payment_amount or "").strip().lower() == "not needed":
            internship.payment_amount = None
    if "payment_amount" in data or pm_norm == "IIE Candidate Intern":
        internship.payment_amount = amt_val
    db.session.commit()

    return jsonify({
        "success": True,
        "message": f"Details saved for {user.full_name}.",
        "student": student_data(user, host_url),
    })


@cert_admin_bp.route("/api/counseller/students/<int:pk>/send-to-admin/", methods=["POST"])
@counseller_required
def counseller_send_to_admin(pk):
    host_url = request.host_url.rstrip("/")
    user = User.query.filter_by(id=pk, role="STUDENT").first()
    if not user:
        return jsonify({"detail": "Candidate not found."}), 404
    ensure_student_records(user)
    enforced_branch = _counseller_enforced_branch()
    if enforced_branch and _candidate_branch(user).lower() != enforced_branch.lower():
        return jsonify({"detail": f"Access denied: candidate belongs to {_candidate_branch(user)}, not your branch ({enforced_branch})."}), 403
    internship = user.internship

    data = request.get_json(silent=True) or {}
    pm_input = data.get("payment_method") if data.get("payment_method") is not None else internship.payment_method
    amt_input = data.get("payment_amount") if data.get("payment_amount") is not None else internship.payment_amount

    pm_norm, amt_val, err = _validate_counseller_payment(pm_input, amt_input, require_both=True)
    if err:
        return jsonify({"detail": err}), 400

    if "end_date" in data:
        end_d, end_err = _parse_counseller_end_date(data.get("end_date"), internship.start_date)
        if end_err:
            return jsonify({"detail": end_err}), 400
        if end_d is not None:
            internship.end_date = end_d

    was_sent = bool(internship.sent_to_admin)
    now_utc = datetime.now(timezone.utc)
    internship.payment_method = pm_norm
    internship.payment_amount = amt_val
    internship.sent_to_admin = True
    internship.sent_to_admin_at = internship.sent_to_admin_at or now_utc
    internship.counseller_name = getattr(g.current_user, "full_name", None) or getattr(g.current_user, "email", "Wingroo Counseller")
    if not internship.receipt_number:
        internship.receipt_number = f"WR-RCP-{date.today().year}-{internship.id:04d}"
    internship.receipt_generated_at = internship.receipt_generated_at or now_utc
    db.session.commit()

    extra_end = f" End Date ({internship.end_date.isoformat()}) updated for Admin certificate generation." if internship.end_date else ""
    msg = (
        f"Updated details sent to Admin for {user.full_name}.{extra_end}"
        if was_sent
        else f"{user.full_name} sent to Admin & Receipt {internship.receipt_number} generated!{extra_end}"
    )
    return jsonify({
        "success": True,
        "message": msg,
        "student": student_data(user, host_url),
    })


# =====================================================================
# ADMIN: COUNSELLOR MANAGEMENT, PAYMENT RECEIPTS & CONSOLIDATED REPORTS
# =====================================================================

def _counseller_dict(u):
    return {
        "id": u.id,
        "full_name": u.full_name,
        "email": u.email,
        "contact_email": getattr(u, "contact_email", None) or (u.email if "@" in (u.email or "") else ""),
        "phone": getattr(u, "phone", None) or "",
        "branch": getattr(u, "branch", None) or "ALL",
        "dob": getattr(u, "dob", None) or "",
        "gender": getattr(u, "gender", None) or "",
        "designation": getattr(u, "designation", None) or "",
        "qualification": getattr(u, "qualification", None) or "",
        "joining_date": getattr(u, "joining_date", None) or "",
        "address": getattr(u, "address", None) or "",
        "is_active": bool(u.is_active),
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


@cert_admin_bp.route("/api/admin/counsellors/", methods=["GET", "POST"])
@cert_admin_bp.route("/api/admin/counsellors", methods=["GET", "POST"])
@admin_required
def admin_counsellors():
    if request.method == "GET":
        rows = User.query.filter_by(role="COUNSELLER").order_by(User.created_at.desc()).all()
        return jsonify({"results": [_counseller_dict(u) for u in rows]})

    data = request.get_json() or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or data.get("username") or "").strip().lower()
    contact_email = (data.get("contact_email") or "").strip().lower() or (email if "@" in email else "")
    password = (data.get("password") or "").strip()
    branch = (data.get("branch") or "").strip()
    phone = (data.get("phone") or "").strip() or None

    if not full_name:
        return jsonify({"detail": "Counsellor full name is required."}), 400
    if not email:
        return jsonify({"detail": "Username is required."}), 400
    if not contact_email or "@" not in contact_email:
        return jsonify({"detail": "A valid counsellor Email address is required to send credentials."}), 400
    if not password or len(password) < 3:
        return jsonify({"detail": "Password (at least 3 characters) is required."}), 400
    if not branch:
        return jsonify({"detail": "Branch is required for counsellor."}), 400

    existing = User.query.filter(db.func.lower(User.email) == email).first()
    if existing:
        return jsonify({"detail": "An account with this username/email already exists."}), 400

    user = User(
        full_name=full_name,
        email=email,
        contact_email=contact_email,
        branch=branch,
        role="COUNSELLER",
        is_staff=True,
        is_active=True,
    )
    _apply_optional_counseller_fields(user, data)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    email_queued = False
    try:
        from services.email_service import async_send_counseller_credentials
        async_send_counseller_credentials({
            "full_name": full_name,
            "username": email,
            "email": contact_email,
            "contact_email": contact_email,
            "password": password,
            "branch": branch,
            "phone": phone,
        })
        email_queued = True
    except Exception as mail_err:
        print(f"[Counseller Email Notice] {mail_err}")

    return jsonify({
        "success": True,
        "message": f"Counseller {full_name} ({branch}) created successfully." + (f" Credentials sent to {contact_email}." if email_queued else ""),
        "counseller": _counseller_dict(user),
    }), 201


@cert_admin_bp.route("/api/admin/counsellors/<int:pk>/", methods=["PUT", "PATCH", "DELETE"])
@admin_required
def admin_counsellor_detail(pk):
    user = User.query.filter_by(id=pk, role="COUNSELLER").first()
    if not user:
        return jsonify({"detail": "Counseller not found."}), 404

    if request.method == "DELETE":
        db.session.delete(user)
        db.session.commit()
        return jsonify({"success": True, "message": f"Counseller {user.full_name} deleted."})

    data = request.get_json() or {}
    if data.get("full_name"):
        user.full_name = str(data["full_name"]).strip()
    if data.get("email"):
        new_email = str(data["email"]).strip().lower()
        conflict = User.query.filter(db.func.lower(User.email) == new_email, User.id != user.id).first()
        if conflict:
            return jsonify({"detail": "Another user already uses this username/email."}), 400
        user.email = new_email
    if "contact_email" in data:
        ce = (str(data["contact_email"] or "").strip().lower())
        if ce and "@" not in ce:
            return jsonify({"detail": "Please enter a valid Email address."}), 400
        user.contact_email = ce or (user.email if "@" in user.email else None)
    _apply_optional_counseller_fields(user, data)
    if data.get("branch"):
        user.branch = str(data["branch"]).strip()
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
    new_pwd = (data.get("password") or "").strip()
    if new_pwd:
        if len(new_pwd) < 3:
            return jsonify({"detail": "Password must be at least 3 characters."}), 400
        user.set_password(new_pwd)

    db.session.commit()

    mail_target = getattr(user, "contact_email", None) or (user.email if "@" in (user.email or "") else "")
    if (new_pwd or data.get("resend_email")) and mail_target and "@" in mail_target:
        try:
            from services.email_service import async_send_counseller_credentials
            async_send_counseller_credentials({
                "full_name": user.full_name,
                "username": user.email,
                "email": mail_target,
                "contact_email": mail_target,
                "password": new_pwd or "(Your existing password)",
                "branch": getattr(user, "branch", None) or "ALL",
                "phone": getattr(user, "phone", None),
            })
        except Exception as mail_err:
            print(f"[Counseller Update Email Notice] {mail_err}")

    return jsonify({
        "success": True,
        "message": f"Counseller {user.full_name} updated.",
        "counseller": _counseller_dict(user),
    })


@cert_admin_bp.route("/api/admin/students/<int:pk>/receipt/", methods=["GET"])
@cert_admin_bp.route("/api/admin/students/<int:pk>/receipt", methods=["GET"])
@admin_required
def admin_student_receipt(pk):
    internship = resolve_target_internship(pk)
    if not internship or not internship.student:
        return jsonify({"detail": "Candidate or internship not found."}), 404
    if not getattr(internship, "sent_to_admin", False):
        return jsonify({"detail": "Receipt has not been generated yet. Counseller must send candidate to Admin first."}), 404
    if not getattr(internship, "receipt_number", None):
        internship.receipt_number = f"WR-RCP-{date.today().year}-{internship.id:04d}"
        internship.receipt_generated_at = internship.sent_to_admin_at or datetime.now(timezone.utc)
        db.session.commit()

    user = internship.student
    from services.receipt_pdf import render_internship_receipt_pdf
    from services.filename_utils import build_wingroo_pdf_filename

    pdf_bytes = render_internship_receipt_pdf(internship)
    fname = build_wingroo_pdf_filename("Payment-Receipt", user.full_name)
    response = make_response(pdf_bytes)
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = f'inline; filename="{fname}"'
    response.headers["Cache-Control"] = "no-store"
    return response


@cert_admin_bp.route("/api/admin/students/<int:pk>/resend-receipt/", methods=["POST"])
@cert_admin_bp.route("/api/admin/internships/<int:pk>/resend-receipt/", methods=["POST"])
@admin_required
def resend_receipt(pk):
    host_url = request.host_url.rstrip("/")
    internship = resolve_target_internship(pk)
    if not internship or not internship.student:
        return jsonify({"detail": "Candidate or internship not found."}), 404
    if not getattr(internship, "sent_to_admin", False) and not getattr(internship, "receipt_number", None):
        return jsonify({"detail": "Payment receipt has not been generated yet. Counseller must send candidate to Admin first."}), 404

    if not getattr(internship, "receipt_number", None):
        internship.receipt_number = f"WR-RCP-{date.today().year}-{internship.id:04d}"
        internship.receipt_generated_at = internship.sent_to_admin_at or datetime.now(timezone.utc)
        db.session.commit()

    user = internship.student
    if not user.email or "@" not in user.email:
        return jsonify({"detail": "Candidate does not have a valid email address."}), 400

    try:
        from services.receipt_pdf import render_internship_receipt_pdf
        from services.filename_utils import build_wingroo_pdf_filename
        from services.email_service import async_send_payment_receipt_email

        pdf_bytes = render_internship_receipt_pdf(internship)
        fname = build_wingroo_pdf_filename("Payment-Receipt", user.full_name)
        profile = user.profile
        async_send_payment_receipt_email({
            "name": user.full_name,
            "email": user.email,
            "receipt_number": internship.receipt_number,
            "branch": getattr(profile, "branch", None) or getattr(internship, "branch", "100ft"),
            "payment_method": getattr(internship, "payment_method", None) or "Recorded",
            "payment_amount": getattr(internship, "payment_amount", None) or "0",
            "pdf_bytes": pdf_bytes,
            "pdf_filename": fname,
        })
        return jsonify({
            "success": True,
            "message": f"Payment receipt ({internship.receipt_number}) has been resent to {user.email}.",
            "student": student_data(user, host_url),
        }), 200
    except Exception as mail_err:
        return jsonify({"detail": f"Failed to resend receipt email: {str(mail_err)}"}), 500


def _build_consolidated_report_data():
    base_report_q = (
        User.query.filter_by(role="STUDENT")
        .join(StudentProfile, User.profile)
        .join(Internship, User.internship)
    )
    all_rep_count = base_report_q.count()
    iie_rep_count = base_report_q.filter(_is_iie_payment_expr()).count()
    regular_rep_count = max(0, all_rep_count - iie_rep_count)

    query = base_report_q

    search_filter = (request.args.get("search") or "").strip()
    if search_filter:
        term = f"%{search_filter}%"
        query = query.filter(
            db.or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                StudentProfile.register_number.ilike(term),
            )
        )

    branch_filter = (request.args.get("branch") or "").strip()
    if branch_filter:
        query = query.filter(
            db.or_(StudentProfile.branch == branch_filter, Internship.branch == branch_filter)
        )

    pm_filter = (request.args.get("payment_method") or "").strip()
    if pm_filter:
        query = query.filter(Internship.payment_method == pm_filter)

    start_d = _parse_iso_date(request.args.get("start_date", ""))
    end_d = _parse_iso_date(request.args.get("end_date", ""))
    if start_d and end_d:
        low, high = (start_d, end_d) if start_d <= end_d else (end_d, start_d)
        query = query.filter(Internship.start_date >= low, Internship.start_date <= high)
    elif start_d:
        query = query.filter(Internship.start_date == start_d)
    elif end_d:
        query = query.filter(db.or_(Internship.end_date == end_d, Internship.start_date == end_d))

    segment_filter = (request.args.get("segment") or "").strip().upper()
    query = _apply_candidate_segment_filter(query, segment_filter)

    users = query.order_by(_candidate_status_priority_expr().asc(), User.created_at.desc(), User.id.desc()).all()

    branch_map = {}
    records = []
    tot_sent = 0
    tot_approved = 0
    tot_paid_count = 0
    tot_cash = 0.0
    tot_upi = 0.0

    for u in users:
        p = u.profile
        i = u.internship
        br = (getattr(p, "branch", None) or getattr(i, "branch", None) or "100ft").strip() or "100ft"
        if br not in branch_map:
            branch_map[br] = {
                "branch": br,
                "total_candidates": 0,
                "sent_to_admin_count": 0,
                "approved_count": 0,
                "paid_candidates_count": 0,
                "cash_count": 0,
                "upi_count": 0,
                "cash_amount": 0.0,
                "upi_amount": 0.0,
                "total_amount": 0.0,
            }
        b_row = branch_map[br]
        b_row["total_candidates"] += 1

        is_sent = bool(getattr(i, "sent_to_admin", False))
        is_approved = (i.status in ["APPROVED", "IN_PROGRESS", "COMPLETED", "CERTIFICATE_ISSUED"]) if i else False
        pm = getattr(i, "payment_method", None) or ""
        raw_amt = str(getattr(i, "payment_amount", None) or "").replace(",", "").replace("₹", "").replace("Rs.", "").strip()
        try:
            amt = float(raw_amt) if raw_amt else 0.0
        except (TypeError, ValueError):
            amt = 0.0

        if is_sent:
            tot_sent += 1
            b_row["sent_to_admin_count"] += 1
        if is_approved:
            tot_approved += 1
            b_row["approved_count"] += 1
        if amt > 0:
            tot_paid_count += 1
            b_row["paid_candidates_count"] += 1
            if pm.lower() == "cash":
                tot_cash += amt
                b_row["cash_count"] += 1
                b_row["cash_amount"] += amt
            elif pm.lower() == "upi":
                tot_upi += amt
                b_row["upi_count"] += 1
                b_row["upi_amount"] += amt
            b_row["total_amount"] += amt

        records.append({
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "register_number": getattr(p, "register_number", "") if p else "",
            "branch": br,
            "project_name": i.project_name if i else "",
            "start_date": i.start_date.isoformat() if (i and i.start_date) else None,
            "status": i.status if i else "REGISTERED",
            "payment_method": pm or None,
            "payment_amount": getattr(i, "payment_amount", None),
            "sent_to_admin": is_sent,
            "receipt_number": getattr(i, "receipt_number", None),
        })

    for b_row in branch_map.values():
        b_row["cash_amount"] = round(b_row["cash_amount"], 2)
        b_row["upi_amount"] = round(b_row["upi_amount"], 2)
        b_row["total_amount"] = round(b_row["total_amount"], 2)

    branch_wise = sorted(branch_map.values(), key=lambda x: x["branch"].lower())
    summary = {
        "total_candidates": len(users),
        "sent_to_admin_count": tot_sent,
        "approved_count": tot_approved,
        "paid_candidates_count": tot_paid_count,
        "cash_amount": round(tot_cash, 2),
        "upi_amount": round(tot_upi, 2),
        "total_amount_collected": round(tot_cash + tot_upi, 2),
    }
    return {
        "summary": summary,
        "branch_wise": branch_wise,
        "records": records,
        "segment_counts": {
            "REGULAR": regular_rep_count,
            "IIE": iie_rep_count,
            "ALL": all_rep_count,
        },
    }


@cert_admin_bp.route("/api/admin/reports/consolidated/", methods=["GET"])
@cert_admin_bp.route("/api/admin/reports/consolidated", methods=["GET"])
@admin_required
def admin_consolidated_report():
    return jsonify(_build_consolidated_report_data())


@cert_admin_bp.route("/api/admin/reports/consolidated/export/", methods=["GET"])
@cert_admin_bp.route("/api/admin/reports/consolidated/export", methods=["GET"])
@admin_required
def admin_consolidated_report_export():
    report_data = _build_consolidated_report_data()
    fmt = (request.args.get("format") or "csv").strip().lower()
    today_str = date.today().isoformat()

    if fmt == "pdf":
        from services.receipt_pdf import render_consolidated_report_pdf
        parts = []
        seg_arg = (request.args.get("segment") or "").strip().upper()
        if seg_arg in ("IIE", "IIE_CANDIDATE_INTERN"):
            parts.append("Segment: IIE Candidate Intern")
        elif seg_arg in ("REGULAR", "PAID", "NON_IIE"):
            parts.append("Segment: Regular Candidates")
        if request.args.get("search"):
            parts.append(f"Search: {request.args.get('search')}")
        if request.args.get("branch"):
            parts.append(f"Branch: {request.args.get('branch')}")
        if request.args.get("payment_method"):
            parts.append(f"Method: {request.args.get('payment_method')}")
        if request.args.get("start_date"):
            parts.append(f"From: {request.args.get('start_date')}")
        if request.args.get("end_date"):
            parts.append(f"To: {request.args.get('end_date')}")
        scope_lbl = ", ".join(parts) if parts else "All Branches & All Dates"

        pdf_bytes = render_consolidated_report_pdf(report_data, filter_label=scope_lbl)
        response = make_response(pdf_bytes)
        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = f'attachment; filename="Wingroo-Consolidated-Report-{today_str}.pdf"'
        return response

    # CSV export
    output = io.StringIO()
    writer = csv.writer(output)
    s = report_data["summary"]
    writer.writerow(["WINGROO TECHNOLOGIES - CONSOLIDATED REPORT", today_str])
    writer.writerow([])
    writer.writerow(["OVERALL SUMMARY"])
    writer.writerow(["Total Candidates", "Sent to Admin", "Approved", "Paid Candidates", "Cash Collected (Rs.)", "UPI Collected (Rs.)", "Total Amount Collected (Rs.)"])
    writer.writerow([s["total_candidates"], s["sent_to_admin_count"], s["approved_count"], s["paid_candidates_count"], s["cash_amount"], s["upi_amount"], s["total_amount_collected"]])
    writer.writerow([])
    writer.writerow(["BRANCH-WISE REPORT"])
    writer.writerow(["Branch", "Total Candidates", "Sent to Admin", "Approved", "Paid Candidates", "Cash Count", "UPI Count", "Cash Amount (Rs.)", "UPI Amount (Rs.)", "Total Amount (Rs.)"])
    for b in report_data["branch_wise"]:
        writer.writerow([
            b["branch"], b["total_candidates"], b["sent_to_admin_count"], b["approved_count"],
            b["paid_candidates_count"], b["cash_count"], b["upi_count"],
            b["cash_amount"], b["upi_amount"], b["total_amount"],
        ])
    writer.writerow([])
    writer.writerow(["CANDIDATE PAYMENT DETAILS"])
    writer.writerow(["Candidate Name", "Register No", "Email", "Branch", "Project", "Start Date", "Status", "Payment Method", "Amount (Rs.)", "Receipt No"])
    for r in report_data["records"]:
        writer.writerow([
            r["full_name"], r["register_number"], r["email"], r["branch"],
            r["project_name"], r["start_date"] or "", r["status"],
            r["payment_method"] or "", r["payment_amount"] or "", r["receipt_number"] or "",
        ])

    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = f'attachment; filename="Wingroo-Consolidated-Report-{today_str}.csv"'
    return response


# =====================================================================
# COUNSELLER PORTAL: MAIN WEBSITE LEADS TRACKING
# =====================================================================

_LEAD_STATUS_MAP = {
    "new": "NEW",
    "under review": "NEW",
    "confirmed": "NEW",
    "waitlist": "NEW",
    "website registered": "NEW",
    "follow up": "FOLLOW_UP",
    "followup": "FOLLOW_UP",
    "follow_up": "FOLLOW_UP",
    "in discussion": "FOLLOW_UP",
    "proposal sent": "FOLLOW_UP",
    "in progress": "FOLLOW_UP",
    "not interested": "NOT_INTERESTED",
    "not_interested": "NOT_INTERESTED",
    "not_intersted": "NOT_INTERESTED",
    "cancelled": "NOT_INTERESTED",
    "converted": "CONVERTED",
    "completed": "CONVERTED",
    "attended": "CONVERTED",
}

_SOURCE_LABELS = {
    "JOB": "Job Application",
    "INTERNSHIP": "Internship Application",
    "CONTACT": "Contact Enquiry (Internship)",
    "CLIENT_ENQUIRY": "Project / Client Enquiry",
    "EVENT": "Event Registration",
    "WEBSITE_SIGNUP": "Website Portal Signup",
}

_TAB_SOURCES = {
    "JOB": {"JOB"},
    "INTERNSHIP": {"INTERNSHIP", "WEBSITE_SIGNUP"},
    "CONTACT": {"CONTACT"},
    "EVENT": {"EVENT"},
    "CLIENT_ENQUIRY": {"CLIENT_ENQUIRY"},
}


def _norm_lead_status(raw):
    val = (str(raw or "").strip().lower())
    return _LEAD_STATUS_MAP.get(val, "NEW")


def _lead_date_iso(raw_dt):
    s = str(raw_dt or "").strip()
    if not s:
        return None
    date_part = s.split("T")[0].split(" ")[0]
    return _parse_iso_date(date_part)


def _compute_branch_lead_analytics(rows):
    canonical = {"100ft": "100ft", "hopes": "Hopes", "kuniyamuthur": "Kuniyamuthur"}
    ordered_keys = ["100ft", "Hopes", "Kuniyamuthur"]
    buckets = {
        k: {"branch": k, "total": 0, "new_count": 0, "follow_up_count": 0, "not_interested_count": 0, "converted_count": 0}
        for k in ordered_keys
    }
    for l in rows:
        raw_b = (l.get("branch") or "100ft").strip() or "100ft"
        b_name = canonical.get(raw_b.lower(), raw_b)
        if b_name not in buckets:
            buckets[b_name] = {"branch": b_name, "total": 0, "new_count": 0, "follow_up_count": 0, "not_interested_count": 0, "converted_count": 0}
        st = l.get("status") or "NEW"
        buckets[b_name]["total"] += 1
        if st == "CONVERTED":
            buckets[b_name]["converted_count"] += 1
        elif st == "NOT_INTERESTED":
            buckets[b_name]["not_interested_count"] += 1
        elif st == "FOLLOW_UP":
            buckets[b_name]["follow_up_count"] += 1
        else:
            buckets[b_name]["new_count"] += 1

    analytics = []
    for k in [*ordered_keys, *[bk for bk in buckets.keys() if bk not in ordered_keys]]:
        b = buckets[k]
        tot = b["total"]
        def _pct(n):
            return round((n * 100.0) / tot, 1) if tot > 0 else 0.0
        analytics.append({
            **b,
            "new_pct": _pct(b["new_count"]),
            "follow_up_pct": _pct(b["follow_up_count"]),
            "not_interested_pct": _pct(b["not_interested_count"]),
            "converted_pct": _pct(b["converted_count"]),
        })
    return analytics


@cert_admin_bp.route("/api/counseller/leads/", methods=["GET"])
@cert_admin_bp.route("/api/counseller/leads", methods=["GET"])
@cert_admin_bp.route("/api/admin/leads/", methods=["GET"])
@cert_admin_bp.route("/api/admin/leads", methods=["GET"])
@counseller_required
def counseller_website_leads():
    from database import get_db_connection

    is_admin = getattr(getattr(g, "current_user", None), "role", "") == "ADMIN"
    enforced_branch = None if is_admin else _counseller_enforced_branch()
    can_edit_contact_branch = is_admin or (not enforced_branch) or (enforced_branch.strip().lower() == "100ft")

    track_map = {
        (t.source_type, int(t.source_id)): t
        for t in WebsiteLeadTracking.query.all()
    }

    leads = []
    conn, _ = get_db_connection()
    try:
        cur = conn.cursor()

        # 1. Job Applications (Careers / Join Our Team) -> Admin JOB tab only
        if is_admin:
            try:
                cur.execute("SELECT * FROM job_applications ORDER BY id DESC")
                for row in cur.fetchall():
                    r = dict(row)
                    sid = int(r["id"])
                    tr = track_map.get(("JOB", sid))
                    raw_st = tr.status if tr else _norm_lead_status(r.get("status"))
                    branch_val = (getattr(tr, "branch", None) if tr else None) or r.get("branch") or "100ft"
                    leads.append({
                        "key": f"JOB:{sid}",
                        "tab": "JOB",
                        "source_type": "JOB",
                        "source_label": _SOURCE_LABELS["JOB"],
                        "source_id": sid,
                        "reference_no": r.get("application_no") or f"JOB-{sid}",
                        "name": r.get("name") or "",
                        "email": r.get("email") or "",
                        "phone": r.get("phone") or "",
                        "branch": branch_val,
                        "college": r.get("experience_level") or "",
                        "topic": r.get("technologies") or "Job Application",
                        "message": r.get("message") or "",
                        "status": raw_st,
                        "followup_date": tr.followup_date if tr else "",
                        "notes": tr.notes if tr else (r.get("notes") or ""),
                        "updated_by": tr.updated_by if tr else "",
                        "updated_at": tr.updated_at.isoformat() if (tr and tr.updated_at) else None,
                        "created_at": str(r.get("created_at") or ""),
                    })
            except Exception:
                pass

        # 2. Internship applications from main website -> INTERNSHIP tab
        try:
            cur.execute("SELECT * FROM internship_applications ORDER BY id DESC")
            for row in cur.fetchall():
                r = dict(row)
                sid = int(r["id"])
                tr = track_map.get(("INTERNSHIP", sid))
                raw_st = tr.status if tr else _norm_lead_status(r.get("status"))
                branch_val = (getattr(tr, "branch", None) if tr else None) or r.get("branch") or "100ft"
                leads.append({
                    "key": f"INTERNSHIP:{sid}",
                    "tab": "INTERNSHIP",
                    "source_type": "INTERNSHIP",
                    "source_label": _SOURCE_LABELS["INTERNSHIP"],
                    "source_id": sid,
                    "reference_no": r.get("application_no") or f"INT-{sid}",
                    "name": r.get("name") or "",
                    "email": r.get("email") or "",
                    "phone": r.get("phone") or "",
                    "branch": branch_val,
                    "college": r.get("college") or "",
                    "topic": " · ".join(x for x in (r.get("internship_type"), r.get("technology"), r.get("course")) if x),
                    "message": r.get("message") or "",
                    "status": raw_st,
                    "followup_date": tr.followup_date if tr else "",
                    "notes": tr.notes if tr else (r.get("notes") or ""),
                    "updated_by": tr.updated_by if tr else "",
                    "updated_at": tr.updated_at.isoformat() if (tr and tr.updated_at) else None,
                    "created_at": str(r.get("created_at") or ""),
                })
        except Exception:
            pass

        # 3. Contacts table split cleanly:
        #    - Subject containing 'internship' -> CONTACT (Counseller + Admin Contact Enquiry tab)
        #    - Project / Client / other enquiries -> CLIENT_ENQUIRY (Admin Client Enquiry tab only)
        try:
            cur.execute("SELECT * FROM contacts ORDER BY id DESC")
            for row in cur.fetchall():
                r = dict(row)
                sid = int(r["id"])
                subj = (r.get("subject") or "").strip()
                is_internship_enquiry = "internship" in subj.lower()
                if not is_internship_enquiry and not is_admin:
                    continue
                src_type = "CONTACT" if is_internship_enquiry else "CLIENT_ENQUIRY"
                tr = track_map.get((src_type, sid)) or track_map.get(("CONTACT", sid))
                raw_st = tr.status if tr else _norm_lead_status(r.get("status"))
                branch_val = (getattr(tr, "branch", None) if tr else None) or r.get("branch") or "100ft"
                leads.append({
                    "key": f"{src_type}:{sid}",
                    "tab": src_type,
                    "source_type": src_type,
                    "source_label": _SOURCE_LABELS[src_type],
                    "source_id": sid,
                    "reference_no": f"PRJ-{sid}",
                    "name": r.get("name") or "",
                    "email": r.get("email") or "",
                    "phone": r.get("phone") or "",
                    "branch": branch_val,
                    "college": "",
                    "topic": subj or ("Internship Inquiry" if is_internship_enquiry else "Project Inquiry"),
                    "message": r.get("message") or "",
                    "status": raw_st,
                    "followup_date": tr.followup_date if tr else "",
                    "notes": tr.notes if tr else (r.get("notes") or ""),
                    "updated_by": tr.updated_by if tr else "",
                    "updated_at": tr.updated_at.isoformat() if (tr and tr.updated_at) else None,
                    "created_at": str(r.get("created_at") or ""),
                })
        except Exception:
            pass

        # 4. Event registrations -> EVENT tab
        try:
            cur.execute("SELECT * FROM event_registrations ORDER BY id DESC")
            for row in cur.fetchall():
                r = dict(row)
                sid = int(r["id"])
                tr = track_map.get(("EVENT", sid))
                raw_st = tr.status if tr else _norm_lead_status(r.get("status"))
                branch_val = (getattr(tr, "branch", None) if tr else None) or r.get("branch") or "100ft"
                leads.append({
                    "key": f"EVENT:{sid}",
                    "tab": "EVENT",
                    "source_type": "EVENT",
                    "source_label": _SOURCE_LABELS["EVENT"],
                    "source_id": sid,
                    "reference_no": r.get("registration_no") or f"EVT-{sid}",
                    "name": r.get("name") or "",
                    "email": r.get("email") or "",
                    "phone": r.get("phone") or "",
                    "branch": branch_val,
                    "college": r.get("college") or "",
                    "topic": r.get("event_title") or "Event Registration",
                    "message": r.get("notes") or "",
                    "status": raw_st,
                    "followup_date": tr.followup_date if tr else "",
                    "notes": tr.notes if tr else "",
                    "updated_by": tr.updated_by if tr else "",
                    "updated_at": tr.updated_at.isoformat() if (tr and tr.updated_at) else None,
                    "created_at": str(r.get("created_at") or ""),
                })
        except Exception:
            pass
    finally:
        conn.close()

    # 5. Main website portal signups (role == 'WEBSITE') -> INTERNSHIP tab
    web_users = User.query.filter_by(role="WEBSITE").order_by(User.created_at.desc()).all()
    for wu in web_users:
        tr = track_map.get(("WEBSITE_SIGNUP", wu.id))
        raw_st = tr.status if tr else "NEW"
        branch_val = (getattr(tr, "branch", None) if tr else None) or getattr(wu, "branch", None) or "100ft"
        leads.append({
            "key": f"WEBSITE_SIGNUP:{wu.id}",
            "tab": "INTERNSHIP",
            "source_type": "WEBSITE_SIGNUP",
            "source_label": _SOURCE_LABELS["WEBSITE_SIGNUP"],
            "source_id": wu.id,
            "reference_no": f"WEB-{wu.id}",
            "name": wu.full_name or "",
            "email": wu.email or "",
            "phone": getattr(wu, "phone", None) or "",
            "branch": branch_val,
            "college": "",
            "topic": "Website Portal Signup",
            "message": f"Branch: {branch_val}",
            "status": raw_st,
            "followup_date": tr.followup_date if tr else "",
            "notes": tr.notes if tr else "",
            "updated_by": tr.updated_by if tr else "",
            "updated_at": tr.updated_at.isoformat() if (tr and tr.updated_at) else None,
            "created_at": wu.created_at.isoformat() if wu.created_at else "",
        })

    # Scope non-admin Counsellers strictly to leads belonging to their assigned branch
    if enforced_branch:
        eb_low = enforced_branch.strip().lower()
        leads = [
            l for l in leads
            if (l.get("branch") or "100ft").strip().lower() == eb_low
        ]

    # Per-tab counts and overall counts before filters
    tab_counts = {
        "ALL": len(leads),
        "INTERNSHIP": sum(1 for l in leads if l["tab"] == "INTERNSHIP"),
        "CONTACT": sum(1 for l in leads if l["tab"] == "CONTACT"),
        "EVENT": sum(1 for l in leads if l["tab"] == "EVENT"),
    }
    if is_admin:
        tab_counts["JOB"] = sum(1 for l in leads if l["tab"] == "JOB")
        tab_counts["CLIENT_ENQUIRY"] = sum(1 for l in leads if l["tab"] == "CLIENT_ENQUIRY")

    tab_filter = (request.args.get("tab") or "").strip().upper()
    src_filter = (request.args.get("source_type") or "").strip().upper()
    st_filter = (request.args.get("status") or "").strip().upper()
    branch_filter = (request.args.get("branch") or "").strip()
    search_q = (request.args.get("search") or "").strip().lower()
    start_d = _parse_iso_date(request.args.get("start_date", ""))
    end_d = _parse_iso_date(request.args.get("end_date", ""))

    scoped = leads
    if tab_filter and tab_filter != "ALL":
        scoped = [l for l in scoped if l["tab"] == tab_filter]
    elif src_filter:
        allowed_src = _TAB_SOURCES.get(src_filter, {src_filter})
        scoped = [l for l in scoped if l["source_type"] in allowed_src]

    counts = {
        "total": len(scoped),
        "new": sum(1 for l in scoped if l["status"] == "NEW"),
        "follow_up": sum(1 for l in scoped if l["status"] == "FOLLOW_UP"),
        "not_interested": sum(1 for l in scoped if l["status"] == "NOT_INTERESTED"),
        "converted": sum(1 for l in scoped if l["status"] == "CONVERTED"),
    }

    filtered = scoped
    if st_filter:
        filtered = [l for l in filtered if l["status"] == st_filter]
    if branch_filter:
        bf_low = branch_filter.lower()
        filtered = [
            l for l in filtered
            if (l.get("branch") or "100ft").strip().lower() == bf_low
        ]
    if start_d and end_d:
        low_d, high_d = (start_d, end_d) if start_d <= end_d else (end_d, start_d)
        filtered = [
            l for l in filtered
            if (ld := _lead_date_iso(l.get("created_at"))) is not None and low_d <= ld <= high_d
        ]
    elif start_d:
        filtered = [
            l for l in filtered
            if _lead_date_iso(l.get("created_at")) == start_d
        ]
    elif end_d:
        filtered = [
            l for l in filtered
            if _lead_date_iso(l.get("created_at")) == end_d or _lead_date_iso(l.get("followup_date")) == end_d
        ]
    if search_q:
        filtered = [
            l for l in filtered
            if search_q in (l["name"] or "").lower()
            or search_q in (l["email"] or "").lower()
            or search_q in (l["phone"] or "").lower()
            or search_q in (l["topic"] or "").lower()
            or search_q in (l["reference_no"] or "").lower()
            or search_q in (l.get("notes") or "").lower()
            or search_q in (l.get("branch") or "").lower()
        ]

    lead_status_priority = {
        "NEW": 1,
        "FOLLOW_UP": 2,
        "CONVERTED": 3,
        "NOT_INTERESTED": 4,
    }
    filtered.sort(key=lambda x: (str(x.get("created_at") or ""), int(x.get("source_id") or 0)), reverse=True)
    filtered.sort(key=lambda x: lead_status_priority.get(str(x.get("status") or "").strip().upper(), 5))

    payload = {
        "is_admin": is_admin,
        "assigned_branch": enforced_branch or "ALL",
        "can_edit_contact_branch": can_edit_contact_branch,
        "tab_counts": tab_counts,
        "counts": counts,
        "count": len(filtered),
        "results": filtered,
    }
    if is_admin:
        payload["branch_analytics"] = _compute_branch_lead_analytics(filtered)
        payload["overall_branch_analytics"] = _compute_branch_lead_analytics(leads)

    return jsonify(payload)


@cert_admin_bp.route("/api/counseller/leads/<source_type>/<int:source_id>/", methods=["PUT", "PATCH"])
@cert_admin_bp.route("/api/counseller/leads/<source_type>/<int:source_id>", methods=["PUT", "PATCH"])
@cert_admin_bp.route("/api/admin/leads/<source_type>/<int:source_id>/", methods=["PUT", "PATCH"])
@cert_admin_bp.route("/api/admin/leads/<source_type>/<int:source_id>", methods=["PUT", "PATCH"])
@counseller_required
def counseller_update_website_lead(source_type, source_id):
    src = (source_type or "").strip().upper()
    if src not in _SOURCE_LABELS:
        return jsonify({"detail": "Invalid lead source type."}), 400
    is_admin = getattr(getattr(g, "current_user", None), "role", "") == "ADMIN"
    enforced_branch = None if is_admin else _counseller_enforced_branch()
    can_edit_contact_branch = is_admin or (not enforced_branch) or (enforced_branch.strip().lower() == "100ft")
    if src in ("CLIENT_ENQUIRY", "JOB") and not is_admin:
        return jsonify({"detail": f"{_SOURCE_LABELS[src]} leads can only be accessed and updated from Admin panel."}), 403

    data = request.get_json() or {}
    raw_status = (data.get("status") or "").strip()
    norm_status = _LEAD_STATUS_MAP.get(raw_status.lower())
    if not norm_status and raw_status.upper() in ("NEW", "FOLLOW_UP", "NOT_INTERESTED", "CONVERTED"):
        norm_status = raw_status.upper()
    if not norm_status:
        return jsonify({"detail": "Status must be Follow Up, Not Interested, Converted, or New."}), 400

    followup_date = (data.get("followup_date") or "").strip() or None
    notes = (data.get("notes") if data.get("notes") is not None else data.get("reason") or "").strip()

    if norm_status == "FOLLOW_UP":
        if not followup_date:
            return jsonify({"detail": "Please choose a Follow-up Date when status is Follow Up."}), 400
        try:
            date.fromisoformat(followup_date.split("T")[0])
        except ValueError:
            return jsonify({"detail": "Invalid Follow-up Date format. Use YYYY-MM-DD."}), 400
        if not notes:
            return jsonify({"detail": "Please enter suggestion notes for Follow Up."}), 400
    elif norm_status == "NOT_INTERESTED":
        followup_date = None
        if not notes:
            return jsonify({"detail": "Please enter a reason when status is Not Interested."}), 400
    elif norm_status == "CONVERTED":
        followup_date = None

    tr = WebsiteLeadTracking.query.filter_by(source_type=src, source_id=source_id).first()
    if not tr and src == "CLIENT_ENQUIRY":
        tr = WebsiteLeadTracking.query.filter_by(source_type="CONTACT", source_id=source_id).first()
        if tr:
            tr.source_type = "CLIENT_ENQUIRY"

    # Resolve current branch of the lead (from tracking, WEBSITE user, or default '100ft')
    current_branch = getattr(tr, "branch", None) if tr else None
    if not current_branch and src == "WEBSITE_SIGNUP":
        wu = User.query.filter_by(id=source_id, role="WEBSITE").first()
        current_branch = getattr(wu, "branch", None) if wu else None
    current_branch = (current_branch or "100ft").strip() or "100ft"

    if enforced_branch and current_branch.lower() != enforced_branch.strip().lower():
        return jsonify({
            "detail": f"Access denied: lead belongs to {current_branch}, not your branch ({enforced_branch})."
        }), 403

    req_branch = (data.get("branch") or "").strip()
    if req_branch and req_branch.lower() != current_branch.lower() and not can_edit_contact_branch:
        return jsonify({"detail": "Only 100ft branch or Admin can move a lead to another branch."}), 403

    has_email_edit = "email" in data and data.get("email") is not None
    has_phone_edit = "phone" in data and data.get("phone") is not None
    if (has_email_edit or has_phone_edit) and not can_edit_contact_branch:
        return jsonify({"detail": "Only 100ft branch or Admin can edit lead contact details."}), 403

    if not tr:
        tr = WebsiteLeadTracking(source_type=src, source_id=source_id)
        db.session.add(tr)

    if req_branch and can_edit_contact_branch:
        tr.branch = req_branch
    elif not getattr(tr, "branch", None):
        tr.branch = current_branch

    tr.status = norm_status
    tr.followup_date = followup_date
    tr.notes = notes
    tr.updated_by = getattr(g.current_user, "full_name", None) or getattr(g.current_user, "email", "Staff")

    if can_edit_contact_branch and src == "WEBSITE_SIGNUP" and (has_email_edit or has_phone_edit):
        wu = User.query.filter_by(id=source_id, role="WEBSITE").first()
        if wu:
            if has_email_edit and str(data["email"]).strip():
                wu.email = str(data["email"]).strip().lower()
            if has_phone_edit:
                wu.phone = str(data["phone"]).strip() or None
            if req_branch:
                wu.branch = req_branch

    db.session.commit()

    # Sync back to legacy main website lead tables where applicable
    table_map = {
        "JOB": "job_applications",
        "INTERNSHIP": "internship_applications",
        "CONTACT": "contacts",
        "CLIENT_ENQUIRY": "contacts",
        "EVENT": "event_registrations",
    }
    if src in table_map:
        status_label_map = {
            "NEW": "Under Review",
            "FOLLOW_UP": "Follow Up",
            "NOT_INTERESTED": "Not Interested",
            "CONVERTED": "Converted",
        }
        try:
            from database import get_db_connection
            conn, db_type = get_db_connection()
            cur = conn.cursor()
            ph = "%s" if db_type == "mysql" else "?"
            tbl = table_map[src]
            set_clauses = [f"status = {ph}", f"notes = {ph}"]
            params = [status_label_map[norm_status], notes]
            if can_edit_contact_branch:
                if has_email_edit and str(data["email"]).strip():
                    set_clauses.append(f"email = {ph}")
                    params.append(str(data["email"]).strip())
                if has_phone_edit:
                    set_clauses.append(f"phone = {ph}")
                    params.append(str(data["phone"]).strip())
            params.append(source_id)
            cur.execute(f"UPDATE {tbl} SET {', '.join(set_clauses)} WHERE id = {ph}", tuple(params))
            conn.commit()
            conn.close()
        except Exception:
            pass

    return jsonify({
        "success": True,
        "message": (
            f"Lead moved to {tr.branch} branch and saved."
            if (req_branch and req_branch.lower() != current_branch.lower())
            else "Lead status saved successfully."
        ),
        "lead": {
            "key": f"{src}:{source_id}",
            "source_type": src,
            "source_id": source_id,
            "status": tr.status,
            "branch": getattr(tr, "branch", None) or "100ft",
            "email": str(data["email"]).strip() if (can_edit_contact_branch and has_email_edit) else None,
            "phone": str(data["phone"]).strip() if (can_edit_contact_branch and has_phone_edit) else None,
            "followup_date": tr.followup_date or "",
            "notes": tr.notes or "",
            "updated_by": tr.updated_by or "",
            "updated_at": tr.updated_at.isoformat() if tr.updated_at else None,
        },
    })


