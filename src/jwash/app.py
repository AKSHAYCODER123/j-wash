"""Flask application factory and REST API routes for JWASH."""

from __future__ import annotations

import functools
import io
import json
import os
import re
import secrets
import uuid
from pathlib import Path
from typing import Any, Callable

import qrcode
import qrcode.image.svg
from flask import Flask, Response, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import (
    GARMENT_CATEGORIES,
    VALID_LOST_STATUSES,
    VALID_STAGES,
    close_db,
    fetch_orders_with_details,
    get_db,
    init_db,
    serialize_garment,
    serialize_user,
    utc_now_iso,
)

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
LAUNDRY_ID_RE = re.compile(r"^[0-9]{4}$")


def _load_or_create_secret(instance_path: Path) -> str:
    env_secret = os.environ.get("JWASH_SECRET_KEY")
    if env_secret:
        return env_secret
    instance_path.mkdir(parents=True, exist_ok=True)
    secret_file = instance_path / ".secret_key"
    if secret_file.exists():
        return secret_file.read_text(encoding="utf-8").strip()
    secret = secrets.token_hex(32)
    secret_file.write_text(secret, encoding="utf-8")
    return secret


def _json_error(message: str, status: int = 400) -> tuple[Response, int]:
    return jsonify({"error": message}), status


def _current_user_row() -> Any:
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def require_auth(role: str | None = None) -> Callable[..., Any]:
    """Ensure request has an authenticated session (and optional matching role)."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            user = _current_user_row()
            if user is None:
                session.clear()
                return _json_error("Authentication required.", 401)
            if role is not None and user["role"] != role:
                return _json_error("Forbidden for this account role.", 403)
            return fn(user, *args, **kwargs)

        return wrapper

    return decorator


def _allowed_image(filename: str) -> str | None:
    if "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    return ext if ext in ALLOWED_IMAGE_EXTENSIONS else None


def _generate_order_id(laundry_id: str) -> str:
    suffix = uuid.uuid4().hex[:5].upper()
    return f"JW-{laundry_id}-{suffix}"


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    project_root = Path(__file__).resolve().parents[2]
    static_dir = project_root / "static"
    instance_dir = project_root / "instance"
    upload_dir = project_root / "uploads"

    app = Flask(
        __name__,
        static_folder=str(static_dir),
        static_url_path="",
        instance_path=str(instance_dir),
    )

    app.config.from_mapping(
        SECRET_KEY=_load_or_create_secret(instance_dir),
        DATABASE=str(instance_dir / "jwash.db"),
        UPLOAD_FOLDER=str(upload_dir),
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SEED_DEMO_DATA=True,
    )

    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db(seed=bool(app.config.get("SEED_DEMO_DATA", True)))

    @app.errorhandler(413)
    def too_large(_err: Any) -> tuple[Response, int]:
        return _json_error("Uploaded file exceeds the 8 MB limit.", 413)

    # ------------------ Frontend & Uploads ------------------

    @app.get("/")
    def index() -> Response:
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/uploads/<path:filename>")
    def serve_upload(filename: str) -> Response:
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.get("/api/health")
    def health() -> Response:
        return jsonify({"status": "ok"})

    # ------------------ Auth ------------------

    @app.get("/api/auth/me")
    def auth_me() -> Response:
        user = _current_user_row()
        if user is None:
            session.clear()
            return jsonify({"user": None})
        return jsonify({"user": serialize_user(user)})

    @app.post("/api/auth/register")
    def auth_register() -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        room = str(data.get("room", "")).strip()
        laundry_id = str(data.get("laundryId", "")).strip()
        password = str(data.get("password", ""))

        if not name or not room:
            return _json_error("Name and room/hostel number are required.", 400)
        if not LAUNDRY_ID_RE.match(laundry_id):
            return _json_error("Laundry ID must be exactly 4 digits.", 400)
        if len(password) < 6:
            return _json_error("Password must be at least 6 characters.", 400)

        db = get_db()
        existing = db.execute(
            "SELECT id FROM users WHERE laundry_id = ?",
            (laundry_id,),
        ).fetchone()
        if existing:
            return _json_error("An account with this Laundry ID already exists. Sign in instead.", 409)

        now = utc_now_iso()
        cur = db.execute(
            """
            INSERT INTO users (role, laundry_id, username, name, room, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("student", laundry_id, None, name, room, generate_password_hash(password), now),
        )
        db.commit()

        user = db.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]
        return jsonify({"user": serialize_user(user)}), 201

    @app.post("/api/auth/login")
    def auth_login() -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        role = str(data.get("role", "student")).strip().lower()
        password = str(data.get("password", ""))

        if not password:
            return _json_error("Password is required.", 400)

        db = get_db()
        if role == "student":
            laundry_id = str(data.get("laundryId", "")).strip()
            if not LAUNDRY_ID_RE.match(laundry_id):
                return _json_error("Laundry ID must be exactly 4 digits.", 400)
            user = db.execute(
                "SELECT * FROM users WHERE role = 'student' AND laundry_id = ?",
                (laundry_id,),
            ).fetchone()
        elif role == "staff":
            username = str(data.get("username", "")).strip()
            if not username:
                return _json_error("Staff username is required.", 400)
            user = db.execute(
                "SELECT * FROM users WHERE role = 'staff' AND username = ?",
                (username,),
            ).fetchone()
        else:
            return _json_error("Role must be 'student' or 'staff'.", 400)

        if user is None or not check_password_hash(user["password_hash"], password):
            return _json_error("Invalid credentials. Please check and try again.", 401)

        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]
        return jsonify({"user": serialize_user(user)})

    @app.post("/api/auth/logout")
    def auth_logout() -> Response:
        session.clear()
        return jsonify({"ok": True})

    @app.patch("/api/auth/profile")
    @require_auth("student")
    def update_profile(user: Any) -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", user["name"])).strip()
        room = str(data.get("room", user["room"])).strip()
        if not name or not room:
            return _json_error("Name and room cannot be empty.", 400)

        db = get_db()
        db.execute("UPDATE users SET name = ?, room = ? WHERE id = ?", (name, room, user["id"]))
        db.commit()
        updated = db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        return jsonify({"user": serialize_user(updated)})

    # ------------------ Wardrobe (Garments) ------------------

    @app.get("/api/garments")
    @require_auth("student")
    def list_garments(user: Any) -> Response:
        db = get_db()
        rows = db.execute(
            "SELECT * FROM garments WHERE user_id = ? ORDER BY created_at DESC, rowid DESC",
            (user["id"],),
        ).fetchall()
        return jsonify({"garments": [serialize_garment(r) for r in rows]})

    @app.post("/api/garments")
    @require_auth("student")
    def create_garment(user: Any) -> tuple[Response, int] | Response:
        name = str(request.form.get("name", "")).strip()
        category = str(request.form.get("category", "Other")).strip() or "Other"
        color = str(request.form.get("color", "")).strip()
        photo = request.files.get("photo")

        if not name:
            return _json_error("Garment name is required.", 400)
        if category not in GARMENT_CATEGORIES:
            category = "Other"
        if photo is None or not photo.filename:
            return _json_error("Garment photo is required.", 400)

        ext = _allowed_image(photo.filename)
        if not ext:
            return _json_error("Unsupported image format. Use PNG, JPG, WEBP, or GIF.", 400)

        filename = f"{uuid.uuid4().hex}.{ext}"
        save_path = Path(app.config["UPLOAD_FOLDER"]) / filename
        photo.save(save_path)

        garment_id = f"g_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        db = get_db()
        db.execute(
            """
            INSERT INTO garments (id, user_id, name, category, color, photo_filename, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (garment_id, user["id"], name, category, color, filename, now),
        )
        db.commit()

        row = db.execute("SELECT * FROM garments WHERE id = ?", (garment_id,)).fetchone()
        return jsonify({"garment": serialize_garment(row)}), 201

    @app.delete("/api/garments/<garment_id>")
    @require_auth("student")
    def delete_garment(user: Any, garment_id: str) -> tuple[Response, int] | Response:
        db = get_db()
        row = db.execute(
            "SELECT * FROM garments WHERE id = ? AND user_id = ?",
            (garment_id, user["id"]),
        ).fetchone()
        if row is None:
            return _json_error("Garment not found.", 404)

        photo_filename = row["photo_filename"]
        db.execute("DELETE FROM garments WHERE id = ? AND user_id = ?", (garment_id, user["id"]))
        db.commit()

        # Keep image file if referenced by an existing order snapshot or another garment
        in_orders = db.execute(
            "SELECT 1 FROM order_items WHERE photo_filename = ? LIMIT 1",
            (photo_filename,),
        ).fetchone()
        in_garments = db.execute(
            "SELECT 1 FROM garments WHERE photo_filename = ? LIMIT 1",
            (photo_filename,),
        ).fetchone()
        if not in_orders and not in_garments:
            file_path = Path(app.config["UPLOAD_FOLDER"]) / photo_filename
            if file_path.exists():
                file_path.unlink(missing_ok=True)

        return jsonify({"deleted": garment_id})

    # ------------------ Orders ------------------

    @app.get("/api/orders")
    @require_auth()
    def list_orders(user: Any) -> Response:
        db = get_db()
        if user["role"] == "student":
            orders = fetch_orders_with_details(db, "WHERE user_id = ?", (user["id"],))
            return jsonify({"orders": orders})

        # Staff view: optional filters + stats
        stage_filter = str(request.args.get("stage", "")).strip().lower()
        query_text = str(request.args.get("q", "")).strip().lower()
        lost_only = str(request.args.get("lostOnly", "")).strip().lower() in {"1", "true", "yes"}

        all_orders = fetch_orders_with_details(db)
        stats = {
            "total": len(all_orders),
            "pending": sum(1 for o in all_orders if o["stage"] == "pending"),
            "received": sum(1 for o in all_orders if o["stage"] == "received"),
            "ready": sum(1 for o in all_orders if o["stage"] == "ready"),
            "delivered": sum(1 for o in all_orders if o["stage"] == "delivered"),
            "openLost": sum(1 for o in all_orders if o["lostReport"] and o["lostReport"]["status"] != "resolved"),
        }

        filtered = all_orders
        if stage_filter in VALID_STAGES:
            filtered = [o for o in filtered if o["stage"] == stage_filter]
        if lost_only:
            filtered = [o for o in filtered if o["lostReport"] is not None]
        if query_text:
            filtered = [
                o
                for o in filtered
                if query_text in o["laundryId"].lower()
                or query_text in o["studentName"].lower()
                or query_text in o["room"].lower()
                or query_text in o["key"].lower()
            ]

        return jsonify({"orders": filtered, "stats": stats})

    @app.post("/api/orders")
    @require_auth("student")
    def create_order(user: Any) -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        raw_ids = data.get("garmentIds") or []
        notes = str(data.get("notes", "")).strip()

        if not isinstance(raw_ids, list) or len(raw_ids) == 0:
            return _json_error("Select at least one garment to submit an order.", 400)

        # Deduplicate while preserving order
        garment_ids = list(dict.fromkeys(str(gid) for gid in raw_ids if gid))
        if not garment_ids:
            return _json_error("Select at least one valid garment.", 400)

        db = get_db()
        placeholders = ",".join("?" for _ in garment_ids)
        rows = db.execute(
            f"SELECT * FROM garments WHERE user_id = ? AND id IN ({placeholders})",
            (user["id"], *garment_ids),
        ).fetchall()

        if len(rows) != len(garment_ids):
            return _json_error("One or more selected garments do not exist in your wardrobe.", 400)

        row_map = {r["id"]: r for r in rows}
        order_id = _generate_order_id(user["laundry_id"])
        now = utc_now_iso()

        db.execute(
            """
            INSERT INTO orders (id, user_id, laundry_id, student_name, room, stage, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            """,
            (order_id, user["id"], user["laundry_id"], user["name"], user["room"], notes, now, now),
        )

        db.executemany(
            """
            INSERT INTO order_items (order_id, garment_id, garment_name, category, photo_filename)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (order_id, gid, row_map[gid]["name"], row_map[gid]["category"], row_map[gid]["photo_filename"])
                for gid in garment_ids
            ],
        )
        db.commit()

        created = fetch_orders_with_details(db, "WHERE id = ?", (order_id,))[0]
        return jsonify({"order": created}), 201

    @app.delete("/api/orders/<order_id>")
    @require_auth("student")
    def cancel_order(user: Any, order_id: str) -> tuple[Response, int] | Response:
        db = get_db()
        row = db.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?",
            (order_id, user["id"]),
        ).fetchone()
        if row is None:
            return _json_error("Order not found.", 404)
        if row["stage"] != "pending":
            return _json_error("Only pending orders can be cancelled.", 409)

        db.execute("DELETE FROM orders WHERE id = ?", (order_id,))
        db.commit()
        return jsonify({"deleted": order_id})

    @app.patch("/api/orders/<order_id>/stage")
    @require_auth("staff")
    def update_order_stage(_staff: Any, order_id: str) -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        stage = str(data.get("stage", "")).strip().lower()
        if stage not in VALID_STAGES:
            return _json_error(f"Invalid stage. Must be one of: {', '.join(VALID_STAGES)}.", 400)

        db = get_db()
        existing = db.execute("SELECT id FROM orders WHERE id = ?", (order_id,)).fetchone()
        if existing is None:
            return _json_error("Order not found.", 404)

        db.execute(
            "UPDATE orders SET stage = ?, updated_at = ? WHERE id = ?",
            (stage, utc_now_iso(), order_id),
        )
        db.commit()

        updated = fetch_orders_with_details(db, "WHERE id = ?", (order_id,))[0]
        return jsonify({"order": updated})

    # ------------------ Lost & Found ------------------

    @app.get("/api/orders/lookup")
    @require_auth()
    def lookup_orders(_user: Any) -> tuple[Response, int] | Response:
        laundry_id = str(request.args.get("laundryId", "")).strip()
        if not LAUNDRY_ID_RE.match(laundry_id):
            return _json_error("Enter a valid 4-digit Laundry ID.", 400)

        db = get_db()
        orders = fetch_orders_with_details(db, "WHERE laundry_id = ?", (laundry_id,))
        return jsonify({"orders": orders})

    @app.post("/api/orders/<order_id>/lost-report")
    @require_auth()
    def file_lost_report(user: Any, order_id: str) -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        raw_ids = data.get("garmentIds") or []
        note = str(data.get("note", "")).strip()

        if not isinstance(raw_ids, list) or len(raw_ids) == 0:
            return _json_error("Select at least one missing garment.", 400)
        if not note:
            return _json_error("Describe what is missing.", 400)

        db = get_db()
        order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            return _json_error("Order not found.", 404)

        existing = db.execute(
            "SELECT id FROM lost_reports WHERE order_id = ?",
            (order_id,),
        ).fetchone()
        if existing is not None:
            return _json_error("A lost report has already been filed for this order.", 409)

        order_item_ids = {
            r["garment_id"]
            for r in db.execute("SELECT garment_id FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        }
        garment_ids = list(dict.fromkeys(str(gid) for gid in raw_ids if gid))
        if not garment_ids or not set(garment_ids).issubset(order_item_ids):
            return _json_error("Selected garments do not belong to this order.", 400)

        now = utc_now_iso()
        db.execute(
            """
            INSERT INTO lost_reports (order_id, reported_by_user_id, garment_ids_json, note, status, staff_note, reported_at)
            VALUES (?, ?, ?, ?, 'open', '', ?)
            """,
            (order_id, user["id"], json.dumps(garment_ids), note, now),
        )
        db.execute("UPDATE orders SET updated_at = ? WHERE id = ?", (now, order_id))
        db.commit()

        updated = fetch_orders_with_details(db, "WHERE id = ?", (order_id,))[0]
        return jsonify({"order": updated}), 201

    @app.patch("/api/orders/<order_id>/lost-report")
    @require_auth("staff")
    def update_lost_report(_staff: Any, order_id: str) -> tuple[Response, int] | Response:
        data = request.get_json(silent=True) or {}
        status = str(data.get("status", "")).strip().lower()
        staff_note = str(data.get("staffNote", "")).strip()

        if status not in VALID_LOST_STATUSES:
            return _json_error(f"Status must be one of: {', '.join(VALID_LOST_STATUSES)}.", 400)

        db = get_db()
        report = db.execute("SELECT * FROM lost_reports WHERE order_id = ?", (order_id,)).fetchone()
        if report is None:
            return _json_error("Lost report not found for this order.", 404)

        now = utc_now_iso()
        resolved_at = now if status == "resolved" else None
        db.execute(
            """
            UPDATE lost_reports
            SET status = ?, staff_note = ?, resolved_at = ?
            WHERE order_id = ?
            """,
            (status, staff_note, resolved_at, order_id),
        )
        db.execute("UPDATE orders SET updated_at = ? WHERE id = ?", (now, order_id))
        db.commit()

        updated = fetch_orders_with_details(db, "WHERE id = ?", (order_id,))[0]
        return jsonify({"order": updated})

    # ------------------ QR Code ------------------

    @app.get("/api/orders/<order_id>/qr.svg")
    @require_auth()
    def order_qr_svg(_user: Any, order_id: str) -> tuple[Response, int] | Response:
        db = get_db()
        order = db.execute("SELECT id, laundry_id FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            return _json_error("Order not found.", 404)

        payload = f"JWASH|{order['id']}|{order['laundry_id']}"
        img = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
        buf = io.BytesIO()
        img.save(buf)
        return Response(buf.getvalue(), mimetype="image/svg+xml")

    return app
