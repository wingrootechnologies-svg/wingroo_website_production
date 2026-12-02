import os
from io import BytesIO
from pathlib import Path
from flask import current_app


def get_letterhead_path():
    """Return filesystem path to the official Wingroo letterhead PDF if present."""
    candidate_paths = []
    try:
        if current_app and current_app.config.get("ASSETS_FOLDER"):
            candidate_paths.append(Path(current_app.config["ASSETS_FOLDER"]) / "wingroo_official_letterhead.pdf")
    except Exception:
        pass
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
    """Overlay ReportLab PDF pages onto the official Wingroo letterhead template."""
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
            # Attach page to PdfWriter first so merge_page uses the writer-safe codepath (pypdf 7+ compatible)
            attached_page = writer.add_page(page)
            attached_page.merge_page(bg_page, over=False)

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
