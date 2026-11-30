from datetime import date, datetime, timezone
from flask import Blueprint, request, jsonify, make_response, current_app
from models import db, User, StudentProfile, Internship, Certificate
from services.auth import admin_required, student_data, certificate_data, ensure_student_records
from services.pdf import snapshot_data, render_certificate_pdf
from services.certificate import generate_certificate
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
        "Active internships": Internship.query.filter_by(status="IN_PROGRESS").count(),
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


@cert_admin_bp.route("/api/admin/students/", methods=["GET"])
@cert_admin_bp.route("/api/admin/students", methods=["GET"])
@cert_admin_bp.route("/api/admin/internships/", methods=["GET"])
@cert_admin_bp.route("/api/admin/internships", methods=["GET"])
@admin_required
def students():
    host_url = request.host_url.rstrip("/")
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

    status_filter = request.args.get("status")
    if status_filter:
        query = query.filter(Internship.status == status_filter)

    cand_type = request.args.get("candidate_type")
    if cand_type:
        query = query.filter(StudentProfile.candidate_type == cand_type)

    project_filter = request.args.get("project_name", "").strip()
    if project_filter:
        query = query.filter(Internship.project_name.ilike(f"%{project_filter}%"))

    branch_filter = request.args.get("branch", "").strip()
    if branch_filter:
        query = query.filter(
            db.or_(
                StudentProfile.branch == branch_filter,
                Internship.branch == branch_filter,
            )
        )

    duration_filter = request.args.get("duration", "").strip()
    if duration_filter:
        query = query.filter(
            db.or_(
                StudentProfile.duration.ilike(f"%{duration_filter}%"),
                Internship.duration.ilike(f"%{duration_filter}%"),
            )
        )

    total_count = query.count()

    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    page_size = 20

    users = query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    results = [student_data(u, host_url) for u in users]

    return jsonify({
        "count": total_count,
        "page": page,
        "results": results,
    })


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
            from services.google_sheets import sync_to_google_sheet
            sync_to_google_sheet('Student Registration', {
                'id': user.id,
                'full_name': user.full_name,
                'email': user.email,
                'phone': user.profile.mobile_number if user.profile else '',
                'candidate_type': user.profile.candidate_type if user.profile else '',
                'college_name': user.profile.college_name if user.profile else '',
                'department': user.profile.department if user.profile else '',
                'course': user.profile.course if user.profile else '',
                'register_number': user.profile.register_number if user.profile else '',
                'project_name': user.internship.project_name if user.internship else '',
                'start_date': str(user.internship.start_date) if user.internship and user.internship.start_date else '',
                'end_date': str(user.internship.end_date) if user.internship and user.internship.end_date else '',
                'status': user.internship.status if user.internship else '',
            })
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

    user = internship.student
    profile = user.profile
    internship.status = "APPROVED"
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
    query = Certificate.query.order_by(Certificate.created_at.desc())
    search = request.args.get("search", "").strip()
    if search:
        query = query.filter(Certificate.certificate_id.ilike(f"%{search}%"))

    status_filter = request.args.get("status")
    if status_filter:
        query = query.filter_by(status=status_filter)

    total = query.count()
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    page_size = 20

    certs = query.offset((page - 1) * page_size).limit(page_size).all()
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

    student_name = data.get("student_name") or "Candidate"
    safe_name = "".join(c for c in student_name if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
    while "__" in safe_name:
        safe_name = safe_name.replace("__", "_")
    preview_filename = f"Certificate_Preview_{safe_name}.pdf" if safe_name else "Certificate_Preview.pdf"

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

        safe_name = "".join(c for c in user.full_name if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
        while "__" in safe_name:
            safe_name = safe_name.replace("__", "_")
        appt_filename = f"Appointment_Letter_{safe_name}.pdf" if safe_name else "Appointment_Letter.pdf"
        response = make_response(pdf_bytes)
        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = f'inline; filename="{appt_filename}"'
        return response
    except Exception as e:
        return jsonify({"detail": f"Failed to generate appointment letter PDF: {str(e)}"}), 500


