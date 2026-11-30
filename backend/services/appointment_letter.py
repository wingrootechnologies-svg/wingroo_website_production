import os
from io import BytesIO
from datetime import datetime
from pathlib import Path
from flask import current_app

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
)
from reportlab.pdfgen import canvas

VENUE_MAP = {
    "100ft": "2nd Floor, SS Complex, 64/1, 7th Street, Tatabad, Coimbatore, Tamil Nadu 641012",
    "hopes": "GR Complex, 1st Floor, 1567 Avinashi Rd, Peelamedu, Coimbatore - 641004",
    "kuniyamuthur": "1st Floor, AAKIFAH 2017 Complex, Palakkad Main Rd, near Muthoot Finance, Kuniyamuthur - 641008",
}


def get_venue(branch):
    """Map branch name to full physical address"""
    b = str(branch or "").strip().lower().replace(" ", "").replace("-", "")
    if "hope" in b:
        return VENUE_MAP["hopes"]
    elif "kuniya" in b:
        return VENUE_MAP["kuniyamuthur"]
    return VENUE_MAP["100ft"]


def format_date(d):
    """Format date to DD/MM/YYYY"""
    if not d:
        return datetime.now().strftime("%d/%m/%Y")
    if hasattr(d, "strftime"):
        return d.strftime("%d/%m/%Y")
    s = str(d).strip()
    if "/" in s:
        return s
    try:
        parts = s.split("-")
        if len(parts) == 3 and len(parts[0]) == 4:
            return f"{parts[2]}/{parts[1]}/{parts[0]}"
    except Exception:
        pass
    return s


def format_time(t):
    """Format time into clean 12-hour AM/PM format"""
    if not t:
        return "11:00 AM"
    s = str(t).strip()
    if "AM" in s.upper() or "PM" in s.upper():
        return s.upper()
    try:
        parts = s.split(":")
        if len(parts) >= 2:
            h = int(parts[0])
            m = int(parts[1])
            suffix = "AM" if h < 12 else "PM"
            h12 = h % 12
            if h12 == 0:
                h12 = 12
            return f"{h12:02d}:{m:02d} {suffix}"
    except Exception:
        pass
    return s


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


def get_letterhead_path():
    candidate_paths = []
    if current_app and current_app.config.get("ASSETS_FOLDER"):
        candidate_paths.append(Path(current_app.config["ASSETS_FOLDER"]) / "wingroo_official_letterhead.pdf")
    candidate_paths.extend([
        Path("assets/wingroo_official_letterhead.pdf"),
        Path("backend/assets/wingroo_official_letterhead.pdf"),
        Path(__file__).resolve().parent.parent / "assets" / "wingroo_official_letterhead.pdf",
    ])
    for p in candidate_paths:
        if p.exists() and p.is_file():
            return str(p)
    return None


def apply_letterhead(content_pdf_bytes, title=None):
    lh_path = get_letterhead_path()
    if not lh_path or not os.path.exists(lh_path):
        return content_pdf_bytes
    try:
        import pypdf
        content_reader = pypdf.PdfReader(BytesIO(content_pdf_bytes))
        writer = pypdf.PdfWriter()
        for page in content_reader.pages:
            lh_reader = pypdf.PdfReader(lh_path)
            bg_page = lh_reader.pages[0]
            page.merge_page(bg_page, over=False)
            writer.add_page(page)

        # Set metadata title for professional browser tab viewing & saving
        metadata = {}
        if content_reader.metadata and content_reader.metadata.title:
            metadata["/Title"] = content_reader.metadata.title
        if title:
            metadata["/Title"] = title
        metadata["/Author"] = "Wingroo Technologies"
        writer.add_metadata(metadata)

        out_buf = BytesIO()
        writer.write(out_buf)
        return out_buf.getvalue()
    except Exception as e:
        print(f"Error applying letterhead: {e}")
        return content_pdf_bytes


class AppointmentCanvas(canvas.Canvas):
    """Canvas that computes total pages and prints header/footer accents"""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, total_pages):
        # If letterhead is used, the pre-printed footer already has company address, phone, website, and ribbon
        if get_letterhead_path():
            return

        self.saveState()
        # Bottom divider
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.75)
        self.line(36, 26, A4[0] - 36, 26)

        # Footer text
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(36, 15, "Wingroo Technologies · Official Internship Appointment Letter · Strictly Confidential")
        self.drawRightString(A4[0] - 36, 15, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def draw_appointment_watermark(canvas_obj, doc):
    """Draw subtle Wingroo logo watermark in the center of the page behind content"""
    # If official letterhead is present, it already contains the authentic background watermark
    if get_letterhead_path():
        return

    assets_dir = Path(current_app.config.get("ASSETS_FOLDER", "assets")) if current_app else Path("assets")
    if not assets_dir.exists():
        assets_dir = Path(__file__).resolve().parent.parent / "assets"
    logo_path = assets_dir / "wingroo_letterhead_logo.png"
    if not logo_path.exists():
        logo_path = assets_dir / "WINGROO.jpeg"
    if logo_path.exists():
        canvas_obj.saveState()
        try:
            canvas_obj.setFillAlpha(0.065)
            canvas_obj.setStrokeAlpha(0.065)
        except Exception:
            pass
        wm_w = 360
        wm_h = 160
        wm_x = (A4[0] - wm_w) / 2
        wm_y = (A4[1] - wm_h) / 2
        canvas_obj.drawImage(
            str(logo_path),
            wm_x,
            wm_y,
            width=wm_w,
            height=wm_h,
            preserveAspectRatio=True,
            mask="auto",
        )
        canvas_obj.restoreState()


def render_appointment_letter_pdf(data):
    """
    Renders high-quality corporate Appointment Letter in PDF format with Wingroo logo.
    When official Wingroo letterhead is present, overlays contents cleanly on it.
    All body text is cleanly justified, credentials aligned, and sign-off is left-aligned.
    Returns bytes of the generated PDF document.
    """
    has_lh = get_letterhead_path() is not None
    top_margin = 135 if has_lh else 24
    bottom_margin = 145 if has_lh else 34
    left_margin = 40 if has_lh else 36
    right_margin = 40 if has_lh else 36

    candidate_name = data.get("name") or data.get("full_name") or "Candidate"
    safe_name = "".join(c for c in candidate_name if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
    while "__" in safe_name:
        safe_name = safe_name.replace("__", "_")
    doc_title = f"Appointment_Letter_{safe_name}" if safe_name else "Appointment_Letter"

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
        title=doc_title,
        author="Wingroo Technologies",
    )

    styles = getSampleStyleSheet()

    # Justified body style for paragraphs
    body_justify = ParagraphStyle(
        "ApptBodyJustify",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.2 if has_lh else 8.8,
        leading=11.5 if has_lh else 13.2,
        alignment=TA_JUSTIFY,
        textColor=colors.HexColor("#1E293B"),
    )

    body_left = ParagraphStyle(
        "ApptBodyLeft",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.2 if has_lh else 8.8,
        leading=11.5 if has_lh else 13.2,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#1E293B"),
    )

    bold_body = ParagraphStyle(
        "ApptBoldBody",
        parent=body_left,
        fontName="Helvetica-Bold",
    )

    title_style = ParagraphStyle(
        "ApptTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11.5 if has_lh else 12,
        leading=14 if has_lh else 15,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0F172A"),
    )

    header_company = ParagraphStyle(
        "HeaderCompany",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=15,
        alignment=TA_RIGHT,
        textColor=colors.HexColor("#0F172A"),
    )

    header_meta = ParagraphStyle(
        "HeaderMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=11,
        alignment=TA_RIGHT,
        textColor=colors.HexColor("#475569"),
    )

    tbl_label = ParagraphStyle(
        "TblLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8 if has_lh else 8.5,
        leading=10.5 if has_lh else 11.5,
        textColor=colors.HexColor("#334155"),
    )

    tbl_val = ParagraphStyle(
        "TblVal",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8 if has_lh else 8.5,
        leading=10.5 if has_lh else 11.5,
        textColor=colors.HexColor("#0F172A"),
    )

    cred_title_style = ParagraphStyle(
        "CredTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8 if has_lh else 8.5,
        leading=10 if has_lh else 11,
        textColor=colors.HexColor("#0F172A"),
    )

    cred_text_style = ParagraphStyle(
        "CredText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8 if has_lh else 8,
        leading=10 if has_lh else 10.5,
        textColor=colors.HexColor("#334155"),
    )

    signoff_style = ParagraphStyle(
        "Signoff",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8 if has_lh else 8.8,
        leading=11 if has_lh else 13,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#1E293B"),
    )

    story = []

    if not has_lh:
        # Fallback header with logo and company meta when official letterhead is absent
        logo_path = None
        try:
            if current_app and current_app.config.get("ASSETS_FOLDER"):
                for fname in ["wingroo_letterhead_logo.png", "WINGROO.jpeg"]:
                    p = Path(current_app.config["ASSETS_FOLDER"]) / fname
                    if p.exists():
                        logo_path = str(p)
                        break
        except Exception:
            pass

        if not logo_path:
            candidate_paths = [
                Path("assets/wingroo_letterhead_logo.png"),
                Path("backend/assets/wingroo_letterhead_logo.png"),
                Path(__file__).parent.parent / "assets" / "wingroo_letterhead_logo.png",
                Path("assets/WINGROO.jpeg"),
                Path("backend/assets/WINGROO.jpeg"),
                Path(__file__).parent.parent / "assets" / "WINGROO.jpeg",
            ]
            for cp in candidate_paths:
                if cp.exists():
                    logo_path = str(cp)
                    break

        logo_img = None
        if logo_path and os.path.exists(logo_path):
            if "wingroo_letterhead_logo.png" in logo_path:
                logo_img = Image(logo_path, width=77, height=56)
            else:
                logo_img = Image(logo_path, width=95, height=63)

        header_text = [
            Paragraph("WINGROO TECHNOLOGIES", header_company),
            Spacer(1, 2),
            Paragraph(
                "Corporate Office: 2nd Floor, SS Complex, 64/1, 7th St, Tatabad, Coimbatore - 641012<br/>"
                "Email: hr@wingrootechnologies.com &nbsp;|&nbsp; Phone: +91 96267 79609<br/>"
                "Website: https://wingrootechnologies.com",
                header_meta
            )
        ]

        header_table = Table([[logo_img or "", header_text]], colWidths=[90, A4[0] - 72 - 90])
        header_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (0, 0), "LEFT"),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 4))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0284C7"), spaceAfter=7, spaceBefore=2))

    # Ref & Date Row
    year = datetime.now().year
    reg_no = data.get("register_number") or "WIN-APPT"
    ref_no = f"WT/INT/{year}/{reg_no}"
    today_str = format_date(data.get("issue_date") or datetime.now().date())

    meta_width = (A4[0] - (80 if has_lh else 72)) / 2
    meta_row = Table([
        [
            Paragraph(f"<b>Ref:</b> {ref_no}", body_left),
            Paragraph(f"<b>Date:</b> {today_str}", ParagraphStyle("RightDate", parent=body_left, alignment=TA_RIGHT)),
        ]
    ], colWidths=[meta_width, meta_width])
    meta_row.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(meta_row)
    story.append(Spacer(1, 4 if has_lh else 6))

    # Title
    story.append(Paragraph("INTERNSHIP APPOINTMENT LETTER", title_style))
    story.append(Spacer(1, 4 if has_lh else 6))

    # Salutation & Opening
    name = data.get("name") or data.get("full_name") or "Candidate"
    domain = data.get("project_name") or "Artificial Intelligence and Machine Learning"
    mode = data.get("internship_mode") or "Offline"
    duration = data.get("duration") or "15 Days Internship Program"
    program_title = format_program_selection_title(duration, mode)
    duration_display = format_duration_display(duration)
    joining_date = format_date(data.get("start_date"))
    venue = get_venue(data.get("branch"))
    email = data.get("email") or ""

    story.append(Paragraph(f"Dear <b>{name}</b>,", body_left))
    story.append(Spacer(1, 2 if has_lh else 3))
    story.append(Paragraph("Greetings from Wingroo Technologies.", body_left))
    story.append(Spacer(1, 2 if has_lh else 3))
    story.append(Paragraph("<b>Congratulations!</b>", bold_body))
    story.append(Spacer(1, 2 if has_lh else 3))
    story.append(Paragraph(
        f"We are pleased to confirm your selection for the <b>{program_title}</b> "
        f"at Wingroo Technologies in the domain of <b>{domain}</b>.",
        body_justify
    ))
    story.append(Spacer(1, 4 if has_lh else 5))

    story.append(Paragraph("<b>Internship Details:</b>", bold_body))
    story.append(Spacer(1, 2 if has_lh else 3))

    # Details Table
    details_data = [
        [Paragraph("Candidate Name", tbl_label), Paragraph(f"<b>{name}</b>", tbl_val)],
        [Paragraph("Domain / Project", tbl_label), Paragraph(domain, tbl_val)],
        [Paragraph("Program Duration", tbl_label), Paragraph(duration_display, tbl_val)],
        [Paragraph("Internship Mode", tbl_label), Paragraph(mode, tbl_val)],
        [Paragraph("Joining Date", tbl_label), Paragraph(joining_date, tbl_val)],
    ]
    if data.get("reporting_time"):
        details_data.append([Paragraph("Reporting Time", tbl_label), Paragraph(format_time(data.get("reporting_time")), tbl_val)])
    details_data.append([Paragraph("Reporting Venue", tbl_label), Paragraph(venue, tbl_val)])

    tbl_content_w = A4[0] - (80 if has_lh else 72)
    details_tbl = Table(details_data, colWidths=[120 if has_lh else 130, tbl_content_w - (120 if has_lh else 130)])
    details_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFFFFF")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#F8FAFC"), colors.HexColor("#FFFFFF")]),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5 if has_lh else 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 if has_lh else 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 6 if has_lh else 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6 if has_lh else 7),
    ]))
    story.append(details_tbl)
    story.append(Spacer(1, 4 if has_lh else 5))

    # Clauses (ALL JUSTIFIED)
    story.append(Paragraph(
        "During the internship period, you will be assigned tasks and projects related to your area of learning "
        "and the company's requirements. Your performance, attendance, punctuality, discipline, and quality of work "
        "will be evaluated throughout the internship.",
        body_justify
    ))
    story.append(Spacer(1, 2 if has_lh else 3))

    story.append(Paragraph(
        "Candidates who demonstrate excellent performance and professional conduct during the internship may be "
        "considered for future employment opportunities with Wingroo Technologies, based on organizational requirements.",
        body_justify
    ))
    story.append(Spacer(1, 2 if has_lh else 3))

    reporting_note = (
        "You are requested to report to our office on the joining date at the specified time."
        if mode.lower() != "online"
        else "You are requested to attend your virtual orientation session on the joining date at the specified time."
    )
    story.append(Paragraph(reporting_note, body_justify))
    story.append(Spacer(1, 2 if has_lh else 3))

    story.append(Paragraph("Kindly bring your college ID card and any necessary documents for verification.", body_justify))
    story.append(Spacer(1, 2 if has_lh else 3))

    story.append(Paragraph("We look forward to welcoming you to our organization. Wishing you a successful internship!", body_justify))
    story.append(Spacer(1, 4 if has_lh else 6))

    # Candidate Portal Login Credentials Box (Properly structured, aligned and fully visible)
    portal_url = "https://wingrootechnologies.com/internship"

    cred_grid = Table([
        [
            Paragraph(f"<b>Portal URL:</b> <font color='#0284c7'>{portal_url}</font>", cred_text_style),
            Paragraph(f"<b>Login Email:</b> {email}", cred_text_style),
            Paragraph(f"<b>Register No:</b> {reg_no}", cred_text_style),
        ]
    ], colWidths=[205, 195, tbl_content_w - 400])
    cred_grid.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))

    cred_box_data = [
        [Paragraph("<b>Candidate Portal Login Credentials:</b>", cred_title_style)],
        [Spacer(1, 2 if has_lh else 3)],
        [cred_grid]
    ]
    cred_tbl = Table(cred_box_data, colWidths=[tbl_content_w])
    cred_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, colors.HexColor("#0284C7")),
        ("TOPPADDING", (0, 0), (-1, -1), 3 if has_lh else 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4 if has_lh else 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8 if has_lh else 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8 if has_lh else 9),
    ]))
    story.append(cred_tbl)
    story.append(Spacer(1, 5 if has_lh else 8))

    # Sign-off (HR Department) - STRICTLY LEFT ALIGNED
    story.append(Paragraph("Best Regards,", bold_body))
    story.append(Spacer(1, 1 if has_lh else 2))
    story.append(Paragraph(
        "<b>HR Department</b><br/>"
        "Wingroo Technologies<br/>"
        "<font color='#0284c7'>hr@wingrootechnologies.com</font><br/>"
        "+91 96267 79609",
        signoff_style
    ))

    # Build document
    doc.build(
        story,
        canvasmaker=AppointmentCanvas,
        onFirstPage=draw_appointment_watermark,
        onLaterPages=draw_appointment_watermark,
    )
    pdf_bytes = buffer.getvalue()
    buffer.close()

    if has_lh:
        pdf_bytes = apply_letterhead(pdf_bytes, title=doc_title)

    return pdf_bytes
