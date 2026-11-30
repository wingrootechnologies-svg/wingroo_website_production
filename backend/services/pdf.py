import os
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from flask import current_app
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import qrcode


def snapshot_data(internship):
    """
    Extract immutable snapshot dictionary for certificate issuance.
    """
    student = internship.student
    profile = student.profile if student else None
    return {
        "student_name": student.full_name if student else "",
        "gender": profile.gender if profile else "MALE",
        "candidate_type": getattr(profile, "candidate_type", "COLLEGE_INTERN") if profile else "COLLEGE_INTERN",
        "institution_name": profile.college_name if profile else "",
        "department": profile.department if profile else "",
        "course": profile.course if profile else "",
        "register_number": profile.register_number if profile else "",
        "project_name": internship.project_name,
        "start_date": internship.start_date.isoformat() if internship.start_date else None,
        "end_date": internship.end_date.isoformat() if internship.end_date else None,
        "selfie_photo": profile.selfie_photo if profile else None,
        "college_id_card": profile.college_id_card if profile else None,
    }


def load_and_prepare_photo(photo_ref, media_folder_path, target_width=75, target_height=92):
    """
    Load candidate photo from relative path, absolute path, or base64 data URI.
    Crops to passport proportions (target_width : target_height),
    auto-orients based on EXIF, and returns an ImageReader object or None.
    """
    if not photo_ref:
        return None
    try:
        from PIL import Image, ImageOps
        import base64
        from io import BytesIO

        img = None
        if isinstance(photo_ref, str) and photo_ref.startswith("data:"):
            _, encoded = photo_ref.split(";base64,", 1)
            raw_bytes = base64.b64decode(encoded)
            img = Image.open(BytesIO(raw_bytes))
        else:
            media_p = Path(media_folder_path) if media_folder_path else Path(".")
            candidate_paths = [
                media_p / photo_ref,
                Path(photo_ref),
                media_p / "selfies" / Path(photo_ref).name,
                media_p / "uploads" / Path(photo_ref).name,
                media_p / "college_ids" / Path(photo_ref).name,
            ]
            for p in candidate_paths:
                if p.exists() and p.is_file():
                    img = Image.open(p)
                    break

            if img is None:
                # Try downloading from S3 bucket if missing locally
                try:
                    from services.storage import download_from_s3
                    target_p = media_p / photo_ref
                    if download_from_s3(photo_ref, target_p) and target_p.exists():
                        img = Image.open(target_p)
                except Exception:
                    pass

        if img is None:
            return None

        # Auto-orient using EXIF metadata (essential for phone selfies)
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        # Convert to RGB (handling RGBA, CMYK, P modes cleanly with white bg)
        if img.mode in ("RGBA", "LA"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[-1])
            img = background
        elif img.mode != "RGB":
            img = img.convert("RGB")

        # Center crop to passport aspect ratio (target_width : target_height)
        img_w, img_h = img.size
        aspect_target = target_width / target_height
        aspect_current = img_w / img_h

        if aspect_current > aspect_target:
            new_w = int(img_h * aspect_target)
            offset_x = (img_w - new_w) // 2
            img = img.crop((offset_x, 0, offset_x + new_w, img_h))
        else:
            new_h = int(img_w / aspect_target)
            offset_y = max(0, int((img_h - new_h) * 0.2))
            img = img.crop((0, offset_y, img_w, offset_y + new_h))

        # Save to buffer as high-quality JPEG
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=95)
        buf.seek(0)
        return ImageReader(buf)
    except Exception as e:
        print(f"Error loading candidate photo: {e}")
        return None


def certificate_paragraphs(data):
    """
    Generate certificate body paragraphs.
    """
    female = data.get("gender") == "FEMALE"
    title, subject, obj, possessive = (
        ("Ms.", "she", "her", "her") if female else ("Mr.", "he", "him", "his")
    )
    name = f"<b>{title} {escape(data['student_name'])}</b>"
    project = escape(data["project_name"])
    start = date.fromisoformat(data["start_date"]).strftime("%d/%m/%Y")
    end = date.fromisoformat(data["end_date"]).strftime("%d/%m/%Y")
    return [
        f"This is to certify that {name} has completed {possessive} internship in our organization from <b>{start} to {end}</b>.",
        f"Throughout the period, {name} displayed exceptional dedication and a strong sense of responsibility, making {obj} an invaluable candidate of our project <b>“{project}”</b>.",
        f"We have no doubt that {name} will continue to excel in {possessive} future endeavours. {possessive.capitalize()} strong dedication towards continuous growth and improvement will undoubtedly lead to great success.",
        f"We wish {obj} all the best in {possessive} future career, and we are confident that {subject} will continue to make a positive impact in any role {subject} undertakes.",
    ]


def get_fonts():
    """
    Load custom fonts if present in assets/fonts directory, fallback to standard Times fonts.
    """
    assets_dir = Path(current_app.config["ASSETS_FOLDER"])
    fonts_dir = assets_dir / "fonts"
    if (fonts_dir / "LiberationSerif-Regular.ttf").exists():
        if "CertificateSerif" not in pdfmetrics.getRegisteredFontNames():
            for suffix, filename in [
                ("", "Regular"),
                ("-Bold", "Bold"),
                ("-Italic", "Italic"),
                ("-BoldItalic", "BoldItalic"),
            ]:
                pdfmetrics.registerFont(
                    TTFont(
                        "CertificateSerif" + suffix,
                        str(fonts_dir / f"LiberationSerif-{filename}.ttf"),
                    )
                )
            pdfmetrics.registerFontFamily(
                "CertificateSerif",
                normal="CertificateSerif",
                bold="CertificateSerif-Bold",
                italic="CertificateSerif-Italic",
                boldItalic="CertificateSerif-BoldItalic",
            )
        return "CertificateSerif", "CertificateSerif-Bold"
    return "Times-Roman", "Times-Bold"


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


def render_certificate_pdf(
    data, issue_date, certificate_id="PREVIEW", verification_url=None, mode="DIGITAL_CERTIFICATE"
):
    """
    Render high-quality A4 PDF certificate with ReportLab.
    When official Wingroo letterhead is present, overlays contents cleanly on it.
    """
    has_lh = get_letterhead_path() is not None

    student_name = data.get("student_name") or data.get("name") or "Candidate"
    safe_name = "".join(c for c in student_name if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
    while "__" in safe_name:
        safe_name = safe_name.replace("__", "_")
    doc_title = f"Certificate_{safe_name}" if safe_name else f"Certificate_{certificate_id}"

    output = BytesIO()
    c = canvas.Canvas(output, pagesize=A4)
    c.setTitle(doc_title)
    c.setAuthor("Wingroo Technologies")
    width, height = A4
    regular, bold = get_fonts()

    assets_dir = Path(current_app.config.get("ASSETS_FOLDER", "assets")) if current_app else Path("assets")
    if not assets_dir.exists():
        assets_dir = Path(__file__).resolve().parent.parent / "assets"

    # Draw logo only if official letterhead is absent (letterhead already has the official logo at top-left)
    if not has_lh and mode == "DIGITAL_CERTIFICATE":
        logo = assets_dir / "WINGROO.jpeg"
        if logo.exists():
            c.drawImage(
                str(logo),
                (width - 190) / 2,
                height - 165,
                width=190,
                height=127,
                preserveAspectRatio=True,
                mask="auto",
            )

    # Draw Central Wingroo Logo Watermark only if official letterhead is absent (letterhead already has watermark)
    if not has_lh:
        wm_logo = assets_dir / "wingroo_letterhead_logo.png"
        if not wm_logo.exists():
            wm_logo = assets_dir / "WINGROO.jpeg"
        if wm_logo.exists():
            c.saveState()
            try:
                c.setFillAlpha(0.075)
                c.setStrokeAlpha(0.075)
            except Exception:
                pass
            wm_w = 350
            wm_h = 160
            wm_x = (width - wm_w) / 2
            wm_y = (height - wm_h) / 2 - 35
            c.drawImage(
                str(wm_logo),
                wm_x,
                wm_y,
                width=wm_w,
                height=wm_h,
                preserveAspectRatio=True,
                mask="auto",
            )
            c.restoreState()

    # Draw Candidate Photo (Top Right Corner)
    media_folder = current_app.config.get("MEDIA_FOLDER") if current_app else None
    photo_ref = data.get("selfie_photo")
    if not photo_ref and data.get("register_number"):
        try:
            from models import StudentProfile
            prof = StudentProfile.query.filter_by(register_number=data["register_number"]).first()
            if prof and prof.selfie_photo:
                photo_ref = prof.selfie_photo
        except Exception:
            pass

    photo_w = 75
    photo_h = 92
    photo_margin_right = 36 if has_lh else 50
    photo_x = width - photo_margin_right - photo_w
    photo_y = height - 145 if has_lh else height - 165

    photo_reader = load_and_prepare_photo(photo_ref, media_folder, target_width=photo_w, target_height=photo_h)
    if photo_reader:
        c.saveState()
        c.drawImage(photo_reader, photo_x, photo_y, width=photo_w, height=photo_h)
        # Inner crisp border
        c.setStrokeColorRGB(0.02, 0.52, 0.78)  # #0284c7 brand blue border
        c.setLineWidth(1.2)
        c.rect(photo_x, photo_y, photo_w, photo_h, stroke=1, fill=0)
        # Outer thin border
        c.setStrokeColorRGB(0.85, 0.88, 0.92)
        c.setLineWidth(0.6)
        c.rect(photo_x - 1.5, photo_y - 1.5, photo_w + 3, photo_h + 3, stroke=1, fill=0)
        # Small caption under photo
        c.setFont("Helvetica-Bold", 6.5)
        c.setFillColorRGB(0.15, 0.45, 0.65)
        c.drawCentredString(photo_x + photo_w / 2, photo_y - 9, "CANDIDATE PHOTO")
        c.setFont("Helvetica", 5.5)
        c.setFillColorRGB(0.4, 0.5, 0.6)
        c.drawCentredString(photo_x + photo_w / 2, photo_y - 16, "VERIFIED IDENTITY")
        c.restoreState()
    else:
        # Subtle neat placeholder frame when photo is not yet uploaded
        c.saveState()
        c.setStrokeColorRGB(0.8, 0.85, 0.9)
        c.setLineWidth(0.8)
        c.setDash([2, 2], 0)
        c.rect(photo_x, photo_y, photo_w, photo_h, stroke=1, fill=0)
        c.setFont("Helvetica", 7)
        c.setFillColorRGB(0.6, 0.65, 0.7)
        c.drawCentredString(photo_x + photo_w / 2, photo_y + photo_h / 2, "PASSPORT PHOTO")
        c.restoreState()

    # Watermark for preview
    if certificate_id == "PREVIEW":
        c.saveState()
        c.setFillColorRGB(0.78, 0.79, 0.82)
        c.setFont("Helvetica-Bold", 42)
        c.translate(width / 2, height / 2)
        c.rotate(35)
        c.drawCentredString(0, 0, "PREVIEW - NOT VALID")
        c.restoreState()

    c.setFont(bold, 16)
    c.drawCentredString(width / 2, height - 195 if has_lh else height - 213, "TO WHOMSOEVER IT MAY CONCERN")

    text = certificate_paragraphs(data)
    sizes = [13.5, 13, 12.5, 12, 11.5] if has_lh else [14, 13.5, 13, 12.5, 12]
    max_text_h = 330 if has_lh else 355
    for size in sizes:
        style = ParagraphStyle(
            "body",
            fontName=regular,
            fontSize=size,
            leading=size * (1.32 if has_lh else 1.28),
            alignment=TA_JUSTIFY,
            firstLineIndent=36,
        )
        blocks = [Paragraph(t, style) for t in text]
        heights = [block.wrap(width - 144, height)[1] for block in blocks]
        if sum(heights) + 14 * (len(blocks) - 1) <= max_text_h:
            break
    else:
        raise ValueError("Certificate text is too long for one page. Please shorten name or project title.")

    y = height - 235 if has_lh else height - 247
    for block, block_height in zip(blocks, heights):
        block.drawOn(c, 72, y - block_height)
        y -= block_height + 14

    c.setFont(regular, 13 if has_lh else 14)
    c.drawString(72, 205 if has_lh else 191, issue_date.strftime("%d/%m/%Y"))
    c.drawString(72, 185 if has_lh else 170, "Coimbatore")
    note_text = "This is a digitally issued certificate and does not require a physical signature."
    note_w = c.stringWidth(note_text, "Helvetica-Oblique", 7.5)
    # Center axis for Managing Director signature block (center justified)
    md_center_x = (width - photo_margin_right) - (note_w / 2) if has_lh else (width - 72) - (note_w / 2)

    c.drawCentredString(md_center_x, 215 if has_lh else 142, "Mrs. Lincy Karthipan")
    c.setFont(regular, 11.5 if has_lh else 12)
    c.drawCentredString(md_center_x, 198 if has_lh else 123, "Managing Director")

    # Digital certificate disclaimer note below Managing Director
    c.saveState()
    c.setFont("Helvetica-Oblique", 7.5)
    c.setFillColorRGB(0.4, 0.45, 0.52)
    c.drawCentredString(
        md_center_x,
        182 if has_lh else 105,
        note_text,
    )
    c.restoreState()

    # QR Code
    if has_lh:
        # On letterhead, place QR code neatly on the left above the bottom ribbon
        qr_y = 75
        qr_w = 65
        if verification_url:
            qr = qrcode.make(verification_url, box_size=8, border=2)
            image = BytesIO()
            qr.save(image, format="PNG")
            image.seek(0)
            c.drawImage(ImageReader(image), 72, qr_y, width=qr_w, height=qr_w)
        else:
            c.setStrokeColorRGB(0.6, 0.6, 0.6)
            c.rect(72, qr_y, qr_w, qr_w)
            c.setFont("Helvetica", 8)
            c.drawCentredString(72 + qr_w / 2, qr_y + qr_w / 2, "QR preview")

        c.setFont("Helvetica-Bold", 8)
        c.setFillColorRGB(0.15, 0.2, 0.25)
        c.drawString(72, qr_y - 13, "Scan to Verify")
        c.setFont("Helvetica", 7.5)
        c.setFillColorRGB(0.35, 0.4, 0.45)
        c.drawString(72, qr_y - 25, f"Certificate ID: {certificate_id}")
    else:
        if verification_url:
            qr = qrcode.make(verification_url, box_size=8, border=4)
            image = BytesIO()
            qr.save(image, format="PNG")
            image.seek(0)
            c.drawImage(ImageReader(image), 72, 63, width=76, height=76)
        else:
            c.setStrokeColorRGB(0.6, 0.6, 0.6)
            c.rect(76, 67, 68, 68)
            c.setFont("Helvetica", 9)
            c.drawCentredString(110, 100, "QR preview")

        c.setFont("Helvetica", 8)
        c.drawString(72, 52, "Scan to Verify")
        c.drawRightString(width - 72, 52, f"Certificate ID: {certificate_id}")

    c.showPage()
    c.save()
    raw_bytes = output.getvalue()

    if has_lh:
        raw_bytes = apply_letterhead(raw_bytes, title=doc_title)

    return raw_bytes
