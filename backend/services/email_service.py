import os
import smtplib
import logging
import threading
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication

from config import Config

logger = logging.getLogger(__name__)

# Google Sheet direct viewing link for quick reference in emails
SPREADSHEET_URL = "https://docs.google.com/spreadsheets/d/1mT0ksBaB_-pfVbf2SYVV-cki_HM46MKxUNtvanxc9Dg/edit"


def get_email_config():
    """Retrieve SMTP credentials from environment variables or Config"""
    return {
        "smtp_server": os.getenv("SMTP_SERVER") or getattr(Config, "SMTP_SERVER", "mail.wingrootechnologies.com"),
        "smtp_port": int(os.getenv("SMTP_PORT") or getattr(Config, "SMTP_PORT", 465)),
        "smtp_email": os.getenv("SMTP_EMAIL") or getattr(Config, "SMTP_EMAIL", "hr@wingrootechnologies.com"),
        "smtp_password": (os.getenv("SMTP_PASSWORD") or getattr(Config, "SMTP_PASSWORD", "Covai@641006")).replace(" ", "").strip(),
        "receiver_email": os.getenv("NOTIFICATION_RECEIVER_EMAIL") or getattr(Config, "NOTIFICATION_RECEIVER_EMAIL", "hr@wingrootechnologies.com"),
    }


def create_smtp_connection(server_host, server_port, username, password, timeout=15):
    """
    Connects to SMTP with intelligent handling for SSL (port 465) and STARTTLS (ports 587/25),
    with automatic fallback between SSL and TLS and relaxed SSL context for custom domain hosts.
    """
    import ssl
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    errors = []

    def try_ssl(host, port):
        s = smtplib.SMTP_SSL(host, port, context=context, timeout=timeout)
        s.login(username, password)
        return s

    def try_tls(host, port):
        s = smtplib.SMTP(host, port, timeout=timeout)
        s.ehlo()
        s.starttls(context=context)
        s.ehlo()
        s.login(username, password)
        return s

    # Primary attempt based on configured port
    if server_port == 465:
        try:
            return try_ssl(server_host, 465)
        except Exception as e:
            errors.append(f"SSL {server_host}:465 failed: {e}")
            try:
                return try_tls(server_host, 587)
            except Exception as e2:
                errors.append(f"Fallback TLS {server_host}:587 failed: {e2}")
    else:
        try:
            return try_tls(server_host, server_port)
        except Exception as e:
            errors.append(f"TLS {server_host}:{server_port} failed: {e}")
            try:
                return try_ssl(server_host, 465)
            except Exception as e2:
                errors.append(f"Fallback SSL {server_host}:465 failed: {e2}")

    # Additional fallbacks: try domain directly if mail.<domain> was used, or vice versa
    alt_hosts = []
    if "mail." in server_host:
        alt_hosts.append(server_host.replace("mail.", ""))
    else:
        alt_hosts.append(f"mail.{server_host}")

    for alt_host in alt_hosts:
        for try_fn, p in [(try_ssl, 465), (try_tls, 587)]:
            try:
                return try_fn(alt_host, p)
            except Exception as e3:
                errors.append(f"Fallback {alt_host}:{p} failed: {e3}")

    raise RuntimeError(f"Could not connect to SMTP server. Attempts: {'; '.join(errors)}")


def format_field_label(key):
    """Converts a snake_case or raw field key into a clean, human-readable label"""
    label_map = {
        "name": "Full Name",
        "full_name": "Full Name",
        "email": "Email Address",
        "phone": "Phone / Mobile",
        "mobile_number": "Phone / Mobile",
        "college": "College / University",
        "college_name": "College / University",
        "department": "Department",
        "course": "Course / Degree",
        "year": "Year of Study",
        "internship_type": "Internship Mode / Type",
        "technology": "Domain / Technology",
        "technologies": "Skills & Technologies",
        "experience_level": "Experience Level",
        "event_title": "Event Title",
        "registration_no": "Registration No",
        "application_no": "Application No",
        "request_no": "Request No",
        "register_number": "College Reg No",
        "candidate_type": "Candidate Type",
        "project_name": "Project / Course",
        "subject": "Enquiry Subject",
        "status": "Current Status",
        "message": "Message / Details",
        "notes": "Additional Notes",
        "resume_url": "Resume / CV Link",
        "portfolio_url": "Portfolio / GitHub Link",
        "created_at": "Submission Time",
        "timestamp": "Timestamp",
    }
    return label_map.get(key, key.replace("_", " ").title())


def build_lead_email_html(form_type, data):
    """Generates a clean, professional, mobile-friendly HTML email template"""
    lead_name = data.get("name") or data.get("full_name") or "New Visitor / Applicant"
    lead_email = data.get("email") or ""
    lead_phone = data.get("phone") or data.get("mobile_number") or ""
    current_time = datetime.now().strftime("%d %b %Y, %I:%M %p IST")

    # Filter out internal/database IDs and None values for the display table
    excluded_keys = {"id", "data", "spreadsheet_id", "timestamp", "form_type"}
    
    rows_html = ""
    for k, v in data.items():
        if k in excluded_keys or v is None or str(v).strip() == "":
            continue
        label = format_field_label(k)
        val_str = str(v).strip()

        # Handle clickable links for resume/portfolio
        if k in ("resume_url", "portfolio_url") and val_str.startswith("http"):
            val_display = f'<a href="{val_str}" target="_blank" style="color: #4F46E5; font-weight: 600; text-decoration: underline;">View Document ↗</a>'
        elif k == "email":
            val_display = f'<a href="mailto:{val_str}" style="color: #4F46E5; font-weight: 600; text-decoration: none;">{val_str}</a>'
        elif k in ("phone", "mobile_number"):
            clean_tel = "".join(ch for ch in val_str if ch.isdigit() or ch == "+")
            val_display = f'<a href="tel:{clean_tel}" style="color: #059669; font-weight: 600; text-decoration: none;">{val_str}</a>'
        elif k in ("message", "notes"):
            val_display = f'<div style="background: #F8FAFC; border-left: 3px solid #6366F1; padding: 8px 12px; border-radius: 4px; font-style: italic; color: #334155;">{val_str}</div>'
        else:
            val_display = f'<span style="color: #0F172A; font-weight: 500;">{val_str}</span>'

        rows_html += f"""
        <tr>
          <td style="padding: 10px 14px; border-bottom: 1px solid #E2E8F0; color: #64748B; font-size: 13px; font-weight: 600; width: 34%; text-transform: uppercase; letter-spacing: 0.5px;">{label}</td>
          <td style="padding: 10px 14px; border-bottom: 1px solid #E2E8F0; color: #0F172A; font-size: 14px; line-height: 1.5;">{val_display}</td>
        </tr>
        """

    # Action buttons
    reply_btn = ""
    if lead_email:
        reply_btn = f"""
        <a href="mailto:{lead_email}?subject=Regarding your enquiry at Wingroo Technologies" 
           style="display: inline-block; background: #4F46E5; color: #FFFFFF; font-weight: 600; font-size: 13px; padding: 10px 18px; border-radius: 6px; text-decoration: none; margin-right: 8px; margin-bottom: 8px;">
           ✉️ Reply to {lead_name.split()[0]}
        </a>
        """

    call_btn = ""
    if lead_phone:
        clean_tel = "".join(ch for ch in lead_phone if ch.isdigit() or ch == "+")
        call_btn = f"""
        <a href="tel:{clean_tel}" 
           style="display: inline-block; background: #059669; color: #FFFFFF; font-weight: 600; font-size: 13px; padding: 10px 18px; border-radius: 6px; text-decoration: none; margin-right: 8px; margin-bottom: 8px;">
           📞 Call Lead ({lead_phone})
        </a>
        """

    sheet_btn = f"""
    <a href="{SPREADSHEET_URL}" target="_blank"
       style="display: inline-block; background: #1E293B; color: #F1F5F9; font-weight: 600; font-size: 13px; padding: 10px 18px; border-radius: 6px; text-decoration: none; margin-bottom: 8px;">
       📊 Open Google Sheet
    </a>
    """

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>New Lead Notification</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #F1F5F9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;">
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #F1F5F9; padding: 24px 12px;">
        <tr>
          <td align="center">
            <table role="presentation" width="100%" style="max-width: 620px; background-color: #FFFFFF; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.08); border: 1px solid #E2E8F0;">
              
              <!-- Header -->
              <tr>
                <td style="background: linear-gradient(135deg, #0F172A 0%, #1E1B4B 100%); padding: 24px 28px; text-align: left;">
                  <table width="100%">
                    <tr>
                      <td>
                        <h1 style="margin: 0; color: #FFFFFF; font-size: 20px; font-weight: 700; letter-spacing: 0.5px;">WINGROO TECHNOLOGIES</h1>
                        <p style="margin: 4px 0 0 0; color: #94A3B8; font-size: 12px; font-weight: 500;">Automated Lead & Registration Notification System</p>
                      </td>
                      <td align="right" valign="top">
                        <span style="display: inline-block; background: #F59E0B; color: #0F172A; font-weight: 700; font-size: 11px; padding: 4px 10px; border-radius: 999px; text-transform: uppercase; letter-spacing: 0.5px;">
                          NEW ALERT
                        </span>
                      </td>
                    </tr>
                  </table>
                </td>
              </tr>

              <!-- Lead Title Banner -->
              <tr>
                <td style="background-color: #EEF2FF; border-bottom: 2px solid #C7D2FE; padding: 16px 28px;">
                  <table width="100%">
                    <tr>
                      <td>
                        <span style="color: #4338CA; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;">Form Category</span>
                        <h2 style="margin: 2px 0 0 0; color: #1E1B4B; font-size: 17px; font-weight: 700;">{form_type}</h2>
                      </td>
                      <td align="right" style="color: #64748B; font-size: 12px;">
                        📅 {current_time}
                      </td>
                    </tr>
                  </table>
                </td>
              </tr>

              <!-- Content Table -->
              <tr>
                <td style="padding: 20px 28px 10px 28px;">
                  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse: collapse; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; overflow: hidden;">
                    {rows_html}
                  </table>
                </td>
              </tr>

              <!-- Quick Action Buttons -->
              <tr>
                <td style="padding: 16px 28px 24px 28px;">
                  <p style="margin: 0 0 10px 0; color: #64748B; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;">⚡ Quick Actions</p>
                  <div>
                    {reply_btn}
                    {call_btn}
                    {sheet_btn}
                  </div>
                </td>
              </tr>

              <!-- Footer -->
              <tr>
                <td style="background-color: #F8FAFC; border-top: 1px solid #E2E8F0; padding: 16px 28px; text-align: center;">
                  <p style="margin: 0; color: #94A3B8; font-size: 12px; line-height: 1.5;">
                    This email was sent automatically to <strong>{lead_email or 'wingrootechnologies@gmail.com'}</strong> by the Wingroo Technologies server upon form submission.<br>
                    Data is also securely archived in the official <a href="{SPREADSHEET_URL}" style="color: #4F46E5;">Google Spreadsheet</a>.
                  </p>
                </td>
              </tr>

            </table>
          </td>
        </tr>
      </table>
    </body>
    </html>
    """
    return html


def build_lead_email_plain(form_type, data):
    """Fallback plain text representation of the lead details"""
    lines = [
        f"==================================================",
        f"WINGROO TECHNOLOGIES - NEW LEAD ALERT",
        f"Form Type: {form_type}",
        f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}",
        f"==================================================",
        "",
    ]
    excluded_keys = {"id", "data", "spreadsheet_id", "timestamp", "form_type"}
    for k, v in data.items():
        if k in excluded_keys or v is None or str(v).strip() == "":
            continue
        label = format_field_label(k)
        lines.append(f"{label}: {v}")

    lines.append("")
    lines.append(f"Google Spreadsheet: {SPREADSHEET_URL}")
    lines.append(f"==================================================")
    return "\n".join(lines)


def send_lead_email(form_type, data):
    """
    Synchronously dispatches an HTML email to wingrootechnologies@gmail.com via Gmail SMTP.
    Returns (success: bool, message: str)
    """
    cfg = get_email_config()
    sender_email = cfg["smtp_email"]
    sender_password = cfg["smtp_password"]
    receiver_email = cfg["receiver_email"]

    if not sender_email or not sender_password:
        logger.warning("[Email Service] SMTP credentials not configured. Skipping email.")
        return False, "SMTP credentials missing"

    lead_name = data.get("name") or data.get("full_name") or "New Lead"
    lead_email = data.get("email") or ""

    subject = f"🚨 New Lead: [{form_type}] - {lead_name}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Wingroo Technologies <{sender_email}>"
    msg["To"] = receiver_email
    
    # If student/client provided an email, set Reply-To so clicking reply responds to them directly
    if lead_email and "@" in lead_email:
        msg["Reply-To"] = lead_email

    # Plain text and HTML parts
    plain_text = build_lead_email_plain(form_type, data)
    html_content = build_lead_email_html(form_type, data)

    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    try:
        server = create_smtp_connection(cfg["smtp_server"], cfg["smtp_port"], sender_email, sender_password)
        server.sendmail(sender_email, [receiver_email], msg.as_string())
        server.quit()
        logger.info(f"[Email Service Success] Sent lead notification for '{form_type}' ({lead_name}) to {receiver_email}")
        return True, "Email sent successfully"
    except Exception as e:
        logger.error(f"[Email Service Error] Failed sending lead notification: {e}")
        return False, str(e)


def async_send_lead_notification(form_type, data):
    """
    Fires the email notification in a background daemon thread so frontend requests
    return instantaneously without waiting for SMTP network handshake.
    """
    thread = threading.Thread(
        target=send_lead_email,
        args=(form_type, dict(data)),
        daemon=True,
        name=f"LeadNotify-{form_type}"
    )
    thread.start()
    return thread


def send_contact_otp_email(recipient_email, otp_code, user_name="Valued User"):
    """
    Sends a 6-digit email verification OTP to the user for Contact Form validation.
    Returns (success: bool, message: str)
    """
    cfg = get_email_config()
    sender_email = cfg["smtp_email"]
    sender_password = cfg["smtp_password"]

    if not sender_email or not sender_password:
        logger.error("[Email Service] SMTP credentials missing for OTP sending.")
        return False, "Email service not configured"

    display_name = user_name.strip() if user_name and user_name.strip() else "Valued User"
    subject = f"Your Verification Code: {otp_code} - Wingroo Technologies"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Wingroo Technologies <{sender_email}>"
    msg["To"] = recipient_email

    plain_body = f"""Hello {display_name},

Thank you for reaching out to Wingroo Technologies.

Your verification code is: {otp_code}

This code is valid for 10 minutes. Please enter this code in the contact form to verify your email address and submit your message.

If you did not request this verification, please disregard this email.

Best regards,
Wingroo Technologies Team
https://wingrootechnologies.com
"""

    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>Email Verification Code</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #F8FAFC; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color: #F8FAFC; padding: 32px 12px;">
        <tr>
          <td align="center">
            <table role="presentation" width="100%" style="max-width: 520px; background-color: #FFFFFF; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 16px rgba(15, 23, 42, 0.08); border: 1px solid #E2E8F0;">
              
              <!-- Header -->
              <tr>
                <td style="background: linear-gradient(135deg, #0F172A 0%, #1E1B4B 100%); padding: 24px 28px; text-align: center;">
                  <h1 style="margin: 0; color: #FFFFFF; font-size: 20px; font-weight: 700; letter-spacing: 0.5px;">WINGROO TECHNOLOGIES</h1>
                  <p style="margin: 4px 0 0 0; color: #94A3B8; font-size: 13px;">Contact Form Email Verification</p>
                </td>
              </tr>

              <!-- Main Content -->
              <tr>
                <td style="padding: 32px 28px 24px 28px; text-align: center;">
                  <p style="margin: 0 0 12px 0; color: #334155; font-size: 15px; font-weight: 600;">
                    Hello {display_name},
                  </p>
                  <p style="margin: 0 0 24px 0; color: #64748B; font-size: 14px; line-height: 1.6;">
                    Please use the one-time verification code below to verify your email address and submit your message on our contact page.
                  </p>

                  <!-- Big OTP Box -->
                  <div style="background: #EEF2FF; border: 2px dashed #6366F1; border-radius: 10px; padding: 18px 24px; display: inline-block; margin-bottom: 24px;">
                    <span style="font-family: 'Courier New', monospace, sans-serif; font-size: 36px; font-weight: 800; color: #4338CA; letter-spacing: 8px;">
                      {otp_code}
                    </span>
                  </div>

                  <p style="margin: 0 0 8px 0; color: #64748B; font-size: 13px;">
                    ⏰ <strong>Valid for 10 minutes only.</strong>
                  </p>
                  <p style="margin: 0; color: #94A3B8; font-size: 12px;">
                    If you did not request this verification code, you can safely ignore this email.
                  </p>
                </td>
              </tr>

              <!-- Footer -->
              <tr>
                <td style="background-color: #F8FAFC; border-top: 1px solid #E2E8F0; padding: 16px 28px; text-align: center;">
                  <p style="margin: 0; color: #94A3B8; font-size: 12px;">
                    © {datetime.now().year} Wingroo Technologies. All rights reserved.
                  </p>
                </td>
              </tr>

            </table>
          </td>
        </tr>
      </table>
    </body>
    </html>
    """

    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        server = create_smtp_connection(cfg["smtp_server"], cfg["smtp_port"], sender_email, sender_password)
        server.sendmail(sender_email, [recipient_email], msg.as_string())
        server.quit()
        logger.info(f"[Email Service] OTP email delivered to {recipient_email}")
        return True, "Verification code sent to your email."
    except Exception as e:
        logger.error(f"[Email Service] Failed sending OTP email to {recipient_email}: {e}")
        return False, str(e)


VENUE_MAP = {
    "100ft": "2nd Floor, SS Complex, 64/1, 7th Street, Tatabad, Coimbatore, Tamil Nadu 641012",
    "hopes": "GR complex , 1st floor . 1567 avinashi rd , peelamedu , coimbatore - 641004",
    "kuniyamuthur": "1st floor , AAKIFAH 2017 Complex , Palakkad main rd , near muthoot finance kuniyamuthur - 641008",
}


def get_branch_venue(branch):
    """Returns the physical address for a chosen branch"""
    b = str(branch or "").strip().lower().replace(" ", "").replace("-", "")
    if "hope" in b:
        return VENUE_MAP["hopes"]
    elif "kuniya" in b:
        return VENUE_MAP["kuniyamuthur"]
    else:
        return VENUE_MAP["100ft"]


def format_reporting_time(raw_time):
    """Formats time input into human-readable e.g. 11:00 AM"""
    if not raw_time:
        return "11:00 AM"
    raw = str(raw_time).strip()
    if "AM" in raw.upper() or "PM" in raw.upper():
        return raw.upper()
    try:
        parts = raw.split(":")
        if len(parts) >= 2:
            hour = int(parts[0])
            minute = int(parts[1])
            suffix = "AM" if hour < 12 else "PM"
            h12 = hour % 12
            if h12 == 0:
                h12 = 12
            return f"{h12:02d}:{minute:02d} {suffix}"
    except Exception:
        pass
    return raw


def format_joining_date(raw_date):
    """Formats date into DD/MM/YYYY e.g. 25/11/2026"""
    if not raw_date:
        return datetime.now().strftime("%d/%m/%Y")
    if hasattr(raw_date, "strftime"):
        return raw_date.strftime("%d/%m/%Y")
    raw = str(raw_date).strip()
    if "/" in raw:
        return raw
    try:
        parts = raw.split("-")
        if len(parts) == 3 and len(parts[0]) == 4:
            return f"{parts[2]}/{parts[1]}/{parts[0]}"
    except Exception:
        pass
    return raw


def format_program_selection_title(duration_raw, mode="Offline"):
    """Format opening sentence title: e.g. '15-Day Offline Internship Program' or '1-Month Offline Internship Program'"""
    raw = str(duration_raw or "15 Days").strip()
    raw_lower = raw.lower()
    if "15" in raw_lower:
        period = "15-Day"
    elif "1 month" in raw_lower or raw_lower.startswith("1"):
        period = "1-Month"
    elif "2 month" in raw_lower or raw_lower.startswith("2"):
        period = "2-Month"
    elif "3 month" in raw_lower or raw_lower.startswith("3"):
        period = "3-Month"
    elif "6 month" in raw_lower or raw_lower.startswith("6"):
        period = "6-Month"
    else:
        period = raw.replace("Internship Program", "").strip()
        if "day" in period.lower() and not period.endswith("-Day"):
            period = period.replace("Days", "-Day").replace("days", "-Day")
        elif "month" in period.lower() and not period.endswith("-Month"):
            period = period.replace("Months", "-Month").replace("months", "-Month").replace("Month", "-Month")

    mode_str = mode.capitalize() if mode else "Offline"
    return f"{period} {mode_str} Internship Program"


def format_duration_display(duration_raw):
    """Format display in table: e.g. '15 Days Internship Program'"""
    raw = str(duration_raw or "15 Days Internship Program").strip()
    if not raw:
        return "15 Days Internship Program"
    if "program" not in raw.lower():
        return f"{raw} Internship Program"
    return raw


def build_appointment_letter_plain(data):
    """Builds plain text appointment letter matching user specifications"""
    name = data.get("name") or "Candidate"
    domain = data.get("project_name") or "Artificial Intelligence and Machine Learning"
    mode = data.get("internship_mode") or "Offline"
    duration = data.get("duration") or "15 Days Internship Program"
    program_title = format_program_selection_title(duration, mode)
    duration_display = format_duration_display(duration)
    joining_date = format_joining_date(data.get("start_date"))
    reporting_time = format_reporting_time(data.get("reporting_time"))
    venue = get_branch_venue(data.get("branch"))
    email = data.get("email") or ""
    password = data.get("password") or "(Your registered password)"
    register_number = data.get("register_number") or ""
    portal_url = os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/") + "/internship"

    lines = [
        f"Dear {name},",
        "",
        "Greetings from Wingroo Technologies.",
        "",
        "Congratulations!",
        "",
        f"We are pleased to confirm your selection for the {program_title} at Wingroo Technologies in the domain of {domain}.",
        "",
        "Internship Details:",
        "",
        f"- Candidate Name: {name}",
        f"- Domain: {domain}",
        f"- Duration: {duration_display}",
        f"- Mode: {mode}",
        f"- Joining Date: {joining_date}",
        f"- Reporting Time: {reporting_time}",
        f"- Venue: {venue}",
        "",
        "During the internship period, you will be assigned tasks and projects related to your area of learning and the company's requirements. Your performance, attendance, punctuality, discipline, and quality of work will be evaluated throughout the internship.",
        "",
        "Candidates who demonstrate excellent performance and professional conduct during the internship may be considered for future employment opportunities with Wingroo Technologies, based on organizational requirements.",
        "",
        "You are requested to report to our office on the joining date at the specified time." if mode.lower() != "online" else "You are requested to attend your virtual onboarding session on the joining date at the specified time.",
        "",
        "Kindly bring your college ID card and any necessary documents for verification.",
        "",
        "We look forward to welcoming you to our organization. Wishing you a successful internship!",
        "",
        "--------------------------------------------------",
        "Candidate Portal Login Credentials:",
        f"- Portal URL: {portal_url}",
        f"- Login Email: {email}",
        f"- Password: {password}",
        f"- Register Number: {register_number}",
        "--------------------------------------------------",
        "",
        "Best Regards,",
        "HR Department",
        "Wingroo Technologies",
        "hr@wingrootechnologies.com",
        "9626779609",
    ]
    return "\n".join(lines)


def build_appointment_letter_html(data):
    """Builds clean, executive corporate HTML appointment letter matching user specifications"""
    name = data.get("name") or "Candidate"
    domain = data.get("project_name") or "Artificial Intelligence and Machine Learning"
    mode = data.get("internship_mode") or "Offline"
    duration = data.get("duration") or "15 Days Internship Program"
    program_title = format_program_selection_title(duration, mode)
    duration_display = format_duration_display(duration)
    joining_date = format_joining_date(data.get("start_date"))
    reporting_time = format_reporting_time(data.get("reporting_time"))
    venue = get_branch_venue(data.get("branch"))
    email = data.get("email") or ""
    password = data.get("password") or "(Your registered password)"
    register_number = data.get("register_number") or ""
    portal_url = os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/") + "/internship"

    reporting_instruction = (
        "You are requested to report to our office on the joining date at the specified time."
        if mode.lower() != "online"
        else "You are requested to attend your virtual orientation session on the joining date at the specified time."
    )

    html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Internship Appointment Letter</title>
</head>
<body style="margin: 0; padding: 20px 14px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; font-size: 15px; line-height: 1.65; color: #1e293b;">
  <div style="max-width: 600px; margin: 0 auto;">

    <p style="margin: 0 0 14px 0;">Dear {name},</p>

    <p style="margin: 0 0 14px 0;">Greetings from Wingroo Technologies.</p>

    <p style="margin: 0 0 14px 0; font-weight: 700; color: #0f172a;">Congratulations!</p>

    <p style="margin: 0 0 18px 0;">
      We are pleased to confirm your selection for the <strong>{program_title}</strong> at Wingroo Technologies in the domain of <strong>{domain}</strong>.
    </p>

    <p style="margin: 0 0 8px 0; font-weight: 700; color: #0f172a;">Internship Details:</p>

    <ul style="margin: 0 0 18px 0; padding-left: 20px; line-height: 1.8;">
      <li><strong>Candidate Name:</strong> {name}</li>
      <li><strong>Domain:</strong> {domain}</li>
      <li><strong>Duration:</strong> {duration_display}</li>
      <li><strong>Mode:</strong> {mode}</li>
      <li><strong>Joining Date:</strong> {joining_date}</li>
      <li><strong>Reporting Time:</strong> {reporting_time}</li>
      <li><strong>Venue:</strong> {venue}</li>
    </ul>

    <p style="margin: 0 0 14px 0;">
      During the internship period, you will be assigned tasks and projects related to your area of learning and the company's requirements. Your performance, attendance, punctuality, discipline, and quality of work will be evaluated throughout the internship.
    </p>

    <p style="margin: 0 0 14px 0;">
      Candidates who demonstrate excellent performance and professional conduct during the internship may be considered for future employment opportunities with Wingroo Technologies, based on organizational requirements.
    </p>

    <p style="margin: 0 0 14px 0;">
      {reporting_instruction}
    </p>

    <p style="margin: 0 0 14px 0;">
      Kindly bring your college ID card and any necessary documents for verification.
    </p>

    <p style="margin: 0 0 20px 0;">
      We look forward to welcoming you to our organization. Wishing you a successful internship!
    </p>

    <!-- Candidate Portal Login Credentials -->
    <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-left: 4px solid #4f46e5; border-radius: 6px; padding: 16px 20px; margin: 22px 0;">
      <p style="margin: 0 0 10px 0; font-weight: 700; color: #1e1b4b; font-size: 14px;">Candidate Portal Login Credentials:</p>
      <ul style="margin: 0 0 12px 0; padding-left: 18px; line-height: 1.8; font-size: 14px;">
        <li><strong>Portal URL:</strong> <a href="{portal_url}" style="color: #4f46e5; text-decoration: underline;" target="_blank">{portal_url}</a></li>
        <li><strong>Login Email:</strong> {email}</li>
        <li><strong>Password:</strong> <span style="font-family: monospace; font-weight: 700;">{password}</span></li>
        <li><strong>Register Number:</strong> {register_number}</li>
      </ul>
      <div>
        <a href="{portal_url}" target="_blank" style="display: inline-block; background-color: #4f46e5; color: #ffffff; font-size: 13px; font-weight: 600; padding: 8px 18px; border-radius: 4px; text-decoration: none;">
          Log In to Candidate Portal &rarr;
        </a>
      </div>
    </div>

    <!-- Sign-off -->
    <p style="margin: 24px 0 0 0; line-height: 1.5;">
      Best Regards,<br>
      <strong>HR Department</strong><br>
      Wingroo Technologies<br>
      <a href="mailto:hr@wingrootechnologies.com" style="color: #4f46e5; text-decoration: none;">hr@wingrootechnologies.com</a><br>
      9626779609
    </p>

  </div>
</body>
</html>
"""
    return html


def send_appointment_letter_email(candidate_data):
    """
    Sends the official Appointment Letter email with portal credentials to the registered candidate.
    Returns (success: bool, message: str)
    """
    cfg = get_email_config()
    sender_email = cfg["smtp_email"]
    sender_password = cfg["smtp_password"]

    if not sender_email or not sender_password:
        logger.warning("[Email Service] SMTP credentials not configured. Skipping appointment letter.")
        return False, "SMTP credentials missing"

    candidate_email = candidate_data.get("email")
    if not candidate_email or "@" not in candidate_email:
        return False, "Invalid candidate email address"

    candidate_name = candidate_data.get("name") or "Candidate"

    # User specified exact subject format: Internship Appointment Letter - Candidate name
    subject = f"Internship Appointment Letter - {candidate_name}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Wingroo Technologies <{sender_email}>"
    msg["To"] = candidate_email
    msg["Reply-To"] = "hr@wingrootechnologies.com"

    plain_text = build_appointment_letter_plain(candidate_data)
    html_content = build_appointment_letter_html(candidate_data)

    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    try:
        server = create_smtp_connection(cfg["smtp_server"], cfg["smtp_port"], sender_email, sender_password)
        server.sendmail(sender_email, [candidate_email], msg.as_string())
        server.quit()
        logger.info(f"[Email Service Success] Appointment letter delivered to {candidate_email} ({candidate_name})")
        return True, "Appointment letter delivered successfully."
    except Exception as e:
        logger.error(f"[Email Service Error] Failed sending appointment letter to {candidate_email}: {e}")
        return False, str(e)


def async_send_appointment_letter(candidate_data):
    """
    Fires the appointment letter email in a background daemon thread.
    """
    thread = threading.Thread(
        target=send_appointment_letter_email,
        args=(dict(candidate_data),),
        daemon=True,
        name=f"ApptLetter-{candidate_data.get('email', 'unknown')}"
    )
    thread.start()
    return thread


def send_counseller_credentials_email(counseller_data):
    """
    Sends login credentials and assigned branch details to a newly created/updated Counseller.
    Returns (success: bool, message: str)
    """
    cfg = get_email_config()
    sender_email = cfg["smtp_email"]
    sender_password = cfg["smtp_password"]

    if not sender_email or not sender_password:
        logger.warning("[Email Service] SMTP credentials not configured. Skipping counseller credentials email.")
        return False, "SMTP credentials missing"

    target_email = (counseller_data.get("contact_email") or counseller_data.get("email") or "").strip()
    login_username = (counseller_data.get("username") or counseller_data.get("email") or target_email).strip()
    if not target_email or "@" not in target_email:
        return False, "Invalid counseller email address"

    full_name = counseller_data.get("full_name") or "Counseller"
    branch = counseller_data.get("branch") or "All Branches"
    password = counseller_data.get("password") or "(Unchanged)"
    phone = counseller_data.get("phone") or "Not provided"
    portal_url = "https://wingrootechnologies.com/internship/counseller-login"

    subject = f"Wingroo Counseller Portal Credentials - {branch} Branch"

    plain_text = (
        f"Hello {full_name},\n\n"
        f"Your Wingroo Technologies Counseller account has been configured.\n\n"
        f"Assigned Branch: {branch}\n"
        f"Phone: {phone}\n"
        f"Email: {target_email}\n"
        f"Portal URL: {portal_url}\n"
        f"Login Username: {login_username}\n"
        f"Password: {password}\n\n"
        f"You can view and manage candidates belonging to the {branch} branch.\n\n"
        f"Regards,\nWingroo Technologies Admin Team\n"
    )

    html_content = f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, Helvetica, sans-serif; color: #1e293b; background: #f8fafc; padding: 24px;">
  <div style="max-width: 580px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 28px;">
    <h2 style="margin: 0 0 8px 0; color: #1e1b4b;">Wingroo Counseller Portal Access</h2>
    <p style="margin: 0 0 18px 0; color: #475569; font-size: 14px;">
      Hello <strong>{full_name}</strong>, your Counseller account has been created/updated by the Administrator.
    </p>
    <div style="background: #f1f5f9; border-left: 4px solid #4f46e5; border-radius: 6px; padding: 16px; margin-bottom: 20px; font-size: 14px; line-height: 1.7;">
      <div><strong>Assigned Branch:</strong> {branch}</div>
      <div><strong>Phone:</strong> {phone}</div>
      <div><strong>Email:</strong> {target_email}</div>
      <div><strong>Login Username:</strong> {login_username}</div>
      <div><strong>Password:</strong> <span style="font-family: monospace; font-weight: 700;">{password}</span></div>
    </div>
    <a href="{portal_url}" target="_blank" style="display: inline-block; background: #4f46e5; color: #ffffff; padding: 10px 20px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">
      Sign In to Counseller Portal &rarr;
    </a>
    <p style="margin: 22px 0 0 0; font-size: 12px; color: #64748b;">
      Note: Your dashboard shows candidates assigned to your branch ({branch}).
    </p>
  </div>
</body>
</html>"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Wingroo Technologies <{sender_email}>"
    msg["To"] = target_email
    msg["Reply-To"] = "hr@wingrootechnologies.com"
    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    try:
        server = create_smtp_connection(cfg["smtp_server"], cfg["smtp_port"], sender_email, sender_password)
        server.sendmail(sender_email, [target_email], msg.as_string())
        server.quit()
        logger.info(f"[Email Service Success] Counseller credentials sent to {target_email}")
        return True, "Credentials email delivered."
    except Exception as e:
        logger.error(f"[Email Service Error] Failed sending counseller credentials to {target_email}: {e}")
        return False, str(e)


def async_send_counseller_credentials(counseller_data):
    thread = threading.Thread(
        target=send_counseller_credentials_email,
        args=(dict(counseller_data),),
        daemon=True,
        name=f"CounsellerCreds-{counseller_data.get('email', 'unknown')}"
    )
    thread.start()
    return thread


def _send_email_with_optional_pdf(recipient_email, subject, plain_text, html_content, pdf_bytes=None, pdf_filename=None):
    """Shared SMTP dispatch helper supporting plain/HTML body and an optional PDF attachment."""
    cfg = get_email_config()
    sender_email = cfg["smtp_email"]
    sender_password = cfg["smtp_password"]

    if not sender_email or not sender_password:
        logger.warning("[Email Service] SMTP credentials not configured. Skipping email.")
        return False, "SMTP credentials missing"

    if not recipient_email or "@" not in recipient_email:
        return False, "Invalid recipient email address"

    msg = MIMEMultipart("mixed")
    msg["Subject"] = subject
    msg["From"] = f"Wingroo Technologies <{sender_email}>"
    msg["To"] = recipient_email
    msg["Reply-To"] = "hr@wingrootechnologies.com"

    alt_part = MIMEMultipart("alternative")
    alt_part.attach(MIMEText(plain_text, "plain", "utf-8"))
    alt_part.attach(MIMEText(html_content, "html", "utf-8"))
    msg.attach(alt_part)

    if pdf_bytes:
        att = MIMEApplication(pdf_bytes, _subtype="pdf")
        fname = pdf_filename or "Wingroo-Document.pdf"
        att.add_header("Content-Disposition", "attachment", filename=fname)
        msg.attach(att)

    try:
        server = create_smtp_connection(cfg["smtp_server"], cfg["smtp_port"], sender_email, sender_password)
        server.sendmail(sender_email, [recipient_email], msg.as_string())
        server.quit()
        logger.info(f"[Email Service Success] '{subject}' delivered to {recipient_email}")
        return True, "Email delivered successfully."
    except Exception as e:
        logger.error(f"[Email Service Error] Failed sending '{subject}' to {recipient_email}: {e}")
        return False, str(e)


def send_payment_receipt_email(receipt_data):
    """Send or resend official Internship Payment Receipt email (with PDF attachment) to candidate."""
    candidate_email = (receipt_data.get("email") or "").strip()
    candidate_name = receipt_data.get("name") or "Candidate"
    receipt_no = receipt_data.get("receipt_number") or ""
    branch = receipt_data.get("branch") or "100ft"
    method = receipt_data.get("payment_method") or "Recorded"
    amount = receipt_data.get("payment_amount") or "0"
    amount_disp = "Not needed" if str(amount).strip().lower() == "not needed" else f"Rs. {amount}"
    portal_url = "https://wingrootechnologies.com/internship/login"

    subject = f"Wingroo Payment Receipt ({receipt_no}) - {candidate_name}"
    plain_text = (
        f"Dear {candidate_name},\n\n"
        f"Please find attached your official Payment Receipt from Wingroo Technologies.\n\n"
        f"Receipt No: {receipt_no}\n"
        f"Branch: {branch}\n"
        f"Payment Method: {method}\n"
        f"Amount: {amount_disp}\n\n"
        f"Candidate Portal: {portal_url}\n\n"
        f"Warm regards,\nWingroo Technologies Team\n"
    )
    html_content = f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, Helvetica, sans-serif; color: #1e293b; background: #f8fafc; padding: 24px;">
  <div style="max-width: 580px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 28px;">
    <h2 style="margin: 0 0 8px 0; color: #1e1b4b;">Official Payment Receipt</h2>
    <p style="margin: 0 0 18px 0; color: #475569; font-size: 14px;">
      Dear <strong>{candidate_name}</strong>, please find your official payment receipt attached with this email.
    </p>
    <div style="background: #f0fdf4; border-left: 4px solid #16a34a; border-radius: 6px; padding: 16px; margin-bottom: 20px; font-size: 14px; line-height: 1.7;">
      <div><strong>Receipt Number:</strong> {receipt_no}</div>
      <div><strong>Branch:</strong> {branch}</div>
      <div><strong>Payment Method:</strong> {method}</div>
      <div><strong>Amount:</strong> {amount_disp}</div>
    </div>
    <a href="{portal_url}" target="_blank" style="display: inline-block; background: #16a34a; color: #ffffff; padding: 10px 20px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">
      View in Candidate Portal &rarr;
    </a>
  </div>
</body>
</html>"""

    return _send_email_with_optional_pdf(
        candidate_email,
        subject,
        plain_text,
        html_content,
        pdf_bytes=receipt_data.get("pdf_bytes"),
        pdf_filename=receipt_data.get("pdf_filename"),
    )


def async_send_payment_receipt_email(receipt_data):
    thread = threading.Thread(
        target=send_payment_receipt_email,
        args=(dict(receipt_data),),
        daemon=True,
        name=f"ReceiptMail-{receipt_data.get('email', 'unknown')}"
    )
    thread.start()
    return thread


def send_certificate_email(cert_data):
    """Send or resend official Internship Completion Certificate email (with PDF attachment) to candidate."""
    candidate_email = (cert_data.get("email") or "").strip()
    candidate_name = cert_data.get("student_name") or "Candidate"
    cert_id = cert_data.get("certificate_id") or ""
    project_name = cert_data.get("project_name") or "Internship Program"
    issue_date = cert_data.get("issue_date") or ""
    verify_url = cert_data.get("verification_url") or "https://wingrootechnologies.com/internship/verify"
    portal_url = "https://wingrootechnologies.com/internship/login"

    subject = f"Wingroo Internship Certificate ({cert_id}) - {candidate_name}"
    plain_text = (
        f"Dear {candidate_name},\n\n"
        f"Congratulations! Please find attached your official Wingroo Technologies Internship Certificate.\n\n"
        f"Certificate ID: {cert_id}\n"
        f"Project: {project_name}\n"
        f"Issue Date: {issue_date}\n"
        f"Verify Online: {verify_url}\n"
        f"Candidate Portal: {portal_url}\n\n"
        f"Warm regards,\nWingroo Technologies Team\n"
    )
    html_content = f"""<!DOCTYPE html>
<html>
<body style="font-family: Arial, Helvetica, sans-serif; color: #1e293b; background: #f8fafc; padding: 24px;">
  <div style="max-width: 580px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 28px;">
    <h2 style="margin: 0 0 8px 0; color: #1e1b4b;">Official Internship Certificate</h2>
    <p style="margin: 0 0 18px 0; color: #475569; font-size: 14px;">
      Dear <strong>{candidate_name}</strong>, please find attached your official internship completion certificate from Wingroo Technologies.
    </p>
    <div style="background: #eef2ff; border-left: 4px solid #4f46e5; border-radius: 6px; padding: 16px; margin-bottom: 20px; font-size: 14px; line-height: 1.7;">
      <div><strong>Certificate ID:</strong> {cert_id}</div>
      <div><strong>Project / Domain:</strong> {project_name}</div>
      <div><strong>Issue Date:</strong> {issue_date}</div>
    </div>
    <div style="display: flex; gap: 10px; flex-wrap: wrap;">
      <a href="{verify_url}" target="_blank" style="display: inline-block; background: #4f46e5; color: #ffffff; padding: 10px 18px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">
        Verify Certificate &rarr;
      </a>
      <a href="{portal_url}" target="_blank" style="display: inline-block; background: #0f172a; color: #ffffff; padding: 10px 18px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">
        Candidate Portal
      </a>
    </div>
  </div>
</body>
</html>"""

    return _send_email_with_optional_pdf(
        candidate_email,
        subject,
        plain_text,
        html_content,
        pdf_bytes=cert_data.get("pdf_bytes"),
        pdf_filename=cert_data.get("pdf_filename"),
    )


def async_send_certificate_email(cert_data):
    thread = threading.Thread(
        target=send_certificate_email,
        args=(dict(cert_data),),
        daemon=True,
        name=f"CertMail-{cert_data.get('email', 'unknown')}"
    )
    thread.start()
    return thread


def send_admin_otp_email(to_email, otp_code):
    """Send a 6-digit OTP to the authorized admin verification email."""
    cfg = get_email_config()
    smtp_email = cfg["smtp_email"]
    smtp_password = cfg["smtp_password"]
    subject = "Wingroo Admin Credential Change — OTP Verification"

    plain_text = (
        f"Your Wingroo Admin OTP verification code is: {otp_code}\n\n"
        "This OTP is valid for 10 minutes. Do not share this code with anyone.\n"
        "If you did not request an Admin username/password change, please ignore this email.\n"
    )

    html_content = f"""<!DOCTYPE html>
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; color: #1e293b; background: #f8fafc; padding: 20px;">
  <div style="max-width: 520px; margin: 0 auto; background: #ffffff; border-radius: 12px; padding: 28px; border: 1px solid #e2e8f0;">
    <h2 style="margin: 0 0 10px 0; color: #1e1b4b;">Admin Credential Verification</h2>
    <p style="margin: 0 0 18px 0; color: #475569; font-size: 14px;">
      Use the One-Time Password (OTP) below to verify your identity and update the Wingroo Admin username and password:
    </p>
    <div style="background: #eef2ff; border: 1px dashed #4f46e5; border-radius: 10px; padding: 18px; text-align: center; margin-bottom: 18px;">
      <div style="font-size: 28px; font-weight: 800; letter-spacing: 6px; color: #4f46e5;">{otp_code}</div>
      <div style="font-size: 12px; color: #64748b; margin-top: 6px;">Valid for 10 minutes</div>
    </div>
    <p style="margin: 0; color: #64748b; font-size: 12px;">
      If you did not initiate this request, please ignore this email.
    </p>
  </div>
</body>
</html>"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Wingroo Security <{smtp_email}>"
    msg["To"] = to_email
    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    server = create_smtp_connection(cfg["smtp_server"], cfg["smtp_port"], smtp_email, smtp_password)
    try:
        server.sendmail(smtp_email, [to_email], msg.as_string())
    finally:
        try:
            server.quit()
        except Exception:
            pass
    return True



