import os
import json
import logging
import threading
import urllib.request
import urllib.error
from datetime import datetime

logger = logging.getLogger(__name__)

TARGET_SPREADSHEET_ID = "1mT0ksBaB_-pfVbf2SYVV-cki_HM46MKxUNtvanxc9Dg"
DEFAULT_WEBHOOK_URL = "https://script.google.com/macros/s/AKfycbyLqzAEQ6gucAOcNEAAJxtRx5bSXTCKf4OfT6PxHKEmLyk3lTadrCdhmIYQJ_d0k-IB/exec"


def get_sheet_webhook_url():
    """Returns the Google Apps Script Webhook URL from env, config file, or fallback"""
    url = os.getenv("GOOGLE_SHEET_WEBHOOK_URL", "").strip()
    if url:
        return url
    config_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance", "google_sheet_url.txt")
    if os.path.exists(config_file):
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                saved_url = f.read().strip()
                if saved_url:
                    return saved_url
        except Exception:
            pass
    return DEFAULT_WEBHOOK_URL


def set_sheet_webhook_url(url):
    """Saves the Google Apps Script Webhook URL permanently"""
    url = (url or "").strip()
    config_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "instance")
    os.makedirs(config_dir, exist_ok=True)
    config_file = os.path.join(config_dir, "google_sheet_url.txt")
    with open(config_file, "w", encoding="utf-8") as f:
        f.write(url)
    os.environ["GOOGLE_SHEET_WEBHOOK_URL"] = url
    return True


def post_to_google_sheet(payload):
    """Direct synchronous HTTP POST to the Google Apps Script Webhook"""
    url = get_sheet_webhook_url()
    if not url:
        return False, "Google Sheet Webhook URL not configured yet"

    try:
        body = json.dumps(payload, default=str).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "WingrooTechnologies-Sync/1.0"
            }
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read().decode("utf-8", errors="ignore")
            logger.info(f"[Google Sheet Sync Success] {payload.get('form_type')}: {data}")
            return True, data
    except Exception as e:
        logger.warning(f"[Google Sheet Sync Warning] {e}")
        return False, str(e)


def sanitize_for_google_sheet(val):
    """
    Sanitizes values before posting to Google Sheets.
    If a string starts with '+', '=', '-', or '@', Google Sheets treats it as a formula.
    For example, '+91 9123456780' causes '#ERROR! Formula parse error'.
    Prefixing with a single quote (') forces Google Sheets to treat the cell as plain text
    while preserving the full phone number and + country code without error.
    """
    if val is None:
        return ""
    if isinstance(val, str):
        trimmed = val.strip()
        if trimmed and trimmed[0] in ("+", "=", "-", "@"):
            return f"'{trimmed}"
        return trimmed
    return val


def sync_to_google_sheet(form_type, data, sheet_name=None):
    """
    Asynchronously syncs a form submission or update to the Google Sheet,
    and dispatches an instant lead notification email to wingrootechnologies@gmail.com.
    Runs in background threads so user response times are completely instantaneous.
    """
    target_tab = (sheet_name or form_type or "").strip()
    sheet_data = dict(data)
    if sheet_name and sheet_name != form_type:
        sheet_data.setdefault("lead_source", form_type)

    # Sanitize data for Google Sheets to prevent formula injection / #ERROR! on phone numbers (+91...)
    sanitized_data = {k: sanitize_for_google_sheet(v) for k, v in sheet_data.items()}

    # 1. Asynchronously sync to Google Sheets Webhook
    payload = {
        "form_type": target_tab,
        "sheet_name": target_tab,
        "tab_name": target_tab,
        "lead_category": form_type,
        "spreadsheet_id": TARGET_SPREADSHEET_ID,
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        "data": sanitized_data,
        **sanitized_data
    }
    thread = threading.Thread(target=post_to_google_sheet, args=(payload,), daemon=True)
    thread.start()

    # 2. Asynchronously dispatch instant email notification to wingrootechnologies@gmail.com
    try:
        from services.email_service import async_send_lead_notification
        async_send_lead_notification(form_type, data)
    except Exception as email_err:
        logger.warning(f"[Email Notification Dispatch Warning] {email_err}")


def sync_student_registration_to_sheet(user, host_url=None):
    """
    Syncs all Certification & Verification candidate registration/profile details
    to the 'Student Registration' tab in Google Sheets.
    """
    from flask import request as flask_request
    from services.auth import student_data

    resolved_host = host_url
    if not resolved_host:
        try:
            resolved_host = flask_request.host_url.rstrip("/") if flask_request else "https://backend.wingrootechnologies.com"
        except Exception:
            resolved_host = "https://backend.wingrootechnologies.com"

    sd = student_data(user, resolved_host)
    cert = sd.get("certificate") or {}

    def safe_media_ref(val):
        s = str(val or "").strip()
        if s.startswith("data:"):
            return "[Uploaded File]"
        return s

    sync_to_google_sheet("Student Registration", {
        "id": sd.get("id"),
        "full_name": sd.get("full_name") or "",
        "gender": sd.get("gender") or "",
        "email": sd.get("email") or "",
        "phone": sd.get("mobile_number") or "",
        "mobile_number": sd.get("mobile_number") or "",
        "candidate_type": sd.get("candidate_type") or "",
        "candidate_type_display": sd.get("candidate_type_display") or "",
        "college_name": sd.get("college_name") or "",
        "department": sd.get("department") or "",
        "course": sd.get("course") or "",
        "register_number": sd.get("register_number") or "",
        "project_name": sd.get("project_name") or "",
        "duration": sd.get("duration") or "",
        "branch": sd.get("branch") or "",
        "start_date": sd.get("start_date") or "",
        "end_date": sd.get("end_date") or "",
        "internship_mode": sd.get("internship_mode") or "",
        "college_id_card": safe_media_ref(sd.get("college_id_card")),
        "selfie_photo": safe_media_ref(sd.get("selfie_photo")),
        "certificate_id": cert.get("certificate_id") or "",
        "status": sd.get("status") or "REGISTERED",
    })
