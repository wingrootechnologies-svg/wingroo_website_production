from flask import Blueprint, request, jsonify
from database import get_db_connection
import datetime

gallery_bp = Blueprint("gallery", __name__)


def _serialize_photo(row):
    item = dict(row)
    created = item.get("created_at")
    if isinstance(created, (datetime.date, datetime.datetime)):
        created = created.strftime("%Y-%m-%d %H:%M:%S")
    return {
        "id": item.get("id"),
        "title": item.get("title") or "",
        "caption": item.get("caption") or "",
        "image_url": item.get("image_url") or "",
        "created_at": created or "",
    }


@gallery_bp.route("/api/gallery-photos", methods=["GET"])
@gallery_bp.route("/api/gallery-photos/", methods=["GET"])
def get_gallery_photos():
    """Return all admin-uploaded website showcase photos ordered newest first."""
    conn, _ = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, title, caption, image_url, created_at FROM gallery_photos ORDER BY id DESC"
        )
        rows = cursor.fetchall()
        photos = [_serialize_photo(r) for r in rows]
        return jsonify({"success": True, "photos": photos, "count": len(photos)})
    except Exception as e:
        print(f"[Gallery Fetch Error] {e}")
        return jsonify({"success": False, "message": str(e), "photos": []}), 500
    finally:
        conn.close()


@gallery_bp.route("/api/gallery-photos", methods=["POST"])
@gallery_bp.route("/api/gallery-photos/", methods=["POST"])
def add_gallery_photos():
    """Publish one or a batch of showcase photos to the main website marquee."""
    data = request.get_json() or {}
    raw_items = data.get("photos")
    if isinstance(raw_items, list) and raw_items:
        items = raw_items
    else:
        items = [data]

    cleaned = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        image_url = str(entry.get("image_url") or "").strip()
        if not image_url:
            continue
        title = str(entry.get("title") or "").strip()[:150]
        caption = str(entry.get("caption") or "").strip()[:255]
        cleaned.append((title, caption, image_url))

    if not cleaned:
        return jsonify({"success": False, "message": "Please upload or provide at least one image URL."}), 400

    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        inserted_ids = []
        sql = (
            "INSERT INTO gallery_photos (title, caption, image_url) VALUES (%s, %s, %s)"
            if db_type == "mysql"
            else "INSERT INTO gallery_photos (title, caption, image_url) VALUES (?, ?, ?)"
        )
        for title, caption, image_url in cleaned:
            cursor.execute(sql, (title, caption, image_url))
            inserted_ids.append(cursor.lastrowid)
        conn.commit()
        return jsonify({
            "success": True,
            "message": f"{len(inserted_ids)} photo(s) published to main website gallery!",
            "photo_ids": inserted_ids,
        }), 201
    except Exception as e:
        print(f"[Gallery Add Error] {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@gallery_bp.route("/api/gallery-photos/<int:photo_id>", methods=["DELETE"])
@gallery_bp.route("/api/gallery-photos/<int:photo_id>/", methods=["DELETE"])
def delete_gallery_photo(photo_id):
    """Remove a showcase photo from the main website gallery."""
    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        if db_type == "mysql":
            cursor.execute("DELETE FROM gallery_photos WHERE id = %s", (photo_id,))
        else:
            cursor.execute("DELETE FROM gallery_photos WHERE id = ?", (photo_id,))
        conn.commit()
        return jsonify({"success": True, "message": f"Photo #{photo_id} deleted successfully."})
    except Exception as e:
        print(f"[Gallery Delete Error] {e}")
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()
