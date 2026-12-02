import re


def sanitize_filename_part(value):
    """
    Convert arbitrary text into a clean hyphen-separated slug without underscores or special characters.
    """
    if not value:
        return ""
    return re.sub(r"[^a-zA-Z0-9]+", "-", str(value)).strip("-")


def build_wingroo_pdf_title(doc_type, candidate_name=None, fallback_id=None):
    """
    Build standardized Wingroo PDF title without underscores:
    Wingroo-<Doc-Type>-<Candidate-Name>
    """
    clean_type = sanitize_filename_part(doc_type) or "Document"
    clean_name = sanitize_filename_part(candidate_name)
    if clean_name:
        return f"Wingroo-{clean_type}-{clean_name}"
    clean_fallback = sanitize_filename_part(fallback_id)
    if clean_fallback:
        return f"Wingroo-{clean_type}-{clean_fallback}"
    return f"Wingroo-{clean_type}"


def build_wingroo_pdf_filename(doc_type, candidate_name=None, fallback_id=None):
    """
    Build standardized Wingroo PDF filename with .pdf extension:
    Wingroo-<Doc-Type>-<Candidate-Name>.pdf
    """
    return f"{build_wingroo_pdf_title(doc_type, candidate_name, fallback_id)}.pdf"
