from datetime import date, datetime
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def render_payment_receipt_pdf(receipt_data):
    """
    Renders a simple, clean, professional payment receipt PDF for a candidate.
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

    # Outer receipt card border
    card_x = 22 * mm
    card_w = width - 44 * mm
    card_top = height - 24 * mm
    card_h = 175 * mm
    card_y = card_top - card_h

    c.setStrokeColor(border_light)
    c.setLineWidth(1)
    c.roundRect(card_x, card_y, card_w, card_h, 6, stroke=1, fill=0)

    # Top header band
    header_h = 26 * mm
    c.setFillColor(brand_navy)
    c.roundRect(card_x, card_top - header_h, card_w, header_h, 6, stroke=0, fill=1)
    # Square off bottom corners of header band
    c.rect(card_x, card_top - header_h, card_w, 6, stroke=0, fill=1)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(card_x + 12 * mm, card_top - 11 * mm, "WINGROO TECHNOLOGIES")
    c.setFont("Helvetica", 9.5)
    c.setFillColor(colors.HexColor("#cbd5e1"))
    c.drawString(card_x + 12 * mm, card_top - 17.5 * mm, "Official Payment Receipt · Internship & Certification Program")

    # Paid pill on header right
    pill_w = 24 * mm
    pill_h = 8 * mm
    pill_x = card_x + card_w - pill_w - 10 * mm
    pill_y = card_top - 16 * mm
    c.setFillColor(green_bg)
    c.roundRect(pill_x, pill_y, pill_w, pill_h, 4, stroke=0, fill=1)
    c.setFillColor(green_badge)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(pill_x + pill_w / 2, pill_y + 2.5 * mm, "PAID")

    # Receipt metadata strip
    meta_y = card_top - header_h - 14 * mm
    c.setFillColor(bg_soft)
    c.rect(card_x + 1, meta_y - 4 * mm, card_w - 2, 16 * mm, stroke=0, fill=1)
    c.setStrokeColor(border_light)
    c.line(card_x, meta_y - 4 * mm, card_x + card_w, meta_y - 4 * mm)

    c.setFillColor(slate_muted)
    c.setFont("Helvetica", 8.5)
    c.drawString(card_x + 12 * mm, meta_y + 6 * mm, "RECEIPT NO")
    c.drawString(card_x + 82 * mm, meta_y + 6 * mm, "DATE")
    c.drawString(card_x + 128 * mm, meta_y + 6 * mm, "BRANCH")

    c.setFillColor(slate_dark)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(card_x + 12 * mm, meta_y - 0.5 * mm, str(receipt_data.get("receipt_number") or "WR-RCP"))
    rec_date = receipt_data.get("receipt_date") or date.today().strftime("%d %b %Y")
    c.drawString(card_x + 82 * mm, meta_y - 0.5 * mm, str(rec_date))
    c.drawString(card_x + 128 * mm, meta_y - 0.5 * mm, str(receipt_data.get("branch") or "100ft"))

    # Candidate & Program Details rows
    y = meta_y - 16 * mm
    details = [
        ("Candidate Name", receipt_data.get("student_name") or "—"),
        ("Register Number", receipt_data.get("register_number") or "—"),
        ("Email Address", receipt_data.get("email") or "—"),
        ("Institution / College", receipt_data.get("college_name") or "—"),
        ("Program / Domain", receipt_data.get("project_name") or "—"),
        ("Program Duration", receipt_data.get("duration") or "—"),
        ("Payment Method", receipt_data.get("payment_method") or "—"),
        ("Collected By", receipt_data.get("counseller_name") or "Wingroo Counseller"),
    ]

    row_step = 10.5 * mm
    for label, val in details:
        c.setFillColor(slate_muted)
        c.setFont("Helvetica", 9.5)
        c.drawString(card_x + 12 * mm, y, label)

        c.setFillColor(slate_dark)
        c.setFont("Helvetica-Bold", 10)
        val_str = str(val)
        if len(val_str) > 54:
            val_str = val_str[:51] + "..."
        c.drawRightString(card_x + card_w - 12 * mm, y, val_str)

        c.setStrokeColor(colors.HexColor("#f1f5f9"))
        c.setLineWidth(0.7)
        c.line(card_x + 12 * mm, y - 3.2 * mm, card_x + card_w - 12 * mm, y - 3.2 * mm)
        y -= row_step

    # Amount Highlight Box
    amt_y = y - 6 * mm
    c.setFillColor(colors.HexColor("#eef2ff"))
    c.setStrokeColor(accent_indigo)
    c.setLineWidth(1)
    c.roundRect(card_x + 12 * mm, amt_y - 5 * mm, card_w - 24 * mm, 16 * mm, 5, stroke=1, fill=1)

    c.setFillColor(brand_navy)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(card_x + 18 * mm, amt_y + 1.5 * mm, "Total Amount Paid")

    amt_raw = receipt_data.get("payment_amount") or "0"
    if str(amt_raw).strip().lower() == "not needed":
        amt_fmt = "Not needed"
    else:
        try:
            amt_fmt = f"Rs. {float(amt_raw):,.2f}"
        except Exception:
            amt_fmt = f"Rs. {amt_raw}"
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(accent_indigo)
    c.drawRightString(card_x + card_w - 18 * mm, amt_y + 1 * mm, amt_fmt)

    # Footer / Signature note inside card
    c.setFillColor(slate_muted)
    c.setFont("Helvetica", 8.5)
    c.drawString(card_x + 12 * mm, card_y + 12 * mm, "This is a system-generated official payment receipt issued by Wingroo Technologies.")
    c.setFont("Helvetica-Bold", 8.5)
    c.drawRightString(card_x + card_w - 12 * mm, card_y + 12 * mm, "Authorized Receipt")

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.getvalue()


def render_internship_receipt_pdf(internship):
    """Shared helper to build and render a candidate's payment receipt PDF."""
    user = internship.student
    profile = getattr(user, "profile", None)
    branch = (
        (getattr(profile, "branch", None) if profile else None)
        or getattr(internship, "branch", None)
        or "100ft"
    )
    rec_dt = getattr(internship, "receipt_generated_at", None) or getattr(internship, "sent_to_admin_at", None)
    return render_payment_receipt_pdf({
        "receipt_number": internship.receipt_number,
        "receipt_date": rec_dt.strftime("%d %b %Y") if rec_dt else date.today().strftime("%d %b %Y"),
        "branch": branch,
        "student_name": user.full_name,
        "register_number": getattr(profile, "register_number", "") if profile else "",
        "email": user.email,
        "college_name": getattr(profile, "college_name", "") if profile else "",
        "project_name": internship.project_name or "",
        "duration": getattr(internship, "duration", None) or (getattr(profile, "duration", None) if profile else None) or "",
        "payment_method": internship.payment_method or "",
        "payment_amount": internship.payment_amount or "0",
        "counseller_name": getattr(internship, "counseller_name", None) or "Wingroo Counseller",
    })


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
    """Shared helper to build and render a candidate's payment receipt PDF."""
    user = internship.student
    profile = getattr(user, "profile", None)
    branch = (
        (getattr(profile, "branch", None) if profile else None)
        or getattr(internship, "branch", None)
        or "100ft"
    )
    rec_dt = getattr(internship, "receipt_generated_at", None) or getattr(internship, "sent_to_admin_at", None)
    return render_payment_receipt_pdf({
        "receipt_number": internship.receipt_number,
        "receipt_date": rec_dt.strftime("%d %b %Y") if rec_dt else date.today().strftime("%d %b %Y"),
        "branch": branch,
        "student_name": user.full_name,
        "register_number": getattr(profile, "register_number", "") if profile else "",
        "email": user.email,
        "college_name": getattr(profile, "college_name", "") if profile else "",
        "project_name": internship.project_name or "",
        "duration": getattr(internship, "duration", None) or (getattr(profile, "duration", None) if profile else None) or "",
        "payment_method": internship.payment_method or "",
        "payment_amount": internship.payment_amount or "0",
        "counseller_name": getattr(internship, "counseller_name", None) or "Wingroo Counseller",
    })
