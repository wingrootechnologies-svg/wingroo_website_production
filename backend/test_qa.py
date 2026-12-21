"""
Automated QA Test Suite for Wingroo Technologies Backend
Can be run via:
    python test_qa.py
or:
    pytest test_qa.py
"""

import os
import sys
import unittest
from unittest.mock import patch

# If DATABASE_URL is not provided, use a clean SQLite database for isolated QA testing
if not os.getenv("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:///qa_test_isolated.db"

from app import create_app
from models import db, User, StudentProfile, Internship, Certificate
from services.captcha import make_captcha, validate_captcha
from services.storage import save_base64_file


class BackendQATestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Prevent automated QA tests from writing dummy rows to live Google Sheets or sending real emails
        cls._sheet_patcher = patch("services.google_sheets.post_to_google_sheet", return_value=(True, "qa-mocked"))
        cls._lead_email_patcher = patch("services.email_service.async_send_lead_notification")
        cls._appt_email_patcher = patch("services.email_service.async_send_appointment_letter")
        cls._sheet_patcher.start()
        cls._lead_email_patcher.start()
        cls._appt_email_patcher.start()

        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        with cls.app.app_context():
            db.create_all()
            try:
                db.session.execute(db.text("ALTER TABLE accounts_studentprofile ADD COLUMN duration VARCHAR(60) DEFAULT '15 Days Internship Program'"))
                db.session.commit()
            except Exception:
                db.session.rollback()
            try:
                db.session.execute(db.text("ALTER TABLE internships_internship ADD COLUMN duration VARCHAR(60) DEFAULT '15 Days Internship Program'"))
                db.session.commit()
            except Exception:
                db.session.rollback()

    @classmethod
    def tearDownClass(cls):
        cls._appt_email_patcher.stop()
        cls._lead_email_patcher.stop()
        cls._sheet_patcher.stop()

    def _create_and_login_counseller(self, email="qa_counseller@wingrootech.com", password="qa_pass_123", branch="ALL"):
        with self.app.app_context():
            u = User.query.filter(db.func.lower(User.email) == email.lower()).first()
            if u:
                db.session.delete(u)
                db.session.commit()
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        from unittest.mock import patch
        with patch("services.email_service.async_send_counseller_credentials"):
            cr = self.client.post("/api/admin/counsellors/", json={
                "full_name": "QA Counseller",
                "email": email,
                "phone": "9000011111",
                "branch": branch,
                "password": password,
            }, headers=admin_headers)
        self.assertEqual(cr.status_code, 201)
        c_id = cr.get_json()["counseller"]["id"]
        c_login = self.client.post("/api/auth/login/", json={"email": email, "password": password})
        self.assertEqual(c_login.status_code, 200)
        login_json = c_login.get_json()
        return c_id, {"Authorization": f"Bearer {login_json['access']}"}, login_json

    def test_01_health_check(self):
        """QA Test: /api/health must return 200 and healthy status"""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIsNotNone(data)
        self.assertEqual(data.get("status"), "healthy")

    def test_02_projects_api(self):
        """QA Test: /api/projects endpoint must return active projects"""
        response = self.client.get("/api/projects")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data.get("success", False))
        self.assertIn("projects", data)
        self.assertIsInstance(data["projects"], list)

    def test_03_college_internships_api(self):
        """QA Test: /api/college-internships endpoint must return 200"""
        response = self.client.get("/api/college-internships")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIsInstance(data, (dict, list))

    def test_04_events_api(self):
        """QA Test: /api/events endpoint must return 200"""
        response = self.client.get("/api/events")
        self.assertEqual(response.status_code, 200)

    def test_05_captcha_generation(self):
        """QA Test: /api/public/captcha/ must return a 6-digit challenge"""
        response = self.client.get("/api/public/captcha/")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("token", data)
        self.assertTrue("otp" in data or "question" in data)

    def test_06_captcha_validation(self):
        """QA Test: Captcha validation logic works correctly"""
        with self.app.app_context():
            cap = make_captcha()
            otp = cap.get("otp") or cap.get("question")
            token = cap.get("token")
            self.assertTrue(validate_captcha(token, otp))
            self.assertFalse(validate_captcha(token, "000000_wrong"))
            self.assertFalse(validate_captcha(None, None))

    def test_07_certificate_verification_endpoints(self):
        """QA Test: Public certificate verification endpoints are accessible"""
        # Test invalid token with bad captcha returns 400
        res1 = self.client.get("/api/public/verify/token/test-token-123/")
        self.assertEqual(res1.status_code, 400)

        # Test route alias without /api/
        res2 = self.client.get("/public/verify/token/test-token-123/")
        self.assertEqual(res2.status_code, 400)

    def test_08_models_metadata(self):
        """QA Test: Core SQLAlchemy tables exist in metadata"""
        table_names = db.metadata.tables.keys()
        self.assertIn("accounts_user", table_names)
        self.assertIn("accounts_studentprofile", table_names)
        self.assertIn("internships_internship", table_names)
        self.assertIn("certificates_certificate", table_names)

    def test_09_storage_service(self):
        """QA Test: Base64 storage handles edge cases safely"""
        self.assertIsNone(save_base64_file(None, "uploads"))
        self.assertIsNone(save_base64_file("", "uploads"))
        self.assertEqual(save_base64_file("already_saved_path.jpg", "uploads"), "already_saved_path.jpg")

    def test_10_duration_title_and_display_formatters(self):
        """QA Test: All 5 duration options format accurately in title and table"""
        from services.appointment_letter import format_program_selection_title, format_duration_display
        test_cases = [
            ("15 Days Internship Program", "15-Day Offline Internship Program", "15 Days Internship Program"),
            ("1 Month Internship Program", "1-Month Offline Internship Program", "1 Month Internship Program"),
            ("2 Months Internship Program", "2-Month Offline Internship Program", "2 Months Internship Program"),
            ("3 Months Internship Program", "3-Month Offline Internship Program", "3 Months Internship Program"),
            ("6 Months Internship Program", "6-Month Offline Internship Program", "6 Months Internship Program"),
        ]
        for input_val, expected_title, expected_display in test_cases:
            title = format_program_selection_title(input_val, mode="Offline")
            display = format_duration_display(input_val)
            self.assertEqual(title, expected_title)
            self.assertEqual(display, expected_display)

            online_title = format_program_selection_title(input_val, mode="Online")
            self.assertIn("Online", online_title)

    def test_11_appointment_letter_pdf_rendering(self):
        """QA Test: Appointment letter PDF renders cleanly with chosen duration"""
        from services.appointment_letter import render_appointment_letter_pdf
        for dur in ["15 Days Internship Program", "1 Month Internship Program", "6 Months Internship Program"]:
            data = {
                "name": "QA Karthipan",
                "email": "karthipan@test.com",
                "register_number": "877667",
                "project_name": "Prompt Engineering",
                "internship_mode": "Offline",
                "duration": dur,
                "branch": "100ft",
                "reporting_time": "11:00 AM",
                "start_date": "2026-11-24",
                "password": "Password123!",
            }
            pdf_bytes = render_appointment_letter_pdf(data)
            self.assertTrue(isinstance(pdf_bytes, bytes))
            self.assertTrue(len(pdf_bytes) > 20000)
            self.assertTrue(pdf_bytes.startswith(b"%PDF"))

    def test_12_email_appointment_letter_templates(self):
        """QA Test: HTML and Plain text emails render chosen duration dynamically and include Tatabad address"""
        from services.email_service import build_appointment_letter_html, build_appointment_letter_plain
        data = {
            "name": "QA Student",
            "email": "qastudent@test.com",
            "project_name": "Data Analytics",
            "duration": "1 Month Internship Program",
            "internship_mode": "Offline",
            "start_date": "2026-11-25",
            "reporting_time": "11:00 AM",
            "branch": "100ft",
            "password": "TempPassword123!",
        }
        html = build_appointment_letter_html(data)
        plain = build_appointment_letter_plain(data)

        self.assertIn("1-Month Offline Internship Program", html)
        self.assertIn("1 Month Internship Program", html)
        self.assertIn("1-Month Offline Internship Program", plain)
        self.assertIn("1 Month Internship Program", plain)
        self.assertIn("Tatabad", html)
        self.assertIn("Tatabad", plain)

    def test_13_office_address_tatabad_consistency(self):
        """QA Test: Tatabad office address is set across appointment letter and email venue maps"""
        from services.appointment_letter import VENUE_MAP as AL_VENUE_MAP
        from services.email_service import VENUE_MAP as EM_VENUE_MAP
        expected = "2nd Floor, SS Complex, 64/1, 7th Street, Tatabad, Coimbatore, Tamil Nadu 641012"
        self.assertEqual(AL_VENUE_MAP["100ft"], expected)
        self.assertEqual(EM_VENUE_MAP["100ft"], expected)

    def test_14_registration_with_duration_and_approval_workflow(self):
        """QA Test: Registration with duration persists to DB and approval workflow succeeds"""
        test_email = "qa_automated_worker@wingrootech.com"
        reg_payload = {
            "full_name": "QA Worker",
            "email": test_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876543210",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "Government College of Technology",
            "department": "IT",
            "course": "B.Tech",
            "project_name": "Artificial Intelligence and Machine Learning",
            "duration": "3 Months Internship Program",
            "branch": "100ft",
            "reporting_time": "11:00 AM",
            "internship_mode": "Offline",
            "gender": "MALE",
        }

        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

        res = self.client.post("/api/auth/register/", json=reg_payload)
        self.assertEqual(res.status_code, 201)
        access_token = res.get_json().get("access")

        headers = {"Authorization": f"Bearer {access_token}"}
        prof_res = self.client.get("/api/student/profile/", headers=headers)
        self.assertEqual(prof_res.status_code, 200)
        prof_data = prof_res.get_json()
        self.assertEqual(prof_data.get("duration"), "3 Months Internship Program")
        self.assertEqual(prof_data.get("full_name"), "QA Worker")

        # Blocked before approval
        appt_before = self.client.get("/api/student/appointment-letter/", headers=headers)
        self.assertEqual(appt_before.status_code, 403)

        # Admin approve locked until Counseller sends to Admin
        user_id = prof_data["id"]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        locked_res = self.client.post(f"/api/admin/students/{user_id}/approve/", headers=admin_headers)
        self.assertEqual(locked_res.status_code, 403)

        # Admin-created Counseller login & send to Admin unlocks candidate
        c_id, c_headers, _ = self._create_and_login_counseller("t14_c@wingrootech.com")
        send_res = self.client.post(
            f"/api/counseller/students/{user_id}/send-to-admin/",
            json={"payment_method": "UPI", "payment_amount": "5000"},
            headers=c_headers,
        )
        self.assertEqual(send_res.status_code, 200)

        # Admin approve succeeds once unlocked
        appr_res = self.client.post(f"/api/admin/students/{user_id}/approve/", headers=admin_headers)
        self.assertEqual(appr_res.status_code, 200)

        # Unlocked after approval
        appt_after = self.client.get("/api/student/appointment-letter/", headers=headers)
        self.assertEqual(appt_after.status_code, 200)
        self.assertEqual(appt_after.content_type, "application/pdf")

        # Cleanup
        with self.app.app_context():
            for uid in (user_id, c_id):
                u = db.session.get(User, uid) if hasattr(db.session, "get") else User.query.get(uid)
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_15_watermark_in_appointment_letter_and_certificate(self):
        """QA Test: Wingroo logo watermark renders in appointment letter and certificate PDFs"""
        from services.appointment_letter import render_appointment_letter_pdf
        from services.pdf import render_certificate_pdf
        from datetime import date

        letter_data = {
            "name": "Watermark Tester",
            "email": "wm@test.com",
            "project_name": "Full Stack Web Development",
            "duration": "1 Month Internship Program",
            "internship_mode": "Offline",
            "branch": "100ft",
            "reporting_time": "11:00 AM",
            "start_date": "2026-11-25",
            "password": "Password123!",
        }
        pdf_bytes = render_appointment_letter_pdf(letter_data)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        self.assertGreater(len(pdf_bytes), 25000)

        cert_data = {
            "student_name": "Watermark Tester",
            "gender": "MALE",
            "candidate_type": "COLLEGE_INTERN",
            "institution_name": "Anna University",
            "department": "Computer Science",
            "course": "B.E",
            "register_number": "710721104999",
            "project_name": "Full Stack Web Development",
            "start_date": "2026-11-01",
            "end_date": "2026-11-30",
            "selfie_photo": None,
            "college_id_card": None,
        }
        with self.app.app_context():
            cert_bytes = render_certificate_pdf(cert_data, issue_date=date.today(), certificate_id="WT-CERT-WM-001")
            self.assertTrue(cert_bytes.startswith(b"%PDF"))
            self.assertGreater(len(cert_bytes), 25000)

    def test_16_registration_without_reporting_time_and_custom_project(self):
        """QA Test: Candidate registers without reporting_time and with a custom project name"""
        test_email = "custom_proj_worker@wingrootech.com"
        reg_payload = {
            "full_name": "Custom Project Worker",
            "email": test_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9123456780",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College of Technology",
            "department": "CSE",
            "course": "B.E",
            "project_name": "Autonomous Drone Fleet Management",
            "duration": "6 Months Internship Program",
            "branch": "Hopes",
            # Notice: NO reporting_time passed in payload (as requested in Requirement 1)
            "internship_mode": "Offline",
            "gender": "FEMALE",
        }

        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

        res = self.client.post("/api/auth/register/", json=reg_payload)
        self.assertEqual(res.status_code, 201)
        access_token = res.get_json().get("access")

        headers = {"Authorization": f"Bearer {access_token}"}
        prof_res = self.client.get("/api/student/profile/", headers=headers)
        self.assertEqual(prof_res.status_code, 200)
        prof_data = prof_res.get_json()
        self.assertEqual(prof_data.get("project_name"), "Autonomous Drone Fleet Management")
        self.assertEqual(prof_data.get("duration"), "6 Months Internship Program")
        # Ensure reporting_time safely defaulted
        self.assertEqual(prof_data.get("reporting_time"), "11:00 AM")

        # Cleanup
        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

    def test_17_candidate_code_validation(self):
        """QA Test: Registration requires secret candidate code without revealing it"""
        test_email = "code_gate_tester@wingrootech.com"
        base_payload = {
            "full_name": "Code Gate Tester",
            "email": test_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "mobile_number": "9876543210",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College of Technology",
            "department": "CSE",
            "course": "B.E",
            "project_name": "Gen AI",
            "duration": "15 Days Internship Program",
            "branch": "100ft",
            "internship_mode": "Offline",
            "gender": "MALE",
        }

        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

        # 1. Missing candidate_code -> 400
        res_missing = self.client.post("/api/auth/register/", json=base_payload)
        self.assertEqual(res_missing.status_code, 400)
        self.assertNotIn("wingroo", res_missing.get_data(as_text=True).lower())

        # 2. Wrong candidate_code -> 400, must not leak expected code
        bad_payload = dict(base_payload, candidate_code="wrongcode")
        res_wrong = self.client.post("/api/auth/register/", json=bad_payload)
        self.assertEqual(res_wrong.status_code, 400)
        self.assertNotIn("wingroo", res_wrong.get_data(as_text=True).lower())

        # 3. Valid candidate_code -> 201
        ok_payload = dict(base_payload, candidate_code="wingroo")
        res_ok = self.client.post("/api/auth/register/", json=ok_payload)
        self.assertEqual(res_ok.status_code, 201)

        # Cleanup
        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

    def test_18_google_sheets_tab_routing(self):
        """QA Test: Main website forms route to 'Internship lead' tab; Cert & Verify registration routes to 'Student Registration'"""
        from unittest.mock import patch
        import services.google_sheets as gs

        captured_sheet_payloads = []
        captured_emails = []

        def fake_post(payload):
            captured_sheet_payloads.append(payload)
            return True, "mocked"

        def fake_email(form_type, data):
            captured_emails.append((form_type, data))

        cert_email = "cert_tab_tester@wingrootech.com"
        site_email = "site_tab_tester@wingrootech.com"
        with self.app.app_context():
            for em in (cert_email, site_email):
                u = User.query.filter_by(email=em).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

        class SyncThread:
            def __init__(self, target=None, args=(), **kwargs):
                self._target = target
                self._args = args
            def start(self):
                if self._target:
                    self._target(*self._args)

        with patch("services.google_sheets.post_to_google_sheet", side_effect=fake_post), \
             patch("services.google_sheets.threading.Thread", SyncThread), \
             patch("services.email_service.async_send_lead_notification", side_effect=fake_email):

            # 1. Certification & Verification registration -> 'Student Registration' with ALL details
            res_cert = self.client.post("/api/auth/register/", json={
                "full_name": "Cert Tab User",
                "email": cert_email,
                "password": "QAPassword123!",
                "confirm_password": "QAPassword123!",
                "candidate_code": "wingroo",
                "mobile_number": "9876543210",
                "candidate_type": "COLLEGE_INTERN",
                "college_name": "PSG College of Technology",
                "department": "CSE",
                "course": "B.E",
                "register_number": "711721104888",
                "project_name": "Gen AI",
                "duration": "15 Days Internship Program",
                "branch": "100ft",
                "start_date": "2026-12-01",
                "internship_mode": "Offline",
                "gender": "FEMALE",
            })
            self.assertEqual(res_cert.status_code, 201)

            # 2. Main website portal registration -> 'Internship lead'
            res_site = self.client.post("/api/auth/candidate-register/", json={
                "full_name": "Main Site User",
                "email": site_email,
                "password": "QAPassword123!",
                "confirm_password": "QAPassword123!",
                "phone": "9876543211",
                "college": "Demo College",
            })
            self.assertEqual(res_site.status_code, 201)

            # 3. Direct helper check for other main website categories -> 'Internship lead'
            for cat in ["Internship Application", "Contact Enquiry", "Event Registration"]:
                gs.sync_to_google_sheet(cat, {"name": "Lead Tester", "email": "lead@test.com"}, sheet_name="Internship lead")

            # 4. Careers & Job applications -> 'Job Application' tab
            gs.sync_to_google_sheet("Job Application", {"name": "Job Applicant", "email": "job@test.com"})

        self.assertEqual(len(captured_sheet_payloads), 6)
        # First is Cert & Verify -> 'Student Registration' with ALL fields
        cert_sheet = captured_sheet_payloads[0]
        self.assertEqual(cert_sheet["form_type"], "Student Registration")
        self.assertEqual(cert_sheet["sheet_name"], "Student Registration")
        for expected_key in [
            "id", "full_name", "gender", "email", "phone", "mobile_number",
            "candidate_type", "candidate_type_display", "college_name",
            "department", "course", "register_number", "project_name",
            "duration", "branch", "start_date", "end_date",
            "internship_mode", "college_id_card", "selfie_photo",
            "certificate_id", "status",
        ]:
            self.assertIn(expected_key, cert_sheet["data"])
        self.assertEqual(cert_sheet["data"]["gender"], "FEMALE")
        self.assertEqual(cert_sheet["data"]["duration"], "15 Days Internship Program")
        self.assertEqual(cert_sheet["data"]["internship_mode"], "Offline")
        self.assertEqual(cert_sheet["data"]["start_date"], "2026-12-01")
        self.assertEqual(cert_sheet["data"]["register_number"], "711721104888")
        # Next 4 are Main Website -> 'Internship lead'
        for p in captured_sheet_payloads[1:5]:
            self.assertEqual(p["form_type"], "Internship lead")
            self.assertEqual(p["sheet_name"], "Internship lead")
            self.assertEqual(p["tab_name"], "Internship lead")
            self.assertIn("lead_source", p["data"])
        # Last is Careers/Job Application -> 'Job Application'
        self.assertEqual(captured_sheet_payloads[5]["form_type"], "Job Application")
        self.assertEqual(captured_sheet_payloads[5]["sheet_name"], "Job Application")

        # Email categories preserve original form names
        self.assertEqual(captured_emails[0][0], "Student Registration")
        self.assertEqual(captured_emails[1][0], "Website Candidate Registration")
        self.assertEqual([e[0] for e in captured_emails[2:]], ["Internship Application", "Contact Enquiry", "Event Registration", "Job Application"])

        # Cleanup
        with self.app.app_context():
            for em in (cert_email, site_email):
                u = User.query.filter_by(email=em).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_19_admin_delete_candidate(self):
        """QA Test: Admin can permanently delete a candidate from /api/admin/students/<pk>/"""
        test_email = "delete_candidate_qa@wingrootech.com"
        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

        reg_res = self.client.post("/api/auth/register/", json={
            "full_name": "Delete Candidate QA",
            "email": test_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876501234",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College of Technology",
            "department": "CSE",
            "course": "B.E",
            "project_name": "Full Stack Web Development",
            "duration": "1 Month Internship Program",
            "branch": "100ft",
            "internship_mode": "Offline",
            "gender": "MALE",
        })
        self.assertEqual(reg_res.status_code, 201)
        student_token = reg_res.get_json()["access"]
        candidate_id = reg_res.get_json()["user"]["id"]

        # Non-admin student cannot delete
        unauth_del = self.client.delete(
            f"/api/admin/students/{candidate_id}/",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        self.assertEqual(unauth_del.status_code, 403)

        # Admin delete removes candidate and child records cleanly
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        del_res = self.client.delete(
            f"/api/admin/students/{candidate_id}/",
            headers=admin_headers,
        )
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.get_json().get("success"))

        # Confirm candidate is gone from detail and DB
        after_get = self.client.get(
            f"/api/admin/students/{candidate_id}/",
            headers=admin_headers,
        )
        self.assertEqual(after_get.status_code, 404)
        with self.app.app_context():
            self.assertIsNone(User.query.filter_by(id=candidate_id).first())

    def test_20_admin_date_filter_and_counts(self):
        """QA Test: Date-wise filter returns only matching date leads and includes total_candidates"""
        emails = ["date_qa_dec07@wingrootech.com", "date_qa_dec08@wingrootech.com"]
        with self.app.app_context():
            for em in emails:
                u = User.query.filter_by(email=em).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

        created_ids = []
        for em, sdate in [(emails[0], "2026-12-07"), (emails[1], "2026-12-08")]:
            res = self.client.post("/api/auth/register/", json={
                "full_name": f"Date QA {sdate}",
                "email": em,
                "password": "QAPassword123!",
                "confirm_password": "QAPassword123!",
                "candidate_code": "wingroo",
                "mobile_number": "9876540001",
                "candidate_type": "COLLEGE_INTERN",
                "college_name": "PSG College",
                "department": "CSE",
                "course": "B.E",
                "project_name": "Full Stack Web Development",
                "duration": "1 Month Internship Program",
                "branch": "Hopes",
                "start_date": sdate,
                "internship_mode": "Offline",
                "gender": "FEMALE",
            })
            self.assertEqual(res.status_code, 201)
            created_ids.append(res.get_json()["user"]["id"])

        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}

        # 1. Exact start_date returns ONLY matching date leads
        r7 = self.client.get("/api/admin/students/?start_date=2026-12-07&branch=Hopes", headers=admin_headers)
        self.assertEqual(r7.status_code, 200)
        d7 = r7.get_json()
        self.assertIn("total_candidates", d7)
        self.assertGreaterEqual(d7["total_candidates"], 2)
        d7_emails = [r["email"] for r in d7["results"]]
        self.assertIn(emails[0], d7_emails)
        self.assertNotIn(emails[1], d7_emails)

        # 2. end_date alone returns ONLY matching date leads (not all leads)
        r8 = self.client.get("/api/admin/students/?end_date=2026-12-08&branch=Hopes", headers=admin_headers)
        self.assertEqual(r8.status_code, 200)
        d8_emails = [r["email"] for r in r8.get_json()["results"]]
        self.assertIn(emails[1], d8_emails)
        self.assertNotIn(emails[0], d8_emails)

        # 3. Date range returns both
        r_range = self.client.get(
            "/api/admin/students/?start_date=2026-12-07&end_date=2026-12-08&branch=Hopes",
            headers=admin_headers,
        )
        self.assertEqual(r_range.status_code, 200)
        range_emails = [r["email"] for r in r_range.get_json()["results"]]
        self.assertIn(emails[0], range_emails)
        self.assertIn(emails[1], range_emails)

        # 4. Date with no leads returns 0 results
        r_empty = self.client.get("/api/admin/students/?start_date=2022-01-01", headers=admin_headers)
        self.assertEqual(r_empty.status_code, 200)
        self.assertEqual(r_empty.get_json()["count"], 0)
        self.assertEqual(r_empty.get_json()["results"], [])

        # Cleanup
        with self.app.app_context():
            for cid in created_ids:
                u = User.query.filter_by(id=cid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_21_counseller_workflow_and_admin_lock(self):
        """QA Test: Removed default counseller@iie, Admin-created Counseller payment save, send-to-admin & Admin lock"""
        # Confirm hardcoded default counseller@iie / 123 no longer works
        with self.app.app_context():
            old = User.query.filter(db.func.lower(User.email) == "counseller@iie").first()
            if old:
                db.session.delete(old)
                db.session.commit()
        old_login = self.client.post("/api/auth/login/", json={"email": "counseller@iie", "password": "123"})
        self.assertEqual(old_login.status_code, 401)

        test_email = "counseller_flow_qa@wingrootech.com"
        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

        # 1. Register candidate
        reg = self.client.post("/api/auth/register/", json={
            "full_name": "Counseller Flow QA",
            "email": test_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876543211",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College",
            "department": "CSE",
            "course": "B.E",
            "project_name": "Full Stack Web Development",
            "duration": "1 Month Internship Program",
            "branch": "Hopes",
            "internship_mode": "Offline",
            "gender": "FEMALE",
        })
        self.assertEqual(reg.status_code, 201)
        cid = reg.get_json()["user"]["id"]

        # 2. Admin-created Counseller login
        c_id, c_headers, c_data = self._create_and_login_counseller("t21_c@wingrootech.com", "pass21", branch="Hopes")
        self.assertEqual(c_data["user"]["role"], "COUNSELLER")

        # 3. Counseller cannot hit Admin approve endpoint directly
        self.assertEqual(
            self.client.post(f"/api/admin/students/{cid}/approve/", headers=c_headers).status_code,
            403,
        )

        # 4. Admin cannot approve before Counseller sends to Admin (lock enforced)
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        self.assertEqual(
            self.client.post(f"/api/admin/students/{cid}/approve/", headers=admin_headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(f"/api/admin/students/{cid}/status/", json={"status": "APPROVED"}, headers=admin_headers).status_code,
            403,
        )

        # 5. Counseller cannot send without payment method and valid amount
        bad_send = self.client.post(f"/api/counseller/students/{cid}/send-to-admin/", json={}, headers=c_headers)
        self.assertEqual(bad_send.status_code, 400)

        # 6. Counseller saves Cash + 3500 (Enter save)
        save_res = self.client.patch(
            f"/api/counseller/students/{cid}/payment/",
            json={"payment_method": "Cash", "payment_amount": "3500"},
            headers=c_headers,
        )
        self.assertEqual(save_res.status_code, 200)
        self.assertEqual(save_res.get_json()["student"]["payment_method"], "Cash")
        self.assertEqual(save_res.get_json()["student"]["payment_amount"], "3500")
        self.assertFalse(save_res.get_json()["student"]["sent_to_admin"])

        # 7. Counseller dashboard & candidates endpoints respond cleanly
        dash = self.client.get("/api/counseller/dashboard/", headers=c_headers)
        self.assertEqual(dash.status_code, 200)
        self.assertIn("counts", dash.get_json())
        clist = self.client.get("/api/counseller/students/?branch=Hopes", headers=c_headers)
        self.assertEqual(clist.status_code, 200)

        # 8. Counseller clicks Send to Admin -> unlocks Admin approval
        send_res = self.client.post(
            f"/api/counseller/students/{cid}/send-to-admin/",
            json={},
            headers=c_headers,
        )
        self.assertEqual(send_res.status_code, 200)
        self.assertTrue(send_res.get_json()["student"]["sent_to_admin"])

        # 9. Admin Approve succeeds now
        appr = self.client.post(f"/api/admin/students/{cid}/approve/", headers=admin_headers)
        self.assertEqual(appr.status_code, 200)

        # Cleanup
        with self.app.app_context():
            for uid in (cid, c_id):
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_22_admin_certificates_filter(self):
        """QA Test: Admin /api/admin/certificates/ filters by cert ID, candidate name, reg no, branch, and status"""
        from models import Certificate
        from datetime import date

        test_email = "cert_filter_qa@wingrootech.com"
        with self.app.app_context():
            u = User.query.filter_by(email=test_email).first()
            if u:
                db.session.delete(u)
                db.session.commit()

        reg = self.client.post("/api/auth/register/", json={
            "full_name": "CertFilter UniquePerson",
            "email": test_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876500099",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College",
            "department": "CSE",
            "course": "B.E",
            "register_number": "7107CERTFILT99",
            "project_name": "Data Science QA",
            "duration": "1 Month Internship Program",
            "branch": "Hopes",
            "internship_mode": "Offline",
            "gender": "MALE",
        })
        self.assertEqual(reg.status_code, 201)
        cid = reg.get_json()["user"]["id"]

        with self.app.app_context():
            u = User.query.get(cid)
            cert = Certificate(
                internship_id=u.internship.id,
                certificate_id="WR-CERT-FILT-999",
                issue_date=date.today(),
                status="REVOKED",
                snapshot={"student_name": "CertFilter UniquePerson", "project_name": "Data Science QA"},
            )
            db.session.add(cert)
            db.session.commit()

        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        # Filter by candidate name + status REVOKED + branch Hopes
        r1 = self.client.get(
            "/api/admin/certificates/?search=UniquePerson&status=REVOKED&branch=Hopes",
            headers=admin_headers,
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.get_json()["count"], 1)
        self.assertEqual(r1.get_json()["results"][0]["certificate_id"], "WR-CERT-FILT-999")

        # Filter by register number
        r2 = self.client.get("/api/admin/certificates/?search=7107CERTFILT99", headers=admin_headers)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.get_json()["count"], 1)

        # Status VALID excludes REVOKED
        r3 = self.client.get("/api/admin/certificates/?search=UniquePerson&status=VALID", headers=admin_headers)
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(r3.get_json()["count"], 0)

        # Cleanup
        with self.app.app_context():
            u = User.query.filter_by(id=cid).first()
            if u:
                db.session.delete(u)
            db.session.commit()

    def test_23_admin_counsellors_crud_and_branch_scoping(self):
        """QA Test: Admin creates branch-scoped counsellor, sends credentials email, edits profile, and enforces branch view"""
        c_email = "hopes.counseller.qa@wingrootech.com"
        s_hopes_email = "student_hopes_scope@wingrootech.com"
        s_100ft_email = "student_100ft_scope@wingrootech.com"

        with self.app.app_context():
            for em in (c_email, s_hopes_email, s_100ft_email):
                u = User.query.filter_by(email=em).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}

        # Create 2 candidates in different branches
        s_ids = {}
        for em, br in [(s_hopes_email, "Hopes"), (s_100ft_email, "100ft")]:
            r = self.client.post("/api/auth/register/", json={
                "full_name": f"Scope {br}",
                "email": em,
                "password": "QAPassword123!",
                "confirm_password": "QAPassword123!",
                "candidate_code": "wingroo",
                "mobile_number": "9876543000",
                "candidate_type": "COLLEGE_INTERN",
                "college_name": "PSG College",
                "department": "CSE",
                "course": "B.E",
                "project_name": "Full Stack Web Development",
                "duration": "1 Month Internship Program",
                "branch": br,
                "internship_mode": "Offline",
                "gender": "FEMALE",
            })
            self.assertEqual(r.status_code, 201)
            s_ids[br] = r.get_json()["user"]["id"]

        # Admin creates Hopes Counseller without optional fields (phone, dob, gender, designation, address...)
        from unittest.mock import patch
        sent_creds = []
        with patch("services.email_service.async_send_counseller_credentials", side_effect=lambda p: sent_creds.append(p)):
            cr = self.client.post("/api/admin/counsellors/", json={
                "full_name": "Hopes Coordinator",
                "email": c_email,
                "branch": "Hopes",
                "password": "pass123",
            }, headers=admin_headers)
        self.assertEqual(cr.status_code, 201)
        c_id = cr.get_json()["counseller"]["id"]
        self.assertEqual(cr.get_json()["counseller"]["dob"], "")
        self.assertEqual(len(sent_creds), 1)
        self.assertEqual(sent_creds[0]["branch"], "Hopes")
        self.assertEqual(sent_creds[0]["password"], "pass123")

        # Counseller logs in and ONLY sees Hopes candidates
        lg = self.client.post("/api/auth/login/", json={"email": c_email, "password": "pass123"})
        self.assertEqual(lg.status_code, 200)
        self.assertEqual(lg.get_json()["user"]["branch"], "Hopes")
        c_headers = {"Authorization": f"Bearer {lg.get_json()['access']}"}

        dash = self.client.get("/api/counseller/dashboard/", headers=c_headers)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.get_json()["assigned_branch"], "Hopes")

        clist = self.client.get("/api/counseller/students/?branch=100ft", headers=c_headers)
        self.assertEqual(clist.status_code, 200)
        returned_emails = [x["email"] for x in clist.get_json()["results"]]
        self.assertIn(s_hopes_email, returned_emails)
        self.assertNotIn(s_100ft_email, returned_emails)

        # Counseller cannot modify 100ft candidate
        deny = self.client.post(
            f"/api/counseller/students/{s_ids['100ft']}/send-to-admin/",
            json={"payment_method": "Cash", "payment_amount": "300"},
            headers=c_headers,
        )
        self.assertEqual(deny.status_code, 403)

        # Admin edits counsellor profile + optional DOB/designation/gender, and Counseller self-profile edit works
        upd = self.client.put(f"/api/admin/counsellors/{c_id}/", json={
            "full_name": "Hopes Coordinator Updated",
            "branch": "Hopes",
            "dob": "1998-05-14",
            "gender": "Female",
            "designation": "Academic Counsellor",
            "qualification": "MBA",
            "joining_date": "2026-01-10",
            "address": "Peelamedu, Coimbatore",
        }, headers=admin_headers)
        self.assertEqual(upd.status_code, 200)
        uc = upd.get_json()["counseller"]
        self.assertEqual(uc["full_name"], "Hopes Coordinator Updated")
        self.assertEqual(uc["dob"], "1998-05-14")
        self.assertEqual(uc["designation"], "Academic Counsellor")

        self_upd = self.client.put("/api/counseller/profile/", json={"phone": "9000090000", "dob": "1998-05-15"}, headers=c_headers)
        self.assertEqual(self_upd.status_code, 200)
        self.assertEqual(self_upd.get_json()["phone"], "9000090000")
        self.assertEqual(self_upd.get_json()["dob"], "1998-05-15")

        # Cleanup
        with self.app.app_context():
            for uid in [c_id, s_ids["Hopes"], s_ids["100ft"]]:
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_24_receipt_generation_and_approval_gate(self):
        """QA Test: Sending to Admin generates receipt for Admin view; candidate sees receipt only after approval"""
        s_email = "receipt_gate_qa@wingrootech.com"
        with self.app.app_context():
            u = User.query.filter_by(email=s_email).first()
            if u:
                db.session.delete(u)
            db.session.commit()

        reg = self.client.post("/api/auth/register/", json={
            "full_name": "Receipt Gate QA",
            "email": s_email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876511122",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College",
            "department": "CSE",
            "course": "B.E",
            "project_name": "Full Stack Web Development",
            "duration": "1 Month Internship Program",
            "branch": "100ft",
            "internship_mode": "Offline",
            "gender": "MALE",
        })
        self.assertEqual(reg.status_code, 201)
        sid = reg.get_json()["user"]["id"]
        s_headers = {"Authorization": f"Bearer {reg.get_json()['access']}"}
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}

        # Before send-to-admin: Admin receipt 404, Student receipt 403
        self.assertEqual(self.client.get(f"/api/admin/students/{sid}/receipt/", headers=admin_headers).status_code, 404)
        self.assertEqual(self.client.get("/api/student/receipt/", headers=s_headers).status_code, 403)

        # Counseller sends with Rs. 300 Cash
        c_id, c_headers, _ = self._create_and_login_counseller("t24_c@wingrootech.com", "pass24", branch="100ft")
        send = self.client.post(
            f"/api/counseller/students/{sid}/send-to-admin/",
            json={"payment_method": "Cash", "payment_amount": "300"},
            headers=c_headers,
        )
        self.assertEqual(send.status_code, 200)
        rcp_no = send.get_json()["student"]["receipt_number"]
        self.assertTrue(rcp_no.startswith("WR-RCP-"))

        # Immediately after send: Admin can view PDF receipt, Candidate still blocked (403) until Admin approves
        admin_rcp = self.client.get(f"/api/admin/students/{sid}/receipt/", headers=admin_headers)
        self.assertEqual(admin_rcp.status_code, 200)
        self.assertEqual(admin_rcp.content_type, "application/pdf")
        self.assertTrue(admin_rcp.data.startswith(b"%PDF"))
        self.assertEqual(self.client.get("/api/student/receipt/", headers=s_headers).status_code, 403)

        # Admin approves -> Candidate receipt PDF unlocks!
        appr = self.client.post(f"/api/admin/students/{sid}/approve/", headers=admin_headers)
        self.assertEqual(appr.status_code, 200)
        stu_rcp = self.client.get("/api/student/receipt/", headers=s_headers)
        self.assertEqual(stu_rcp.status_code, 200)
        self.assertEqual(stu_rcp.content_type, "application/pdf")
        self.assertTrue(stu_rcp.data.startswith(b"%PDF"))

        # Cleanup
        with self.app.app_context():
            for uid in (sid, c_id):
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_25_consolidated_report_and_exports(self):
        """QA Test: Consolidated report computes totals and branch-wise amounts and exports CSV and PDF"""
        emails = ["rep_hopes_qa@wingrootech.com", "rep_100ft_qa@wingrootech.com"]
        with self.app.app_context():
            for em in emails:
                u = User.query.filter_by(email=em).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

        s_ids = []
        for em, br in [(emails[0], "Hopes"), (emails[1], "100ft")]:
            r = self.client.post("/api/auth/register/", json={
                "full_name": f"Report {br}",
                "email": em,
                "password": "QAPassword123!",
                "confirm_password": "QAPassword123!",
                "candidate_code": "wingroo",
                "mobile_number": "9876542222",
                "candidate_type": "COLLEGE_INTERN",
                "college_name": "PSG College",
                "department": "CSE",
                "course": "B.E",
                "project_name": "AI & ML",
                "duration": "1 Month Internship Program",
                "branch": br,
                "internship_mode": "Offline",
                "gender": "MALE",
            })
            self.assertEqual(r.status_code, 201)
            s_ids.append(r.get_json()["user"]["id"])

        c_id, c_headers, _ = self._create_and_login_counseller("t25_c@wingrootech.com", "pass25", branch="ALL")
        self.client.post(f"/api/counseller/students/{s_ids[0]}/send-to-admin/", json={"payment_method": "Cash", "payment_amount": "300"}, headers=c_headers)
        self.client.post(f"/api/counseller/students/{s_ids[1]}/send-to-admin/", json={"payment_method": "UPI", "payment_amount": "700"}, headers=c_headers)

        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        rep = self.client.get("/api/admin/reports/consolidated/", headers=admin_headers)
        self.assertEqual(rep.status_code, 200)
        rj = rep.get_json()
        self.assertGreaterEqual(rj["summary"]["cash_amount"], 300.0)
        self.assertGreaterEqual(rj["summary"]["upi_amount"], 700.0)
        self.assertGreaterEqual(rj["summary"]["total_amount_collected"], 1000.0)
        self.assertTrue(any(b["branch"] == "Hopes" and b["cash_amount"] >= 300.0 for b in rj["branch_wise"]))

        # Name-wise filter on consolidated report
        rep_name = self.client.get("/api/admin/reports/consolidated/?search=Report%20Hopes", headers=admin_headers)
        self.assertEqual(rep_name.status_code, 200)
        rnj = rep_name.get_json()
        self.assertEqual(rnj["summary"]["total_candidates"], 1)
        self.assertEqual(rnj["summary"]["cash_amount"], 300.0)
        self.assertEqual(rnj["summary"]["upi_amount"], 0.0)

        csv_res = self.client.get("/api/admin/reports/consolidated/export/?format=csv", headers=admin_headers)
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.content_type)
        self.assertIn(b"BRANCH-WISE REPORT", csv_res.data)

        pdf_res = self.client.get("/api/admin/reports/consolidated/export/?format=pdf", headers=admin_headers)
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.content_type, "application/pdf")
        self.assertTrue(pdf_res.data.startswith(b"%PDF"))

        with self.app.app_context():
            for sid in [*s_ids, c_id]:
                u = User.query.filter_by(id=sid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_26_three_stage_status_lifecycle(self):
        """QA Test: Candidate transitions cleanly REGISTERED -> IN_PROGRESS (appointment letter) -> CERTIFICATE_ISSUED"""
        email = "lifecycle_3stage_qa@wingrootech.com"
        with self.app.app_context():
            u = User.query.filter_by(email=email).first()
            if u:
                db.session.delete(u)
            db.session.commit()

        reg = self.client.post("/api/auth/register/", json={
            "full_name": "Three Stage QA",
            "email": email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876598765",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "PSG College",
            "department": "CSE",
            "course": "B.E",
            "project_name": "AI & ML",
            "duration": "1 Month Internship Program",
            "branch": "100ft",
            "start_date": "2026-12-01",
            "internship_mode": "Offline",
            "gender": "MALE",
        })
        self.assertEqual(reg.status_code, 201)
        sid = reg.get_json()["user"]["id"]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}

        # 1. Initially REGISTERED
        d1 = self.client.get(f"/api/admin/students/{sid}/", headers=admin_headers).get_json()
        self.assertEqual(d1["status"], "REGISTERED")
        iid = d1["internship_id"]

        # 2. Counseller sends -> Admin approves & sends Appointment Letter -> IN_PROGRESS
        c_id, c_headers, _ = self._create_and_login_counseller("t26_c@wingrootech.com")
        self.client.post(f"/api/counseller/students/{sid}/send-to-admin/", json={"payment_method": "UPI", "payment_amount": "500"}, headers=c_headers)
        appr = self.client.post(f"/api/admin/students/{sid}/approve/", headers=admin_headers)
        self.assertEqual(appr.status_code, 200)
        self.assertEqual(appr.get_json()["student"]["status"], "IN_PROGRESS")

        in_prog_list = self.client.get(f"/api/admin/students/?status=IN_PROGRESS&search={email}", headers=admin_headers).get_json()
        self.assertEqual(in_prog_list["count"], 1)

        # 3. Set end date + generate certificate -> CERTIFICATE_ISSUED
        ed = self.client.patch(f"/api/admin/internships/{iid}/end-date/", json={"end_date": "2026-12-30"}, headers=admin_headers)
        self.assertEqual(ed.status_code, 200)
        gen = self.client.post(f"/api/admin/certificates/generate/{iid}/", headers=admin_headers)
        self.assertEqual(gen.status_code, 201)

        d3 = self.client.get(f"/api/admin/students/{sid}/", headers=admin_headers).get_json()
        self.assertEqual(d3["status"], "CERTIFICATE_ISSUED")

        cert_list = self.client.get(f"/api/admin/students/?status=CERTIFICATE_ISSUED&search={email}", headers=admin_headers).get_json()
        self.assertEqual(cert_list["count"], 1)

        # Cleanup
        with self.app.app_context():
            for uid in (sid, c_id):
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_27_iie_candidate_intern_no_fee_payment(self):
        """QA Test: Selecting 'IIE Candidate Intern' auto-sets Amount to 'Not needed', unlocks Admin, and renders PDFs cleanly"""
        email = "iie_intern_qa@wingrootech.com"
        with self.app.app_context():
            u = User.query.filter_by(email=email).first()
            if u:
                db.session.delete(u)
            db.session.commit()

        reg = self.client.post("/api/auth/register/", json={
            "full_name": "IIE Candidate Intern QA",
            "email": email,
            "password": "QAPassword123!",
            "confirm_password": "QAPassword123!",
            "candidate_code": "wingroo",
            "mobile_number": "9876541111",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "IIE Institute",
            "department": "CSE",
            "course": "B.E",
            "project_name": "AI & ML",
            "duration": "1 Month Internship Program",
            "branch": "Hopes",
            "internship_mode": "Offline",
            "gender": "FEMALE",
        })
        self.assertEqual(reg.status_code, 201)
        sid = reg.get_json()["user"]["id"]

        c_id, c_headers, _ = self._create_and_login_counseller("t27_c@wingrootech.com", branch="Hopes")

        # Select IIE Candidate Intern radio -> payment_amount auto-set to 'Not needed'
        pm_res = self.client.patch(
            f"/api/counseller/students/{sid}/payment/",
            json={"payment_method": "IIE Candidate Intern"},
            headers=c_headers,
        )
        self.assertEqual(pm_res.status_code, 200)
        self.assertEqual(pm_res.get_json()["student"]["payment_method"], "IIE Candidate Intern")
        self.assertEqual(pm_res.get_json()["student"]["payment_amount"], "Not needed")

        # Send to Admin succeeds without numeric amount
        send_res = self.client.post(
            f"/api/counseller/students/{sid}/send-to-admin/",
            json={"payment_method": "IIE Candidate Intern"},
            headers=c_headers,
        )
        self.assertEqual(send_res.status_code, 200)
        self.assertTrue(send_res.get_json()["student"]["sent_to_admin"])
        self.assertEqual(send_res.get_json()["student"]["payment_amount"], "Not needed")

        # Admin receipt PDF & Consolidated PDF export both render cleanly without crashing on 'Not needed'
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        rcp = self.client.get(f"/api/admin/students/{sid}/receipt/", headers=admin_headers)
        self.assertEqual(rcp.status_code, 200)
        self.assertTrue(rcp.data.startswith(b"%PDF"))

        rep_pdf = self.client.get(f"/api/admin/reports/consolidated/export/?format=pdf&search={email}", headers=admin_headers)
        self.assertEqual(rep_pdf.status_code, 200)
        self.assertTrue(rep_pdf.data.startswith(b"%PDF"))

        with self.app.app_context():
            for uid in (sid, c_id):
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_28_legacy_data_and_receipt_logo_layout(self):
        """
        Verify existing pre-update records auto-backfill missing receipt_number,
        normalize legacy statuses / branches, and render the Wingroo logo + full
        candidate details aligned cleanly from the sheet midpoint.
        """
        from datetime import date, datetime
        from io import BytesIO
        import uuid
        from pypdf import PdfReader

        suffix = uuid.uuid4().hex[:6]
        email = f"legacy_compat_{suffix}@wingroo-test.local"
        reg_no = f"LEG-{suffix}"

        with self.app.app_context():
            user = User(
                email=email,
                full_name="Legacy Candidate Fullname",
                role="STUDENT",
                is_active=True,
            )
            user.set_password("Pass@123")
            db.session.add(user)
            db.session.flush()

            prof = StudentProfile(
                user_id=user.id,
                candidate_type="COLLEGE_INTERN",
                register_number=reg_no,
                gender="Male",
                mobile_number="9876500112",
                college_name="Dr. N.G.P Institute of Technology",
                department="Computer Science and Engineering",
                course="B.E CSE",
                branch=None,  # Legacy blank branch should match '100ft'
                internship_mode="Offline",
                duration="15_DAYS",
            )
            db.session.add(prof)
            intern = Internship(
                student_id=user.id,
                project_name="Full Stack Web Development",
                branch=None,
                duration="15_DAYS",
                internship_mode="Offline",
                start_date=date(2026, 11, 1),
                end_date=date(2026, 11, 15),
                status="APPROVED",  # Legacy status
                payment_method="Cash",
                payment_amount="300",
                sent_to_admin=True,
                sent_to_admin_at=datetime(2026, 11, 1, 10, 0, 0),
                receipt_number=None,  # Legacy missing receipt number
                counseller_name="Legacy Counseller",
            )
            db.session.add(intern)
            db.session.commit()
            sid = user.id

        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}

        # 1) Listing in admin candidates should find legacy branch='' under 100ft and backfill receipt_number
        list_res = self.client.get(f"/api/admin/students/?branch=100FT&search={reg_no}", headers=admin_headers)
        self.assertEqual(list_res.status_code, 200)
        rows = list_res.get_json()["results"]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["receipt_number"].startswith("WR-RCP-"))
        self.assertEqual(rows[0]["branch"], "100ft")
        self.assertEqual(rows[0]["status"], "IN_PROGRESS")

        # 2) Admin receipt endpoint renders valid PDF containing logo XObject and complete candidate details
        rcp = self.client.get(f"/api/admin/students/{sid}/receipt/", headers=admin_headers)
        self.assertEqual(rcp.status_code, 200)
        reader = PdfReader(BytesIO(rcp.data))
        page = reader.pages[0]
        text = page.extract_text() or ""
        self.assertGreater(len(page.images), 0, "Expected Wingroo logo image in receipt PDF")
        for expected_fragment in (
            "Candidate Category",
            "Register Number",
            "Gender",
            "Mobile Number",
            "Department / Course",
            "Mode & Schedule",
            "9876500112",
            "Computer Science and Engineering",
            "Legacy Candidate Fullname",
        ):
            self.assertIn(expected_fragment, text)

        # 3) Student login can also access /api/student/receipt/ for legacy APPROVED + sent_to_admin record
        login_res = self.client.post("/api/auth/login/", json={"email": email, "password": "Pass@123"})
        self.assertEqual(login_res.status_code, 200)
        s_token = login_res.get_json()["access"]
        s_rcp = self.client.get("/api/student/receipt/", headers={"Authorization": f"Bearer {s_token}"})
        self.assertEqual(s_rcp.status_code, 200)
        self.assertTrue(s_rcp.data.startswith(b"%PDF"))

        with self.app.app_context():
            u = User.query.filter_by(id=sid).first()
            if u:
                db.session.delete(u)
            db.session.commit()

    def test_29_website_forms_isolated_from_cert_candidates(self):
        """
        Main website forms (/api/auth/candidate-register/, /api/internship, /api/events/register,
        forgot-password lookup) must ONLY sync to Google Sheets and lead tables — NEVER enter
        Certificate & Verification Candidates. Only /api/auth/register/ adds Candidates.
        """
        import uuid
        from unittest.mock import patch

        suffix = uuid.uuid4().hex[:6]
        site_email = f"web_only_{suffix}@wingroo-test.local"
        lead_email = f"web_intern_{suffix}@wingroo-test.local"
        evt_email = f"web_evt_{suffix}@wingroo-test.local"
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}

        sheet_calls = []

        class SyncThread:
            def __init__(self, target=None, args=(), **kwargs):
                self._target = target
                self._args = args
            def start(self):
                if self._target:
                    self._target(*self._args)

        def fake_post(payload):
            sheet_calls.append(payload)
            return True, "mocked"

        with patch("services.google_sheets.post_to_google_sheet", side_effect=fake_post), \
             patch("services.google_sheets.threading.Thread", SyncThread), \
             patch("services.email_service.async_send_lead_notification"):

            # 1) Main website StudentPortal signup -> role=WEBSITE, NO StudentProfile/Internship, sheet updated
            reg_site = self.client.post("/api/auth/candidate-register/", json={
                "full_name": "Website Only User",
                "email": site_email,
                "password": "WebUser123!",
                "confirm_password": "WebUser123!",
                "phone": "9876540001",
                "college": "Website College",
            })
            self.assertEqual(reg_site.status_code, 201)
            self.assertEqual(reg_site.get_json()["user"]["role"], "WEBSITE")

            # 2) Main website Internship Application & Event Registration -> sheet updated, NOT in Candidates
            app_res = self.client.post("/api/internship/", json={
                "name": "Main Site Intern Lead",
                "email": lead_email,
                "phone": "9876540002",
                "college": "Lead College",
                "course": "CSE",
                "technology": "Data Science",
            })
            self.assertEqual(app_res.status_code, 201)

            evt_res = self.client.post("/api/events/register", json={
                "name": "Main Site Event Lead",
                "email": evt_email,
                "phone": "9876540003",
                "college": "Event College",
                "event_title": "AI Summit",
            })
            self.assertEqual(evt_res.status_code, 201)

        # Spreadsheet received all 3 main-website submissions in 'Internship lead'
        self.assertEqual(len(sheet_calls), 3)
        for payload in sheet_calls:
            self.assertEqual(payload["sheet_name"], "Internship lead")

        # 3) Forgot password on main website lead creates WEBSITE user only, NOT Candidate
        fp_res = self.client.post("/api/auth/forgot-password/", json={"email": lead_email})
        self.assertEqual(fp_res.status_code, 200)

        # None of these emails appear in Admin Candidates, Counseller Candidates, or Consolidated Report
        for em in (site_email, lead_email, evt_email):
            res_list = self.client.get(f"/api/admin/students/?search={em}", headers=admin_headers).get_json()
            self.assertEqual(res_list["count"], 0, f"{em} leaked into Admin Candidates!")
            rep_res = self.client.get(f"/api/admin/reports/consolidated/?search={em}", headers=admin_headers).get_json()
            self.assertEqual(rep_res["summary"]["total_candidates"], 0, f"{em} leaked into Consolidated Report!")

        with self.app.app_context():
            for em in (site_email, lead_email):
                u = User.query.filter_by(email=em).first()
                self.assertIsNotNone(u)
                self.assertEqual(u.role, "WEBSITE")
                self.assertIsNone(u.profile)
                self.assertIsNone(u.internship)

        # 4) Only registering directly in Certificate & Verification (/api/auth/register/) promotes user to Candidate
        with patch("services.google_sheets.post_to_google_sheet", side_effect=fake_post), \
             patch("services.google_sheets.threading.Thread", SyncThread), \
             patch("services.email_service.async_send_lead_notification"):
            cert_reg = self.client.post("/api/auth/register/", json={
                "full_name": "Website Only User",
                "email": site_email,
                "password": "WebUser123!",
                "confirm_password": "WebUser123!",
                "candidate_code": "wingroo",
                "mobile_number": "9876540001",
                "candidate_type": "COLLEGE_INTERN",
                "college_name": "Website College",
                "department": "CSE",
                "course": "B.E",
                "project_name": "AI & ML",
                "duration": "15 Days Internship Program",
                "branch": "100ft",
                "internship_mode": "Offline",
                "gender": "MALE",
            })
        self.assertEqual(cert_reg.status_code, 201)
        self.assertEqual(cert_reg.get_json()["user"]["role"], "STUDENT")
        self.assertEqual(sheet_calls[-1]["sheet_name"], "Student Registration")

        res_after = self.client.get(f"/api/admin/students/?search={site_email}", headers=admin_headers).get_json()
        self.assertEqual(res_after["count"], 1)

        with self.app.app_context():
            for em in (site_email, lead_email):
                u = User.query.filter_by(email=em).first()
                if u:
                    db.session.delete(u)
            db.session.commit()
            try:
                from database import get_db_connection
                conn, db_type = get_db_connection()
                ph = "%s" if db_type == "mysql" else "?"
                cur = conn.cursor()
                cur.execute(f"DELETE FROM internship_applications WHERE email = {ph}", (lead_email,))
                cur.execute(f"DELETE FROM event_registrations WHERE email = {ph}", (evt_email,))
                conn.commit()
                conn.close()
            except Exception:
                pass

    def test_30_counseller_email_priority_enddate_and_leads(self):
        """
        QA Test for 6 updates:
        1) Counseller dedicated contact_email + credentials/password email delivery
        2) APPOINTMENT_ISSUED status filter in Admin & Counseller
        3) Priority-wise candidate sorting (REGISTERED -> IN_PROGRESS -> CERTIFICATE_ISSUED)
        4) Counseller sets end_date + Send to Admin -> enables Admin Certificate Generation
        5) Counseller Website Leads tab CRUD (FOLLOW_UP, NOT_INTERESTED, CONVERTED)
        """
        import uuid
        from unittest.mock import patch
        from models import WebsiteLeadTracking

        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_username = f"counseller_{suffix}"
        c_mail = f"counseller_mail_{suffix}@wingrootech.com"
        sent_creds = []

        def fake_creds(payload):
            sent_creds.append(payload)

        # 1. Create Counseller with separate username & contact_email
        with patch("services.email_service.async_send_counseller_credentials", side_effect=fake_creds):
            c_res = self.client.post("/api/admin/counsellors/", json={
                "full_name": "Kiran Counseller",
                "email": c_username,
                "contact_email": c_mail,
                "password": "CounsPass99!",
                "branch": "100ft",
                "phone": "9876543210",
            }, headers=admin_headers)
        self.assertEqual(c_res.status_code, 201)
        c_id = c_res.get_json()["counseller"]["id"]
        self.assertEqual(c_res.get_json()["counseller"]["contact_email"], c_mail)
        self.assertEqual(len(sent_creds), 1)
        self.assertEqual(sent_creds[0]["contact_email"], c_mail)
        self.assertEqual(sent_creds[0]["username"], c_username)
        self.assertEqual(sent_creds[0]["password"], "CounsPass99!")

        # Counseller can log in with contact_email or username
        clog = self.client.post("/api/auth/login/", json={"email": c_mail, "password": "CounsPass99!"})
        self.assertEqual(clog.status_code, 200)
        c_headers = {"Authorization": f"Bearer {clog.get_json()['access']}"}

        # Register 3 candidates to test priority order & Counseller end_date -> Admin cert generation
        tag = f"prio_{suffix}"
        s_ids = []
        for idx in range(3):
            reg = self.client.post("/api/auth/register/", json={
                "full_name": f"Prio {idx} {tag}",
                "email": f"{tag}_{idx}@wingroo-test.local",
                "password": "Pass@1234",
                "confirm_password": "Pass@1234",
                "candidate_code": "wingroo",
                "mobile_number": f"987650010{idx}",
                "candidate_type": "COLLEGE_INTERN",
                "college_name": "PSG Tech",
                "department": "CSE",
                "course": "B.E",
                "project_name": "AI & ML",
                "duration": "15 Days Internship Program",
                "branch": "100ft",
                "start_date": "2026-12-01",
                "internship_mode": "Offline",
                "gender": "MALE",
            })
            self.assertEqual(reg.status_code, 201)
            s_ids.append(reg.get_json()["user"]["id"])

        # Promote s_ids[0] -> CERTIFICATE_ISSUED via Counseller end_date + Send to Admin -> Admin Approve -> Admin Generate Cert
        send0 = self.client.post(f"/api/counseller/students/{s_ids[0]}/send-to-admin/", json={
            "payment_method": "UPI",
            "payment_amount": "500",
            "end_date": "2026-12-15",
        }, headers=c_headers)
        self.assertEqual(send0.status_code, 200)
        self.assertEqual(send0.get_json()["student"]["end_date"], "2026-12-15")
        iid0 = send0.get_json()["student"]["internship_id"]

        self.assertEqual(self.client.post(f"/api/admin/students/{s_ids[0]}/approve/", headers=admin_headers).status_code, 200)
        # Generate certificate directly using Counseller's end_date without Admin end-date PATCH
        gen0 = self.client.post(f"/api/admin/certificates/generate/{iid0}/", headers=admin_headers)
        self.assertEqual(gen0.status_code, 201)

        # Promote s_ids[1] -> IN_PROGRESS (Appointment Issued)
        self.client.post(f"/api/counseller/students/{s_ids[1]}/send-to-admin/", json={
            "payment_method": "Cash",
            "payment_amount": "300",
        }, headers=c_headers)
        self.assertEqual(self.client.post(f"/api/admin/students/{s_ids[1]}/approve/", headers=admin_headers).status_code, 200)
        # s_ids[2] remains REGISTERED (Pending Approval)

        # 2. Verify APPOINTMENT_ISSUED status filter in both Admin & Counseller
        adm_appt = self.client.get(f"/api/admin/students/?status=APPOINTMENT_ISSUED&search={tag}", headers=admin_headers).get_json()
        self.assertEqual(adm_appt["count"], 1)
        self.assertEqual(adm_appt["results"][0]["id"], s_ids[1])
        cns_appt = self.client.get(f"/api/counseller/students/?status=APPOINTMENT_ISSUED&search={tag}", headers=c_headers).get_json()
        self.assertEqual(cns_appt["count"], 1)
        self.assertEqual(cns_appt["results"][0]["id"], s_ids[1])

        # 3. Verify priority order: Pending Approval (REGISTERED) -> IN_PROGRESS -> CERTIFICATE_ISSUED
        ordered = self.client.get(f"/api/admin/students/?search={tag}", headers=admin_headers).get_json()["results"]
        self.assertEqual([r["status"] for r in ordered], ["REGISTERED", "IN_PROGRESS", "CERTIFICATE_ISSUED"])

        # 4. Verify Counseller Website Leads endpoint (Follow Up / Not Interested / Converted)
        lead_email = f"cns_lead_{suffix}@wingroo-test.local"
        lead_res = self.client.post("/api/internship/", json={
            "name": f"Website Lead {suffix}",
            "email": lead_email,
            "phone": "9876541111",
            "college": "CIT",
            "course": "IT",
            "technology": "Cloud Computing",
        })
        self.assertEqual(lead_res.status_code, 201)
        lead_id = lead_res.get_json()["application_id"]

        leads_list = self.client.get(f"/api/counseller/leads/?search={lead_email}", headers=c_headers)
        self.assertEqual(leads_list.status_code, 200)
        self.assertEqual(leads_list.get_json()["count"], 1)

        # Follow Up requires date + notes
        bad_fu = self.client.put(f"/api/counseller/leads/INTERNSHIP/{lead_id}/", json={"status": "FOLLOW_UP"}, headers=c_headers)
        self.assertEqual(bad_fu.status_code, 400)
        ok_fu = self.client.put(f"/api/counseller/leads/INTERNSHIP/{lead_id}/", json={
            "status": "FOLLOW_UP",
            "followup_date": "2026-12-20",
            "notes": "Call back after semester exams",
        }, headers=c_headers)
        self.assertEqual(ok_fu.status_code, 200)
        self.assertEqual(ok_fu.get_json()["lead"]["status"], "FOLLOW_UP")

        # Not Interested requires reason/notes
        bad_ni = self.client.put(f"/api/counseller/leads/INTERNSHIP/{lead_id}/", json={"status": "NOT_INTERESTED"}, headers=c_headers)
        self.assertEqual(bad_ni.status_code, 400)
        ok_ni = self.client.put(f"/api/counseller/leads/INTERNSHIP/{lead_id}/", json={
            "status": "NOT_INTERESTED",
            "notes": "Joined elsewhere",
        }, headers=c_headers)
        self.assertEqual(ok_ni.status_code, 200)

        # Converted saves cleanly
        ok_conv = self.client.put(f"/api/counseller/leads/INTERNSHIP/{lead_id}/", json={
            "status": "CONVERTED",
        }, headers=c_headers)
        self.assertEqual(ok_conv.status_code, 200)
        self.assertEqual(ok_conv.get_json()["lead"]["status"], "CONVERTED")

        # Cleanup
        with self.app.app_context():
            for uid in [*s_ids, c_id]:
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            WebsiteLeadTracking.query.filter_by(source_type="INTERNSHIP", source_id=lead_id).delete()
            db.session.commit()
            try:
                from database import get_db_connection
                conn, db_type = get_db_connection()
                ph = "%s" if db_type == "mysql" else "?"
                cur = conn.cursor()
                cur.execute(f"DELETE FROM internship_applications WHERE id = {ph}", (lead_id,))
                conn.commit()
                conn.close()
            except Exception:
                pass

    def test_31_segmented_leads_admin_client_sync_and_optional_rollno(self):
        """
        QA Test:
        1) Counseller Leads splits into Job Application, Internship Leads, Contact Enquiry (Internship), Event
        2) Admin Leads shares all 4 segments + exclusive Client Enquiry (Project/Client)
        3) Updates in Counseller sync seamlessly to Admin Leads
        4) Certificate & Verification registration succeeds without register_number (optional Roll No)
        """
        import uuid
        from models import WebsiteLeadTracking
        from database import get_db_connection

        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t31_c_{suffix}@wingrootech.com", "pass31")

        # 1. Create 1 lead per segment
        job_res = self.client.post("/api/careers/apply", json={
            "name": f"Job Lead {suffix}",
            "email": f"job_{suffix}@wingroo-test.local",
            "phone": "9876541001",
            "experience_level": "Fresher",
            "technologies": ["Python", "React"],
            "resume_url": "/uploads/test_resume.pdf",
        })
        self.assertEqual(job_res.status_code, 201)
        job_id = job_res.get_json()["application_id"]

        int_res = self.client.post("/api/internship/", json={
            "name": f"Int Lead {suffix}",
            "email": f"int_{suffix}@wingroo-test.local",
            "phone": "9876541002",
            "college": "PSG",
            "course": "CSE",
            "technology": "AI",
        })
        self.assertEqual(int_res.status_code, 201)
        int_id = int_res.get_json()["application_id"]

        evt_res = self.client.post("/api/events/register", json={
            "name": f"Evt Lead {suffix}",
            "email": f"evt_{suffix}@wingroo-test.local",
            "phone": "9876541003",
            "college": "CIT",
            "event_title": "AI Workshop",
        })
        self.assertEqual(evt_res.status_code, 201)
        evt_id = evt_res.get_json()["registration_id"]

        # Insert 2 contact enquiries directly: 1 Internship Contact Enquiry & 1 Project Client Enquiry
        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        cur.execute(
            f"INSERT INTO contacts (name, email, phone, subject, message) VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
            (f"Contact Int {suffix}", f"cint_{suffix}@wingroo-test.local", "+91 9876541004", "Internship", "Need internship info"),
        )
        c_int_id = cur.lastrowid
        cur.execute(
            f"INSERT INTO contacts (name, email, phone, subject, message) VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
            (f"Client Prj {suffix}", f"cprj_{suffix}@wingroo-test.local", "+91 9876541005", "Project", "Need custom web app"),
        )
        c_prj_id = cur.lastrowid
        conn.commit()
        conn.close()

        # 2. Verify Counseller segmented tabs exclude BOTH JOB and CLIENT_ENQUIRY
        c_job_blocked = self.client.get(f"/api/counseller/leads/?tab=JOB&search={suffix}", headers=c_headers).get_json()
        self.assertEqual(c_job_blocked["count"], 0)
        self.assertNotIn("JOB", c_job_blocked["tab_counts"])
        self.assertNotIn("CLIENT_ENQUIRY", c_job_blocked["tab_counts"])
        self.assertEqual(
            self.client.put(f"/api/counseller/leads/JOB/{job_id}/", json={"status": "CONVERTED"}, headers=c_headers).status_code,
            403,
        )

        c_con = self.client.get(f"/api/counseller/leads/?tab=CONTACT&search={suffix}", headers=c_headers).get_json()
        self.assertEqual(c_con["count"], 1)
        self.assertEqual(c_con["results"][0]["source_id"], c_int_id)

        c_cli_blocked = self.client.get(f"/api/counseller/leads/?tab=CLIENT_ENQUIRY&search={suffix}", headers=c_headers).get_json()
        self.assertEqual(c_cli_blocked["count"], 0)
        self.assertEqual(
            self.client.put(f"/api/counseller/leads/CLIENT_ENQUIRY/{c_prj_id}/", json={"status": "CONVERTED"}, headers=c_headers).status_code,
            403,
        )

        # 3. Counseller updates INTERNSHIP lead to FOLLOW_UP -> immediately visible in Admin Leads
        fu_res = self.client.put(f"/api/counseller/leads/INTERNSHIP/{int_id}/", json={
            "status": "FOLLOW_UP",
            "followup_date": "2026-12-25",
            "notes": "Call candidate tomorrow",
        }, headers=c_headers)
        self.assertEqual(fu_res.status_code, 200)

        adm_int = self.client.get(f"/api/admin/leads/?tab=INTERNSHIP&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual(adm_int["count"], 1)
        self.assertEqual(adm_int["results"][0]["status"], "FOLLOW_UP")
        self.assertEqual(adm_int["results"][0]["followup_date"], "2026-12-25")
        self.assertEqual(adm_int["results"][0]["notes"], "Call candidate tomorrow")

        # Admin sees JOB tab & CLIENT_ENQUIRY tab
        adm_job = self.client.get(f"/api/admin/leads/?tab=JOB&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual(adm_job["count"], 1)
        self.assertEqual(adm_job["results"][0]["source_type"], "JOB")
        self.assertIn("JOB", adm_job["tab_counts"])

        adm_cli = self.client.get(f"/api/admin/leads/?tab=CLIENT_ENQUIRY&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual(adm_cli["count"], 1)
        self.assertEqual(adm_cli["results"][0]["source_id"], c_prj_id)
        self.assertIn("CLIENT_ENQUIRY", adm_cli["tab_counts"])

        # 4. Registration without register_number succeeds cleanly (optional Roll No)
        opt_email = f"opt_roll_{suffix}@wingroo-test.local"
        reg_opt = self.client.post("/api/auth/register/", json={
            "full_name": "Optional RollNo User",
            "email": opt_email,
            "password": "Pass@1234",
            "confirm_password": "Pass@1234",
            "candidate_code": "wingroo",
            "mobile_number": "9876500222",
            "candidate_type": "COLLEGE_INTERN",
            "college_name": "KCT",
            "department": "IT",
            "course": "B.Tech",
            "register_number": "",
            "project_name": "Gen AI",
            "duration": "15 Days Internship Program",
            "branch": "100ft",
            "internship_mode": "Offline",
            "gender": "FEMALE",
        })
        self.assertEqual(reg_opt.status_code, 201)
        opt_sid = reg_opt.get_json()["user"]["id"]
        self.assertTrue(reg_opt.get_json()["user"]["register_number"].startswith("WIN-"))

        # Cleanup
        with self.app.app_context():
            for uid in (opt_sid, c_id):
                u = User.query.filter_by(id=uid).first()
                if u:
                    db.session.delete(u)
            WebsiteLeadTracking.query.filter(WebsiteLeadTracking.source_id.in_([job_id, int_id, evt_id, c_int_id, c_prj_id])).delete(synchronize_session=False)
            db.session.commit()
        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        cur.execute(f"DELETE FROM job_applications WHERE id = {ph}", (job_id,))
        cur.execute(f"DELETE FROM internship_applications WHERE id = {ph}", (int_id,))
        cur.execute(f"DELETE FROM event_registrations WHERE id = {ph}", (evt_id,))
        cur.execute(f"DELETE FROM contacts WHERE id IN ({ph}, {ph})", (c_int_id, c_prj_id))
        conn.commit()
        conn.close()

    def test_32_leads_filters_branch_analytics_and_legacy_updates(self):
        """
        QA Test:
        1) Leads filters (branch, status, start_date, end_date, search) work on Counseller & Admin
        2) Legacy pre-existing leads without tracking rows load & update cleanly
        3) Admin-only branch_analytics calculates per-branch totals & conversion/rejection %
           while Counseller response omits branch_analytics
        4) Separation guarantee intact: website leads never enter Candidates; Cert Register never enters Leads
        """
        import uuid
        from models import WebsiteLeadTracking
        from database import get_db_connection

        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t32_c_{suffix}@wingrootech.com", "pass32", branch="100ft")

        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        # Insert 3 legacy-style internship application rows on distinct dates
        cur.execute(
            f"INSERT INTO internship_applications (name, email, phone, college, course, year, internship_type, technology, message, status, created_at) VALUES ({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})",
            (f"Prev Lead 1 {suffix}", f"p1_{suffix}@wingroo-test.local", "9876542001", "PSG", "CSE", "3rd", "College Internship", "AI", "msg", "Under Review", "2026-12-10 10:00:00"),
        )
        p1_id = cur.lastrowid
        cur.execute(
            f"INSERT INTO internship_applications (name, email, phone, college, course, year, internship_type, technology, message, status, created_at) VALUES ({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})",
            (f"Prev Lead 2 {suffix}", f"p2_{suffix}@wingroo-test.local", "9876542002", "CIT", "IT", "3rd", "College Internship", "AWS", "msg", "In Discussion", "2026-12-11 10:00:00"),
        )
        p2_id = cur.lastrowid
        cur.execute(
            f"INSERT INTO internship_applications (name, email, phone, college, course, year, internship_type, technology, message, status, created_at) VALUES ({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})",
            (f"Prev Lead 3 {suffix}", f"p3_{suffix}@wingroo-test.local", "9876542003", "KCT", "ECE", "3rd", "College Internship", "ML", "msg", "Under Review", "2026-12-12 10:00:00"),
        )
        p3_id = cur.lastrowid
        conn.commit()
        conn.close()

        # Counseller updates legacy leads with branches and statuses
        self.assertEqual(
            self.client.put(f"/api/counseller/leads/INTERNSHIP/{p1_id}/", json={"status": "CONVERTED", "branch": "100ft"}, headers=c_headers).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(f"/api/counseller/leads/INTERNSHIP/{p2_id}/", json={"status": "NOT_INTERESTED", "branch": "100ft", "notes": "Fee issue"}, headers=c_headers).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(f"/api/counseller/leads/INTERNSHIP/{p3_id}/", json={"status": "FOLLOW_UP", "branch": "Hopes", "followup_date": "2026-12-28", "notes": "Call again"}, headers=c_headers).status_code,
            200,
        )

        # 1. Verify filters (branch, status, start_date, end_date) + branch-scoped Counseller vs Admin
        a_filtered = self.client.get(f"/api/admin/leads/?tab=INTERNSHIP&branch=Hopes&status=FOLLOW_UP&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual(a_filtered["count"], 1)
        self.assertEqual(a_filtered["results"][0]["source_id"], p3_id)

        c_filtered = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&branch=100ft&status=NOT_INTERESTED&search={suffix}", headers=c_headers).get_json()
        self.assertEqual(c_filtered["count"], 1)
        self.assertEqual(c_filtered["results"][0]["source_id"], p2_id)
        self.assertNotIn("branch_analytics", c_filtered)

        c_date = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&start_date=2026-12-11&end_date=2026-12-11&search={suffix}", headers=c_headers).get_json()
        self.assertEqual(c_date["count"], 1)
        self.assertEqual(c_date["results"][0]["source_id"], p2_id)

        # 2. Verify Admin branch_analytics calculates exact branch counts & percentages
        a_res = self.client.get(f"/api/admin/leads/?tab=INTERNSHIP&search={suffix}", headers=admin_headers).get_json()
        self.assertIn("branch_analytics", a_res)
        by_b = {b["branch"]: b for b in a_res["branch_analytics"]}
        self.assertEqual(by_b["100ft"]["total"], 2)
        self.assertEqual(by_b["100ft"]["converted_count"], 1)
        self.assertEqual(by_b["100ft"]["converted_pct"], 50.0)
        self.assertEqual(by_b["100ft"]["not_interested_count"], 1)
        self.assertEqual(by_b["100ft"]["not_interested_pct"], 50.0)
        self.assertEqual(by_b["Hopes"]["total"], 1)
        self.assertEqual(by_b["Hopes"]["follow_up_count"], 1)
        self.assertEqual(by_b["Hopes"]["follow_up_pct"], 100.0)

        # 3. Verify separation still holds: p1..p3 are NOT in Candidates
        cand_check = self.client.get(f"/api/admin/students/?search={suffix}", headers=admin_headers).get_json()
        self.assertEqual(cand_check["count"], 0)

        # Cleanup
        with self.app.app_context():
            u = User.query.filter_by(id=c_id).first()
            if u:
                db.session.delete(u)
            WebsiteLeadTracking.query.filter(WebsiteLeadTracking.source_id.in_([p1_id, p2_id, p3_id])).delete(synchronize_session=False)
            db.session.commit()
        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        cur.execute(f"DELETE FROM internship_applications WHERE id IN ({ph}, {ph}, {ph})", (p1_id, p2_id, p3_id))
        conn.commit()
        conn.close()

    def test_33_re_register_clears_stale_end_date_and_prevents_dates_ordered_error(self):
        """
        Regression test for MariaDB CHECK constraint `internship_dates_ordered`:
        - Re-registering an existing candidate with a newer start_date and no end_date clears stale end_date.
        - Admin edit & Counseller end_date reject end_date <= start_date with HTTP 400 cleanly.
        """
        import time
        from models import db, User, Internship
        suffix = int(time.time() * 1000) % 1000000
        email = f"rereg_dates_{suffix}@wingroo.in"
        reg_no = f"REGDT{suffix}"
        pw = "TestPass123"
        expected_code = self.app.config.get("CANDIDATE_REGISTRATION_CODE", "wingroo")

        # 1. Initial registration with 2026-12-15 -> 2026-12-16
        r1 = self.client.post("/api/auth/register/", json={
            "email": email,
            "full_name": "ReRegister Student",
            "password": pw,
            "confirm_password": pw,
            "candidate_code": expected_code,
            "register_number": reg_no,
            "start_date": "2026-12-15",
            "end_date": "2026-12-16",
            "mobile_number": "9000012345",
            "college_name": "Test College",
            "department": "CSE",
            "course": "B.E",
        })
        self.assertEqual(r1.status_code, 201, r1.get_data(as_text=True))
        uid = r1.get_json()["user"]["id"]

        # 2. Re-register same student with newer start_date (2026-12-17) and no end_date
        r2 = self.client.post("/api/auth/register/", json={
            "email": email,
            "full_name": "ReRegister Student",
            "password": pw,
            "confirm_password": pw,
            "candidate_code": expected_code,
            "register_number": reg_no,
            "start_date": "2026-12-17",
            "mobile_number": "9000012345",
            "college_name": "Test College",
            "department": "CSE",
            "course": "B.E",
        })
        self.assertEqual(r2.status_code, 201, r2.get_data(as_text=True))

        with self.app.app_context():
            intern = Internship.query.filter_by(student_id=uid).first()
            self.assertIsNotNone(intern)
            self.assertEqual(intern.start_date.isoformat(), "2026-12-17")
            self.assertIsNone(intern.end_date)
            self.assertEqual(intern.status, "REGISTERED")

        # 3. Admin PUT with end_date == start_date must return 400 (not 500 constraint error)
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        r_bad = self.client.put(
            f"/api/admin/students/{uid}/",
            json={"start_date": "2026-12-17", "end_date": "2026-12-17"},
            headers=admin_headers,
        )
        self.assertEqual(r_bad.status_code, 400, r_bad.get_data(as_text=True))

        # 4. Counseller setting end_date == start_date must return 400
        cid, c_headers, _ = self._create_and_login_counseller(f"t33_c_{suffix}@wingrootech.com", "pass33", branch="100ft")
        r_c_bad = self.client.patch(
            f"/api/counseller/students/{uid}/payment/",
            json={"end_date": "2026-12-17"},
            headers=c_headers,
        )
        self.assertEqual(r_c_bad.status_code, 400, r_c_bad.get_data(as_text=True))

        # Cleanup
        with self.app.app_context():
            for del_id in (uid, cid):
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_34_candidates_and_leads_strict_status_sort_order(self):
        """
        QA Test:
        1) Candidates list returns strict grouped status order:
           REGISTERED -> IN_PROGRESS -> CERTIFICATE_ISSUED (never shuffled)
        2) Leads list returns strict grouped status order:
           NEW -> FOLLOW_UP -> CONVERTED -> NOT_INTERESTED (never shuffled)
        """
        import uuid
        from datetime import timedelta
        from models import db, User, Internship, WebsiteLeadTracking, utcnow
        from database import get_db_connection

        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t34_c_{suffix}@wingrootech.com", "pass34", branch="100ft")
        expected_code = self.app.config.get("CANDIDATE_REGISTRATION_CODE", "wingroo")

        # Register 3 candidates and set timestamps so CERTIFICATE_ISSUED is newest, REGISTERED is oldest
        cand_specs = [
            ("REGISTERED", f"SortReg {suffix}", 3),
            ("IN_PROGRESS", f"SortProg {suffix}", 2),
            ("CERTIFICATE_ISSUED", f"SortCert {suffix}", 1),
        ]
        # Register CERTIFICATE_ISSUED last (would normally appear first if sorted only by created_at DESC)
        created_uids = []
        now_t = utcnow()
        for target_status, name, age_hours in reversed(cand_specs):
            r = self.client.post("/api/auth/register/", json={
                "email": f"{name.replace(' ', '_').lower()}@wingroo.in",
                "full_name": name,
                "password": "Pass@1234",
                "confirm_password": "Pass@1234",
                "candidate_code": expected_code,
                "register_number": f"SRT{uuid.uuid4().hex[:6].upper()}",
                "branch": "100ft",
                "start_date": "2026-12-10",
                "mobile_number": "9000011122",
                "college_name": "Sorting College",
                "department": "CSE",
                "course": "B.E",
            })
            self.assertEqual(r.status_code, 201, r.get_data(as_text=True))
            uid = r.get_json()["user"]["id"]
            created_uids.append(uid)
            with self.app.app_context():
                u = User.query.get(uid)
                u.created_at = now_t - timedelta(hours=age_hours)
                u.internship.status = target_status
                db.session.commit()

        adm_cands = self.client.get(f"/api/admin/students/?search={suffix}", headers=admin_headers).get_json()["results"]
        self.assertEqual([x["status"] for x in adm_cands], ["REGISTERED", "IN_PROGRESS", "CERTIFICATE_ISSUED"])

        cns_cands = self.client.get(f"/api/counseller/students/?search={suffix}", headers=c_headers).get_json()["results"]
        self.assertEqual([x["status"] for x in cns_cands], ["REGISTERED", "IN_PROGRESS", "CERTIFICATE_ISSUED"])

        # Insert 4 internship leads with newest lead marked NOT_INTERESTED and oldest marked NEW
        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        lead_defs = [
            ("NEW", f"SortLead New {suffix}", "2026-12-10 10:00:00"),
            ("FOLLOW_UP", f"SortLead FU {suffix}", "2026-12-11 10:00:00"),
            ("CONVERTED", f"SortLead Conv {suffix}", "2026-12-12 10:00:00"),
            ("NOT_INTERESTED", f"SortLead NI {suffix}", "2026-12-13 10:00:00"),
        ]
        lead_ids = []
        for target_st, lname, c_ts in lead_defs:
            cur.execute(
                f"INSERT INTO internship_applications (name, email, phone, college, course, year, internship_type, technology, message, status, created_at) VALUES ({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})",
                (lname, f"{uuid.uuid4().hex[:6]}@wingroo-test.local", "9876543999", "CIT", "CSE", "3rd", "College Internship", "AI", "msg", "Under Review", c_ts),
            )
            lid = cur.lastrowid
            lead_ids.append((lid, target_st))
        conn.commit()
        conn.close()

        for lid, target_st in lead_ids:
            if target_st != "NEW":
                payload = {"status": target_st, "branch": "100ft"}
                if target_st == "FOLLOW_UP":
                    payload.update({"followup_date": "2026-12-25", "notes": "Call again"})
                elif target_st == "NOT_INTERESTED":
                    payload.update({"notes": "No longer looking"})
                else:
                    payload.update({"notes": "Joined"})
                self.assertEqual(
                    self.client.put(f"/api/counseller/leads/INTERNSHIP/{lid}/", json=payload, headers=c_headers).status_code,
                    200,
                )

        cns_leads = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&search={suffix}", headers=c_headers).get_json()["results"]
        self.assertEqual([x["status"] for x in cns_leads], ["NEW", "FOLLOW_UP", "CONVERTED", "NOT_INTERESTED"])

        adm_leads = self.client.get(f"/api/admin/leads/?tab=INTERNSHIP&search={suffix}", headers=admin_headers).get_json()["results"]
        self.assertEqual([x["status"] for x in adm_leads], ["NEW", "FOLLOW_UP", "CONVERTED", "NOT_INTERESTED"])

        # Cleanup
        with self.app.app_context():
            for del_id in created_uids + [c_id]:
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            WebsiteLeadTracking.query.filter(WebsiteLeadTracking.source_id.in_([lid for lid, _ in lead_ids])).delete(synchronize_session=False)
            db.session.commit()
        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        placeholders = ",".join([ph] * len(lead_ids))
        cur.execute(f"DELETE FROM internship_applications WHERE id IN ({placeholders})", [lid for lid, _ in lead_ids])
        conn.commit()
        conn.close()

    def test_35_gallery_photos_upload_list_delete(self):
        """
        QA Test:
        1) /api/upload accepts an image file and returns a valid upload URL
        2) POST /api/gallery-photos supports batch/single publish
        3) GET /api/gallery-photos returns published photos newest first
        4) DELETE /api/gallery-photos/<id> removes a photo cleanly
        """
        import io
        # 1. Multipart upload test (tiny 1x1 PNG)
        png_bytes = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00"
            b"\x00\x04\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        up_res = self.client.post(
            "/api/upload",
            data={"file": (io.BytesIO(png_bytes), "qa_gallery_test.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(up_res.status_code, 201, up_res.get_data(as_text=True))
        up_data = up_res.get_json()
        self.assertTrue(up_data["success"])
        self.assertEqual(up_data["media_type"], "image")

        # Cleanup uploaded file on disk after testing
        import os
        uploaded_file_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "uploads", up_data["filename"]
        )

        # 2. Publish 2 photos via batch payload
        pub_res = self.client.post("/api/gallery-photos", json={
            "photos": [
                {"title": "QA Photo 1", "caption": "First", "image_url": up_data["url"]},
                {"title": "QA Photo 2", "caption": "Second", "image_url": "/images/wingroo-internship-team.jpg"},
            ]
        })
        self.assertEqual(pub_res.status_code, 201, pub_res.get_data(as_text=True))
        created_ids = pub_res.get_json()["photo_ids"]
        self.assertEqual(len(created_ids), 2)

        # 3. Verify GET returns both
        list_res = self.client.get("/api/gallery-photos")
        self.assertEqual(list_res.status_code, 200)
        photos = list_res.get_json()["photos"]
        returned_ids = {p["id"] for p in photos}
        for cid in created_ids:
            self.assertIn(cid, returned_ids)

        # 4. Delete both
        for cid in created_ids:
            del_res = self.client.delete(f"/api/gallery-photos/{cid}")
            self.assertEqual(del_res.status_code, 200)
            self.assertTrue(del_res.get_json()["success"])

        list_after = self.client.get("/api/gallery-photos").get_json()["photos"]
        after_ids = {p["id"] for p in list_after}
        for cid in created_ids:
            self.assertNotIn(cid, after_ids)

        if os.path.exists(uploaded_file_path):
            os.remove(uploaded_file_path)

    def test_36_regenerate_certificate_updates_candidate_and_counseller_and_mobile_no(self):
        """
        QA Test:
        1) Admin & Counseller Candidates lists expose mobile_number
        2) POST /api/admin/certificates/regenerate/<internship_id>/ regenerates PDF & snapshot
        3) Candidate Portal (/api/student/profile/, /api/student/certificate/, download PDF)
           and Counseller Panel (/api/counseller/students/) immediately reflect regenerated certificate
        """
        import time, uuid
        from models import db, User
        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t36_c_{suffix}@wingrootech.com", "pass36", branch="100ft")
        expected_code = self.app.config.get("CANDIDATE_REGISTRATION_CODE", "wingroo")
        mobile = "9876501122"

        # Register candidate
        r_reg = self.client.post("/api/auth/register/", json={
            "email": f"regen_{suffix}@wingroo.in",
            "full_name": f"Initial Name {suffix}",
            "password": "Pass@1234",
            "confirm_password": "Pass@1234",
            "candidate_code": expected_code,
            "register_number": f"RGN{suffix.upper()}",
            "branch": "100ft",
            "start_date": "2026-12-01",
            "mobile_number": mobile,
            "college_name": "KCT",
            "department": "CSE",
            "course": "B.E",
            "project_name": "Initial AI Project",
        })
        self.assertEqual(r_reg.status_code, 201, r_reg.get_data(as_text=True))
        reg_json = r_reg.get_json()
        uid = reg_json["user"]["id"]
        stu_headers = {"Authorization": f"Bearer {reg_json['access']}"}

        # Counseller sets end_date + Send to Admin, Admin approves, generates initial certificate
        self.assertEqual(
            self.client.post(
                f"/api/counseller/students/{uid}/send-to-admin/",
                json={"payment_method": "UPI", "payment_amount": "500", "end_date": "2026-12-15"},
                headers=c_headers,
            ).status_code,
            200,
        )
        self.assertEqual(self.client.post(f"/api/admin/students/{uid}/approve/", headers=admin_headers).status_code, 200)

        adm_row = self.client.get(f"/api/admin/students/{uid}/", headers=admin_headers).get_json()
        self.assertEqual(adm_row["mobile_number"], mobile)
        iid = adm_row["internship_id"]

        gen_res = self.client.post(f"/api/admin/certificates/generate/{iid}/", headers=admin_headers)
        self.assertEqual(gen_res.status_code, 201, gen_res.get_data(as_text=True))
        orig_cert_id = gen_res.get_json()["certificate_id"]

        # Admin edits student full_name and project_name
        updated_name = f"Updated Regen {suffix}"
        updated_proj = "Updated GenAI Project"
        self.assertEqual(
            self.client.put(
                f"/api/admin/students/{uid}/",
                json={"full_name": updated_name, "project_name": updated_proj},
                headers=admin_headers,
            ).status_code,
            200,
        )

        # Regenerate certificate
        time.sleep(0.05)
        regen_res = self.client.post(f"/api/admin/certificates/regenerate/{iid}/", headers=admin_headers)
        self.assertEqual(regen_res.status_code, 200, regen_res.get_data(as_text=True))
        regen_json = regen_res.get_json()
        self.assertTrue(regen_json["success"])
        self.assertEqual(regen_json["certificate"]["certificate_id"], orig_cert_id)
        self.assertEqual(regen_json["certificate"]["student_name"], updated_name)
        self.assertEqual(regen_json["certificate"]["project_name"], updated_proj)
        self.assertIsNotNone(regen_json["certificate"].get("generated_at"))

        # Candidate Portal reflects regenerated certificate and serves PDF
        stu_prof = self.client.get("/api/student/profile/", headers=stu_headers).get_json()
        self.assertEqual(stu_prof["certificate"]["student_name"], updated_name)
        self.assertEqual(stu_prof["certificate"]["project_name"], updated_proj)
        cert_pk = stu_prof["certificate"]["id"]
        dl_res = self.client.get(f"/api/certificates/{cert_pk}/download/", headers=stu_headers)
        self.assertEqual(dl_res.status_code, 200)
        self.assertIn(b"%PDF", dl_res.data[:16])

        # Counseller Panel reflects mobile_number & regenerated certificate
        cns_list = self.client.get(f"/api/counseller/students/?search={suffix}", headers=c_headers).get_json()["results"]
        self.assertEqual(len(cns_list), 1)
        self.assertEqual(cns_list[0]["mobile_number"], mobile)
        self.assertEqual(cns_list[0]["certificate"]["certificate_id"], orig_cert_id)
        self.assertEqual(cns_list[0]["certificate"]["student_name"], updated_name)
        self.assertIsNotNone(cns_list[0]["certificate"].get("generated_at"))

        # Cleanup
        with self.app.app_context():
            for del_id in (uid, c_id):
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_37_resend_certificate_appointment_letter_and_payment_receipt(self):
        """
        QA Test:
        1) Resend Appointment Letter (/resend-letter/) works during IN_PROGRESS and CERTIFICATE_ISSUED
        2) Resend Payment Receipt (/resend-receipt/) sends PDF attachment and returns 404 before receipt exists
        3) Resend Certificate (/resend-certificate/ and /certificates/<id>/resend/) sends PDF attachment
        """
        import uuid
        from unittest.mock import patch
        from models import db, User
        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t37_c_{suffix}@wingrootech.com", "pass37", branch="100ft")
        expected_code = self.app.config.get("CANDIDATE_REGISTRATION_CODE", "wingroo")

        r_reg = self.client.post("/api/auth/register/", json={
            "email": f"resend_{suffix}@wingroo.in",
            "full_name": f"Resend Candidate {suffix}",
            "password": "Pass@1234",
            "confirm_password": "Pass@1234",
            "candidate_code": expected_code,
            "register_number": f"RSN{suffix.upper()}",
            "branch": "100ft",
            "start_date": "2026-12-01",
            "mobile_number": "9876509988",
            "college_name": "PSG",
            "department": "IT",
            "course": "B.Tech",
            "project_name": "Cloud Security",
        })
        self.assertEqual(r_reg.status_code, 201)
        uid = r_reg.get_json()["user"]["id"]

        # Before receipt or certificate exist -> 404
        self.assertEqual(self.client.post(f"/api/admin/students/{uid}/resend-receipt/", headers=admin_headers).status_code, 404)
        self.assertEqual(self.client.post(f"/api/admin/students/{uid}/resend-certificate/", headers=admin_headers).status_code, 404)

        # Counseller send to admin + Admin approve + generate cert
        self.assertEqual(
            self.client.post(
                f"/api/counseller/students/{uid}/send-to-admin/",
                json={"payment_method": "Cash", "payment_amount": "450", "end_date": "2026-12-16"},
                headers=c_headers,
            ).status_code,
            200,
        )
        self.assertEqual(self.client.post(f"/api/admin/students/{uid}/approve/", headers=admin_headers).status_code, 200)
        adm_row = self.client.get(f"/api/admin/students/{uid}/", headers=admin_headers).get_json()
        iid = adm_row["internship_id"]
        gen_res = self.client.post(f"/api/admin/certificates/generate/{iid}/", headers=admin_headers)
        self.assertEqual(gen_res.status_code, 201)
        cert_pk = gen_res.get_json()["id"]

        with patch("services.email_service.async_send_appointment_letter") as mock_letter, \
             patch("services.email_service.async_send_payment_receipt_email") as mock_receipt, \
             patch("services.email_service.async_send_certificate_email") as mock_cert:
            r1 = self.client.post(f"/api/admin/students/{uid}/resend-letter/", headers=admin_headers)
            self.assertEqual(r1.status_code, 200, r1.get_data(as_text=True))
            mock_letter.assert_called_once()

            r2 = self.client.post(f"/api/admin/students/{uid}/resend-receipt/", headers=admin_headers)
            self.assertEqual(r2.status_code, 200, r2.get_data(as_text=True))
            mock_receipt.assert_called_once()
            self.assertIn(b"%PDF", mock_receipt.call_args[0][0]["pdf_bytes"][:16])

            r3 = self.client.post(f"/api/admin/students/{uid}/resend-certificate/", headers=admin_headers)
            self.assertEqual(r3.status_code, 200, r3.get_data(as_text=True))
            r4 = self.client.post(f"/api/admin/certificates/{cert_pk}/resend/", headers=admin_headers)
            self.assertEqual(r4.status_code, 200, r4.get_data(as_text=True))
            self.assertEqual(mock_cert.call_count, 2)
            self.assertIn(b"%PDF", mock_cert.call_args[0][0]["pdf_bytes"][:16])

        with self.app.app_context():
            for del_id in (uid, c_id):
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_38_existing_certified_user_data_preserved_and_pdf_self_heals_without_regenerate(self):
        """
        QA Test:
        1) Existing certified candidate cannot be overwritten back to REGISTERED by re-registering
        2) Even if PDF file on disk is missing after a fresh deployment, student profile still shows
           CERTIFICATE_ISSUED + certificate details and /download/ self-heals the PDF without Regenerate
        """
        import os, uuid
        from models import db, User, Certificate
        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t38_c_{suffix}@wingrootech.com", "pass38", branch="100ft")
        expected_code = self.app.config.get("CANDIDATE_REGISTRATION_CODE", "wingroo")
        email = f"preserve_{suffix}@wingroo.in"
        pw = "Pass@1234"
        reg_no = f"PRS{suffix.upper()}"

        r_reg = self.client.post("/api/auth/register/", json={
            "email": email,
            "full_name": f"Preserve Student {suffix}",
            "password": pw,
            "confirm_password": pw,
            "candidate_code": expected_code,
            "register_number": reg_no,
            "branch": "100ft",
            "start_date": "2026-12-01",
            "mobile_number": "9876504455",
            "college_name": "KCT",
            "department": "CSE",
            "course": "B.E",
            "project_name": "DevOps Automation",
        })
        self.assertEqual(r_reg.status_code, 201)
        uid = r_reg.get_json()["user"]["id"]

        self.assertEqual(
            self.client.post(
                f"/api/counseller/students/{uid}/send-to-admin/",
                json={"payment_method": "UPI", "payment_amount": "500", "end_date": "2026-12-15"},
                headers=c_headers,
            ).status_code,
            200,
        )
        self.assertEqual(self.client.post(f"/api/admin/students/{uid}/approve/", headers=admin_headers).status_code, 200)
        adm_row = self.client.get(f"/api/admin/students/{uid}/", headers=admin_headers).get_json()
        iid = adm_row["internship_id"]
        gen_res = self.client.post(f"/api/admin/certificates/generate/{iid}/", headers=admin_headers)
        self.assertEqual(gen_res.status_code, 201)
        cert_pk = gen_res.get_json()["id"]
        orig_cert_id = gen_res.get_json()["certificate_id"]

        # 1. Re-registering same certified email must be blocked without altering existing data
        r_dup = self.client.post("/api/auth/register/", json={
            "email": email,
            "full_name": f"Preserve Student {suffix}",
            "password": pw,
            "confirm_password": pw,
            "candidate_code": expected_code,
            "register_number": reg_no,
            "start_date": "2026-12-18",
        })
        self.assertEqual(r_dup.status_code, 400, r_dup.get_data(as_text=True))

        # 2. Simulate ephemeral disk wipe after deployment by removing PDF on disk
        with self.app.app_context():
            cert_obj = Certificate.query.get(cert_pk)
            pdf_on_disk = os.path.join(self.app.config["MEDIA_FOLDER"], cert_obj.pdf_file)
            if os.path.isfile(pdf_on_disk):
                os.remove(pdf_on_disk)
            self.assertFalse(os.path.isfile(pdf_on_disk))

        # 3. Candidate logs in cleanly -> profile still has certificate & download self-heals without Regenerate
        login_res = self.client.post("/api/auth/login/", json={"email": email, "password": pw, "force_login": True})
        self.assertEqual(login_res.status_code, 200, login_res.get_data(as_text=True))
        stu_headers = {"Authorization": f"Bearer {login_res.get_json()['access']}"}

        prof = self.client.get("/api/student/profile/", headers=stu_headers).get_json()
        self.assertEqual(prof["status"], "CERTIFICATE_ISSUED")
        self.assertEqual(prof["end_date"], "2026-12-15")
        self.assertEqual(prof["certificate"]["certificate_id"], orig_cert_id)

        dl_res = self.client.get(f"/api/certificates/{cert_pk}/download/", headers=stu_headers)
        self.assertEqual(dl_res.status_code, 200)
        self.assertIn(b"%PDF", dl_res.data[:16])

        with self.app.app_context():
            for del_id in (uid, c_id):
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_39_iie_candidate_intern_segmented_tabs_candidates_and_reports(self):
        """
        QA Test:
        1) When Counseller selects 'IIE Candidate Intern', that candidate appears ONLY in
           segment=IIE on Admin Candidates (/api/admin/students/?segment=IIE) and is excluded from segment=REGULAR
        2) Regular / paid candidates (e.g. UPI) appear ONLY in segment=REGULAR
        3) Admin Consolidated Report (/api/admin/reports/consolidated/ & /export/) cleanly separates
           segment=IIE and segment=REGULAR with accurate segment_counts & CSV/PDF export
        """
        import uuid
        from models import db, User
        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c_id, c_headers, _ = self._create_and_login_counseller(f"t39_c_{suffix}@wingrootech.com", "pass39", branch="100ft")
        expected_code = self.app.config.get("CANDIDATE_REGISTRATION_CODE", "wingroo")

        # Register 2 candidates: one Regular (UPI), one IIE Candidate Intern
        r_reg = self.client.post("/api/auth/register/", json={
            "email": f"seg_reg_{suffix}@wingroo.in",
            "full_name": f"Regular Pay {suffix}",
            "password": "Pass@1234",
            "confirm_password": "Pass@1234",
            "candidate_code": expected_code,
            "register_number": f"SRG{suffix.upper()}",
            "branch": "100ft",
            "start_date": "2026-12-05",
            "mobile_number": "9876501010",
            "college_name": "CIT",
            "department": "CSE",
            "course": "B.E",
        })
        self.assertEqual(r_reg.status_code, 201)
        reg_uid = r_reg.get_json()["user"]["id"]

        r_iie = self.client.post("/api/auth/register/", json={
            "email": f"seg_iie_{suffix}@wingroo.in",
            "full_name": f"IIE Track {suffix}",
            "password": "Pass@1234",
            "confirm_password": "Pass@1234",
            "candidate_code": expected_code,
            "register_number": f"SII{suffix.upper()}",
            "branch": "100ft",
            "start_date": "2026-12-05",
            "mobile_number": "9876502020",
            "college_name": "PSG",
            "department": "IT",
            "course": "B.Tech",
        })
        self.assertEqual(r_iie.status_code, 201)
        iie_uid = r_iie.get_json()["user"]["id"]

        # Counseller marks one as UPI and one as IIE Candidate Intern
        self.assertEqual(
            self.client.post(
                f"/api/counseller/students/{reg_uid}/send-to-admin/",
                json={"payment_method": "UPI", "payment_amount": "500"},
                headers=c_headers,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/counseller/students/{iie_uid}/payment/",
                json={"payment_method": "IIE Candidate Intern"},
                headers=c_headers,
            ).status_code,
            200,
        )

        # Verify segmented tabs on Admin Candidates
        s_reg = self.client.get(f"/api/admin/students/?segment=REGULAR&search={suffix}", headers=admin_headers).get_json()
        s_iie = self.client.get(f"/api/admin/students/?segment=IIE&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual([x["id"] for x in s_reg["results"]], [reg_uid])
        self.assertEqual([x["id"] for x in s_iie["results"]], [iie_uid])
        self.assertGreaterEqual(s_reg["segment_counts"]["REGULAR"], 1)
        self.assertGreaterEqual(s_reg["segment_counts"]["IIE"], 1)

        # Verify segmented tabs on Admin Consolidated Report & Export
        rep_reg = self.client.get(f"/api/admin/reports/consolidated/?segment=REGULAR&search={suffix}", headers=admin_headers).get_json()
        rep_iie = self.client.get(f"/api/admin/reports/consolidated/?segment=IIE&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual([x["id"] for x in rep_reg["records"]], [reg_uid])
        self.assertEqual([x["id"] for x in rep_iie["records"]], [iie_uid])
        self.assertEqual(rep_iie["summary"]["total_candidates"], 1)
        self.assertEqual(rep_iie["summary"]["total_amount_collected"], 0.0)
        self.assertEqual(rep_reg["summary"]["total_amount_collected"], 500.0)

        csv_iie = self.client.get(f"/api/admin/reports/consolidated/export/?format=csv&segment=IIE&search={suffix}", headers=admin_headers)
        self.assertEqual(csv_iie.status_code, 200)
        self.assertIn(f"IIE Track {suffix}".encode(), csv_iie.data)
        self.assertNotIn(f"Regular Pay {suffix}".encode(), csv_iie.data)

        pdf_iie = self.client.get(f"/api/admin/reports/consolidated/export/?format=pdf&segment=IIE&search={suffix}", headers=admin_headers)
        self.assertEqual(pdf_iie.status_code, 200)
        self.assertIn(b"%PDF", pdf_iie.data[:16])

        with self.app.app_context():
            for del_id in (reg_uid, iie_uid, c_id):
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            db.session.commit()

    def test_40_leads_branch_scoping_and_100ft_only_contact_branch_edit(self):
        """
        QA Test:
        1) Leads are strictly scoped to each Counseller's assigned branch (e.g. 100ft only sees 100ft; Hopes only sees Hopes)
        2) Only 100ft Counseller (and Admin) can edit Contact (email/phone) and move a lead to another branch
        3) Other branches (e.g. Hopes) cannot edit Contact or Branch (HTTP 403) but can update lead status
        """
        import uuid
        from models import db, User, WebsiteLeadTracking
        from database import get_db_connection

        suffix = uuid.uuid4().hex[:6]
        admin_headers = {"Authorization": "Bearer wingroo-admin-session-token"}
        c100_id, c100_headers, _ = self._create_and_login_counseller(f"t40_100ft_{suffix}@wingrootech.com", "pass40", branch="100ft")
        chopes_id, chopes_headers, _ = self._create_and_login_counseller(f"t40_hopes_{suffix}@wingrootech.com", "pass40", branch="Hopes")

        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        cur.execute(
            f"INSERT INTO internship_applications (name, email, phone, college, course, year, internship_type, technology, message, status, created_at) VALUES ({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph})",
            (f"Lead Scope {suffix}", f"orig_{suffix}@wingroo-test.local", "9000010001", "PSG", "CSE", "3rd", "College Internship", "AI", "msg", "Under Review", "2026-12-20 10:00:00"),
        )
        lead_id = cur.lastrowid
        conn.commit()
        conn.close()

        # 1. Initially defaults to 100ft -> 100ft counsellor sees it; Hopes counsellor does NOT
        l100 = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&search={suffix}", headers=c100_headers).get_json()
        lhopes = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&search={suffix}", headers=chopes_headers).get_json()
        self.assertTrue(l100["can_edit_contact_branch"])
        self.assertFalse(lhopes["can_edit_contact_branch"])
        self.assertEqual([x["source_id"] for x in l100["results"]], [lead_id])
        self.assertEqual(lhopes["results"], [])

        # 2. 100ft counsellor edits contact (email/phone) and moves lead to Hopes
        mv_res = self.client.put(
            f"/api/counseller/leads/INTERNSHIP/{lead_id}/",
            json={
                "status": "NEW",
                "branch": "Hopes",
                "email": f"moved_{suffix}@wingroo-test.local",
                "phone": "9888877777",
            },
            headers=c100_headers,
        )
        self.assertEqual(mv_res.status_code, 200, mv_res.get_data(as_text=True))

        # 3. Now 100ft counsellor no longer sees it; Hopes counsellor sees it with updated contact
        l100_after = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&search={suffix}", headers=c100_headers).get_json()
        lhopes_after = self.client.get(f"/api/counseller/leads/?tab=INTERNSHIP&search={suffix}", headers=chopes_headers).get_json()
        self.assertEqual(l100_after["results"], [])
        self.assertEqual(len(lhopes_after["results"]), 1)
        self.assertEqual(lhopes_after["results"][0]["branch"], "Hopes")
        self.assertEqual(lhopes_after["results"][0]["email"], f"moved_{suffix}@wingroo-test.local")
        self.assertEqual(lhopes_after["results"][0]["phone"], "9888877777")

        # 4. Hopes counsellor CANNOT change branch or contact (403)
        bad_br = self.client.put(
            f"/api/counseller/leads/INTERNSHIP/{lead_id}/",
            json={"status": "CONVERTED", "branch": "100ft"},
            headers=chopes_headers,
        )
        self.assertEqual(bad_br.status_code, 403)
        bad_ph = self.client.put(
            f"/api/counseller/leads/INTERNSHIP/{lead_id}/",
            json={"status": "CONVERTED", "phone": "9111122222"},
            headers=chopes_headers,
        )
        self.assertEqual(bad_ph.status_code, 403)

        # 5. Hopes counsellor CAN update status without branch/contact changes; 100ft counsellor gets 403 on Hopes lead
        ok_hopes = self.client.put(
            f"/api/counseller/leads/INTERNSHIP/{lead_id}/",
            json={"status": "CONVERTED", "notes": "Joined Hopes"},
            headers=chopes_headers,
        )
        self.assertEqual(ok_hopes.status_code, 200)
        denied_100 = self.client.put(
            f"/api/counseller/leads/INTERNSHIP/{lead_id}/",
            json={"status": "CONVERTED"},
            headers=c100_headers,
        )
        self.assertEqual(denied_100.status_code, 403)

        # Admin still sees all branches
        adm_res = self.client.get(f"/api/admin/leads/?tab=INTERNSHIP&search={suffix}", headers=admin_headers).get_json()
        self.assertEqual([x["source_id"] for x in adm_res["results"]], [lead_id])

        # Cleanup
        with self.app.app_context():
            for del_id in (c100_id, chopes_id):
                u = User.query.filter_by(id=del_id).first()
                if u:
                    db.session.delete(u)
            WebsiteLeadTracking.query.filter_by(source_type="INTERNSHIP", source_id=lead_id).delete(synchronize_session=False)
            db.session.commit()
        conn, db_type = get_db_connection()
        ph = "%s" if db_type == "mysql" else "?"
        cur = conn.cursor()
        cur.execute(f"DELETE FROM internship_applications WHERE id = {ph}", (lead_id,))
        conn.commit()
        conn.close()


if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromTestCase(BackendQATestCase)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
