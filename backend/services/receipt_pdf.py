import os
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


def _get_wingroo_logo_path():
    base_assets = Path(__file__).resolve().parent.parent / "assets"
    for fname in ("wingroo_letterhead_logo.png", "WINGROO.jpeg"):
        p = base_assets / fname
        if p.exists() and p.is_file():
            return str(p)
    return None


def render_payment_receipt_pdf(receipt_data):
    """
    Renders a clean, executive payment receipt PDF with Wingroo logo,
    complete candidate details aligned from the middle of the sheet, and amount summary.
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    # Colors
    brand_navy = colors.HexColor("#1e1b4b")
    accent_indigo = colors.HexColor("#4f46e5")
    slate_dark = colors.HexColor("#1e293b")
    slate_muted = colors.HexColor("#64748b")
    border_light = colors.HexColor("#cbd5e1")
    bg_soft = colors.HexColor("#f8fafc")
    green_badge = colors.HexColor("#15803d")
    green_bg = colors.HexColor("#dcfce7")

    card_x = 18 * mm
    card_w = width - 36 * mm
    card_top = height - 18 * mm

    # Halfway horizontal mark so values start cleanly from the middle of the sheet
    mid_x = card_x + card_w * 0.44
    val_w = (card_x + card_w - 10 * mm) - mid_x

    val_style = ParagraphStyle(
        "ReceiptVal",
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12.5,
        textColor=slate_dark,
    )

    dept = (receipt_data.get("department") or "").strip()
    course = (receipt_data.get("course") or "").strip()
    dept_course = " / ".join(x for x in (dept, course) if x) or "—"

    start_d = receipt_data.get("start_date") or ""
    end_d = receipt_data.get("end_date") or ""
    mode = receipt_data.get("internship_mode") or "Offline"
    mode_dates = f"{mode}"
    if start_d:
        mode_dates += f" · {start_d}"
    if end_d:
        mode_dates += f" to {end_d}"

    details = [
        ("Candidate Name", receipt_data.get("student_name") or "—"),
        ("Candidate Category", receipt_data.get("candidate_category") or "College Intern"),
        ("Register Number", receipt_data.get("register_number") or "—"),
        ("Gender", (receipt_data.get("gender") or "—").title()),
        ("Mobile Number", receipt_data.get("mobile_number") or "—"),
        ("Email Address", receipt_data.get("email") or "—"),
        ("Institution / College", receipt_data.get("college_name") or "—"),
        ("Department / Course", dept_course),
        ("Program / Domain", receipt_data.get("project_name") or "—"),
        ("Program Duration", receipt_data.get("duration") or "—"),
        ("Mode & Schedule", mode_dates),
        ("Payment Method", receipt_data.get("payment_method") or "—"),
        ("Collected By", receipt_data.get("counseller_name") or "Wingroo Counseller"),
    ]

    measured_rows = []
    rows_total_h = 0.0
    for label, raw_val in details:
        p = Paragraph(escape(str(raw_val or "—")), val_style)
        _, ph = p.wrap(val_w, 80)
        row_h = max(ph, 12) + 4.2 * mm
        measured_rows.append((label, p, ph, row_h))
        rows_total_h += row_h

    header_h = 28 * mm
    meta_h = 16 * mm
    body_top_pad = 10 * mm
    amt_box_h = 16 * mm
    amt_top_pad = 6 * mm
    footer_area_h = 18 * mm

    card_h = header_h + meta_h + body_top_pad + rows_total_h + amt_top_pad + amt_box_h + footer_area_h
    card_y = card_top - card_h

    # Outer receipt card border & white base
    c.setFillColor(colors.white)
    c.setStrokeColor(border_light)
    c.setLineWidth(1)
    c.roundRect(card_x, card_y, card_w, card_h, 6, stroke=1, fill=1)

    # Clean white header with Wingroo Logo on left
    logo_path = _get_wingroo_logo_path()
    title_x = card_x + 10 * mm
    if logo_path:
        try:
            c.drawImage(
                ImageReader(logo_path),
                card_x + 10 * mm,
                card_top - 22.5 * mm,
                width=27 * mm,
                height=17 * mm,
                preserveAspectRatio=True,
                mask="auto",
            )
            title_x = card_x + 41 * mm
        except Exception:
            pass

    c.setFillColor(brand_navy)
    c.setFont("Helvetica-Bold", 14.5)
    c.drawString(title_x, card_top - 11.5 * mm, "WINGROO TECHNOLOGIES")
    c.setFillColor(accent_indigo)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(title_x, card_top - 17 * mm, "Official Payment Receipt")
    c.setFillColor(slate_muted)
    c.setFont("Helvetica", 8.5)
    c.drawString(title_x, card_top - 22 * mm, "Internship & Certification Program")

    # Status pill on header right
    amt_raw = receipt_data.get("payment_amount") or "0"
    is_not_needed = str(amt_raw).strip().lower() == "not needed"
    pill_text = "CONFIRMED" if is_not_needed else "PAID"
    pill_w = 26 * mm
    pill_h = 8 * mm
    pill_x = card_x + card_w - pill_w - 10 * mm
    pill_y = card_top - 17 * mm
    c.setFillColor(colors.HexColor("#e0e7ff") if is_not_needed else green_bg)
    c.roundRect(pill_x, pill_y, pill_w, pill_h, 4, stroke=0, fill=1)
    c.setFillColor(accent_indigo if is_not_needed else green_badge)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString(pill_x + pill_w / 2, pill_y + 2.6 * mm, pill_text)

    # Accent divider below header
    c.setStrokeColor(accent_indigo)
    c.setLineWidth(1.6)
    c.line(card_x + 1, card_top - header_h, card_x + card_w - 1, card_top - header_h)

    # Receipt metadata strip
    meta_top = card_top - header_h
    meta_bottom = meta_top - meta_h
    c.setFillColor(bg_soft)
    c.rect(card_x + 1, meta_bottom, card_w - 2, meta_h, stroke=0, fill=1)
    c.setStrokeColor(border_light)
    c.setLineWidth(0.8)
    c.line(card_x, meta_bottom, card_x + card_w, meta_bottom)

    c.setFillColor(slate_muted)
    c.setFont("Helvetica", 8)
    c.drawString(card_x + 10 * mm, meta_top - 5.5 * mm, "RECEIPT NO")
    c.drawString(mid_x, meta_top - 5.5 * mm, "DATE")
    c.drawString(card_x + card_w * 0.74, meta_top - 5.5 * mm, "BRANCH")

    c.setFillColor(slate_dark)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(card_x + 10 * mm, meta_top - 11.5 * mm, str(receipt_data.get("receipt_number") or "WR-RCP"))
    rec_date = receipt_data.get("receipt_date") or date.today().strftime("%d %b %Y")
    c.drawString(mid_x, meta_top - 11.5 * mm, str(rec_date))
    c.drawString(card_x + card_w * 0.74, meta_top - 11.5 * mm, str(receipt_data.get("branch") or "100ft"))

    # Details rows — labels on left, values aligned starting at halfway point (mid_x)
    cur_top = meta_bottom - body_top_pad
    for label, p_val, ph, row_h in measured_rows:
        text_y = cur_top - 3.5 * mm
        c.setFillColor(slate_muted)
        c.setFont("Helvetica", 9.2)
        c.drawString(card_x + 10 * mm, text_y, label)
        c.drawString(mid_x - 4.5 * mm, text_y, ":")

        # Align top of Paragraph cleanly with label baseline
        p_val.drawOn(c, mid_x, text_y + 9 - ph)

        line_y = cur_top - row_h + 1.5 * mm
        c.setStrokeColor(colors.HexColor("#f1f5f9"))
        c.setLineWidth(0.7)
        c.line(card_x + 10 * mm, line_y, card_x + card_w - 10 * mm, line_y)
        cur_top -= row_h

    # Amount Highlight Box (label left, amount aligned from mid_x!)
    amt_top = cur_top - amt_top_pad + 2 * mm
    amt_y = amt_top - amt_box_h
    c.setFillColor(colors.HexColor("#eef2ff"))
    c.setStrokeColor(accent_indigo)
    c.setLineWidth(1)
    c.roundRect(card_x + 10 * mm, amt_y, card_w - 20 * mm, amt_box_h, 5, stroke=1, fill=1)

    c.setFillColor(brand_navy)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(card_x + 15 * mm, amt_y + 6 * mm, "Total Amount Paid")

    if is_not_needed:
        amt_fmt = "Not needed"
    else:
        try:
            amt_fmt = f"Rs. {float(str(amt_raw).replace(',', '').replace('Rs.', '').replace('₹', '').strip()):,.2f}"
        except Exception:
            amt_fmt = f"Rs. {amt_raw}"
    c.setFont("Helvetica-Bold", 13.5)
    c.setFillColor(accent_indigo)
    c.drawString(mid_x, amt_y + 5.5 * mm, amt_fmt)

    # Footer note inside card
    c.setFillColor(slate_muted)
    c.setFont("Helvetica", 8)
    c.drawString(card_x + 10 * mm, card_y + 7 * mm, "This is a system-generated official payment receipt issued by Wingroo Technologies.")
    c.setFont("Helvetica-Bold", 8.5)
    c.drawRightString(card_x + card_w - 10 * mm, card_y + 7 * mm, "Authorized Receipt")

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()


def render_consolidated_report_pdf(report_data, filter_label="All Branches & All Dates"):
    """
    Renders a clean Consolidated Collection & Candidate Report PDF for Admin download.
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    brand_navy = colors.HexColor("#1e1b4b")
    slate_dark = colors.HexColor("#1e293b")
    slate_muted = colors.HexColor("#64748b")
    border_light = colors.HexColor("#cbd5e1")
    header_bg = colors.HexColor("#f1f5f9")

    def draw_header():
        c.setFillColor(brand_navy)
        c.rect(0, height - 24 * mm, width, 24 * mm, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 15)
        c.drawString(16 * mm, height - 11 * mm, "WINGROO TECHNOLOGIES - CONSOLIDATED REPORT")
        c.setFont("Helvetica", 9)
        c.setFillColor(colors.HexColor("#cbd5e1"))
        c.drawString(16 * mm, height - 17.5 * mm, f"Scope: {filter_label}  |  Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}")

    draw_header()
    y = height - 34 * mm

    # 1. Summary KPIs
    summary = report_data.get("summary", {})
    c.setFillColor(slate_dark)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(16 * mm, y, "1. Overall Summary")
    y -= 6 * mm

    kpis = [
        ("Total Candidates", str(summary.get("total_candidates", 0))),
        ("Sent to Admin", str(summary.get("sent_to_admin_count", 0))),
        ("Approved", str(summary.get("approved_count", 0))),
        ("Cash Collected", f"Rs. {summary.get('cash_amount', 0):,.2f}"),
        ("UPI Collected", f"Rs. {summary.get('upi_amount', 0):,.2f}"),
        ("Total Amount Collected", f"Rs. {summary.get('total_amount_collected', 0):,.2f}"),
    ]

    box_w = (width - 32 * mm - 8 * mm) / 3
    box_h = 15 * mm
    for idx, (lbl, val) in enumerate(kpis):
        col = idx % 3
        row = idx // 3
        bx = 16 * mm + col * (box_w + 4 * mm)
        by = y - (row + 1) * box_h - row * 4 * mm
        c.setFillColor(colors.HexColor("#f8fafc"))
        c.setStrokeColor(border_light)
        c.roundRect(bx, by, box_w, box_h, 4, stroke=1, fill=1)
        c.setFillColor(slate_muted)
        c.setFont("Helvetica", 8)
        c.drawString(bx + 4 * mm, by + 9.5 * mm, lbl)
        c.setFillColor(brand_navy)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(bx + 4 * mm, by + 3.5 * mm, val)

    y = y - 2 * box_h - 14 * mm

    # 2. Branch-Wise Summary Table
    c.setFillColor(slate_dark)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(16 * mm, y, "2. Branch-Wise Breakdown")
    y -= 6 * mm

    cols_b = [
        ("Branch", 16 * mm, "L"),
        ("Candidates", 58 * mm, "R"),
        ("Sent", 78 * mm, "R"),
        ("Approved", 98 * mm, "R"),
        ("Cash (Rs.)", 132 * mm, "R"),
        ("UPI (Rs.)", 162 * mm, "R"),
        ("Total (Rs.)", 194 * mm, "R"),
    ]
    c.setFillColor(header_bg)
    c.rect(16 * mm, y - 5 * mm, width - 32 * mm, 7 * mm, stroke=0, fill=1)
    c.setFillColor(slate_dark)
    c.setFont("Helvetica-Bold", 8.5)
    for title, x, align in cols_b:
        if align == "R":
            c.drawRightString(x, y - 3 * mm, title)
        else:
            c.drawString(x + 2 * mm, y - 3 * mm, title)
    y -= 9.5 * mm

    c.setFont("Helvetica", 8.5)
    for b in report_data.get("branch_wise", []):
        if y < 25 * mm:
            c.showPage()
            draw_header()
            y = height - 34 * mm
        c.setFillColor(slate_dark)
        c.drawString(18 * mm, y, str(b.get("branch") or "—"))
        c.drawRightString(58 * mm, y, str(b.get("total_candidates", 0)))
        c.drawRightString(78 * mm, y, str(b.get("sent_to_admin_count", 0)))
        c.drawRightString(98 * mm, y, str(b.get("approved_count", 0)))
        c.drawRightString(132 * mm, y, f"{b.get('cash_amount', 0):,.2f}")
        c.drawRightString(162 * mm, y, f"{b.get('upi_amount', 0):,.2f}")
        c.drawRightString(194 * mm, y, f"{b.get('total_amount', 0):,.2f}")
        c.setStrokeColor(colors.HexColor("#e2e8f0"))
        c.line(16 * mm, y - 2.5 * mm, width - 16 * mm, y - 2.5 * mm)
        y -= 6.5 * mm

    # Grand total row
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(brand_navy)
    c.drawString(18 * mm, y, "GRAND TOTAL")
    c.drawRightString(58 * mm, y, str(summary.get("total_candidates", 0)))
    c.drawRightString(78 * mm, y, str(summary.get("sent_to_admin_count", 0)))
    c.drawRightString(98 * mm, y, str(summary.get("approved_count", 0)))
    c.drawRightString(132 * mm, y, f"{summary.get('cash_amount', 0):,.2f}")
    c.drawRightString(162 * mm, y, f"{summary.get('upi_amount', 0):,.2f}")
    c.drawRightString(194 * mm, y, f"{summary.get('total_amount_collected', 0):,.2f}")
    y -= 12 * mm

    # 3. Candidate Payment Records
    if y < 40 * mm:
        c.showPage()
        draw_header()
        y = height - 34 * mm

    c.setFillColor(slate_dark)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(16 * mm, y, "3. Candidate Payment Details")
    y -= 6 * mm

    def draw_rec_header(cur_y):
        c.setFillColor(header_bg)
        c.rect(16 * mm, cur_y - 5 * mm, width - 32 * mm, 7 * mm, stroke=0, fill=1)
        c.setFillColor(slate_dark)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(18 * mm, cur_y - 3 * mm, "Candidate")
        c.drawString(62 * mm, cur_y - 3 * mm, "Branch")
        c.drawString(84 * mm, cur_y - 3 * mm, "Method")
        c.drawRightString(120 * mm, cur_y - 3 * mm, "Amount (Rs.)")
        c.drawString(125 * mm, cur_y - 3 * mm, "Receipt No")
        c.drawString(164 * mm, cur_y - 3 * mm, "Status")
        return cur_y - 9.5 * mm

    y = draw_rec_header(y)
    c.setFont("Helvetica", 8)
    for rec in report_data.get("records", []):
        if y < 20 * mm:
            c.showPage()
            draw_header()
            y = draw_rec_header(height - 34 * mm)
            c.setFont("Helvetica", 8)
        name = str(rec.get("full_name") or "")[:24]
        c.setFillColor(slate_dark)
        c.drawString(18 * mm, y, name)
        c.drawString(62 * mm, y, str(rec.get("branch") or "100ft")[:12])
        c.drawString(84 * mm, y, str(rec.get("payment_method") or "—"))
        amt = rec.get("payment_amount")
        if amt:
            try:
                amt_cell = f"{float(amt):,.2f}"
            except (TypeError, ValueError):
                amt_cell = str(amt)[:16]
        else:
            amt_cell = "—"
        c.drawRightString(120 * mm, y, amt_cell)
        c.drawString(125 * mm, cur_y := y, str(rec.get("receipt_number") or "—")[:19])
        c.drawString(164 * mm, y, str(rec.get("status") or "REGISTERED")[:16])
        c.setStrokeColor(colors.HexColor("#f1f5f9"))
        c.line(16 * mm, y - 2.3 * mm, width - 16 * mm, y - 2.3 * mm)
        y -= 6 * mm

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()


def render_internship_receipt_pdf(internship):
    """Shared helper to build and render a candidate's complete payment receipt PDF."""
    user = internship.student
    profile = getattr(user, "profile", None)
    branch = (
        (getattr(profile, "branch", None) if profile else None)
        or getattr(internship, "branch", None)
        or "100ft"
    )
    cand_type = getattr(profile, "candidate_type", "COLLEGE_INTERN") if profile else "COLLEGE_INTERN"
    cand_label_map = {
        "PROJECT_CLIENT": "Project Client Candidate",
        "INTERNSHIP_EVENT": "Internship & Event Candidate",
        "COLLEGE_INTERN": "College Intern",
        "SCHOOL_STUDENT": "School Student Intern",
        "COLLEGE_COMPLETED": "College Completed Intern",
    }
    rec_dt = getattr(internship, "receipt_generated_at", None) or getattr(internship, "sent_to_admin_at", None)
    return render_payment_receipt_pdf({
        "receipt_number": internship.receipt_number,
        "receipt_date": rec_dt.strftime("%d %b %Y") if rec_dt else date.today().strftime("%d %b %Y"),
        "branch": branch,
        "student_name": user.full_name,
        "candidate_category": cand_label_map.get(cand_type, "College Intern"),
        "register_number": getattr(profile, "register_number", "") if profile else "",
        "gender": getattr(profile, "gender", "") if profile else "",
        "mobile_number": getattr(profile, "mobile_number", "") if profile else "",
        "email": user.email,
        "college_name": getattr(profile, "college_name", "") if profile else "",
        "department": getattr(profile, "department", "") if profile else "",
        "course": getattr(profile, "course", "") if profile else "",
        "project_name": internship.project_name or "",
        "duration": getattr(internship, "duration", None) or (getattr(profile, "duration", None) if profile else None) or "",
        "internship_mode": getattr(internship, "internship_mode", None) or (getattr(profile, "internship_mode", None) if profile else None) or "Offline",
        "start_date": internship.start_date.strftime("%d %b %Y") if getattr(internship, "start_date", None) else "",
        "end_date": internship.end_date.strftime("%d %b %Y") if getattr(internship, "end_date", None) else "",
        "payment_method": internship.payment_method or "",
        "payment_amount": internship.payment_amount or "0",
        "counseller_name": getattr(internship, "counseller_name", None) or "Wingroo Counseller",
    })
