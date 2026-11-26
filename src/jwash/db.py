"""SQLite database setup, helpers, and initial demo seed data for JWASH."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import current_app, g
from werkzeug.security import generate_password_hash

SLOT_GROUPS = (
    "Monday & Thursday",
    "Wednesday & Saturday",
    "Tuesday & Friday",
)

VALID_STAGES = ("pending", "received", "ready", "delivered")
VALID_LOST_STATUSES = ("open", "investigating", "resolved")
GARMENT_CATEGORIES = (
    "Shirts",
    "T-Shirts",
    "Trousers & Jeans",
    "Bedding & Towels",
    "Ethnic & Winter",
    "Other",
)


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def get_slot_days(laundry_id: str | None) -> str:
    """Map a 4-digit Laundry ID to its two weekly pickup/dropoff days."""
    if not laundry_id or not str(laundry_id).isdigit():
        return ""
    return SLOT_GROUPS[int(laundry_id) % 3]


def get_db() -> sqlite3.Connection:
    """Return a per-request SQLite connection with foreign keys enabled."""
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc: BaseException | None = None) -> None:
    """Close the per-request SQLite connection if open."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL CHECK(role IN ('student', 'staff')),
    laundry_id TEXT UNIQUE,
    username TEXT UNIQUE,
    name TEXT NOT NULL,
    room TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS garments (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Other',
    color TEXT NOT NULL DEFAULT '',
    photo_filename TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    laundry_id TEXT NOT NULL,
    student_name TEXT NOT NULL,
    room TEXT NOT NULL,
    stage TEXT NOT NULL CHECK(stage IN ('pending', 'received', 'ready', 'delivered')) DEFAULT 'pending',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    garment_id TEXT NOT NULL,
    garment_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Other',
    photo_filename TEXT NOT NULL,
    PRIMARY KEY (order_id, garment_id)
);

CREATE TABLE IF NOT EXISTS lost_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL UNIQUE REFERENCES orders(id) ON DELETE CASCADE,
    reported_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    garment_ids_json TEXT NOT NULL,
    note TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('open', 'investigating', 'resolved')) DEFAULT 'open',
    staff_note TEXT NOT NULL DEFAULT '',
    reported_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_garments_user ON garments(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_laundry_id ON orders(laundry_id);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_stage ON orders(stage);
"""


def _demo_garment_svg(title: str, bg: str, accent: str, motif: str) -> str:
    """Generate a clean SVG garment thumbnail for seeded demo garments."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 180">
  <rect width="240" height="180" fill="{bg}"/>
  <rect x="14" y="14" width="212" height="152" rx="10" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="6 4" opacity="0.45"/>
  {motif}
  <rect x="24" y="132" width="192" height="24" rx="4" fill="#1F2A44" opacity="0.88"/>
  <text x="120" y="148" text-anchor="middle" font-family="monospace" font-size="11" font-weight="bold" fill="#FFFFFF">{title}</text>
</svg>"""


DEMO_ASSETS: dict[str, str] = {
    "demo_blue_shirt.svg": _demo_garment_svg(
        "BLUE OXFORD SHIRT",
        "#DCEAF0",
        "#2F6690",
        '<path d="M84 36 L104 28 L120 42 L136 28 L156 36 L176 58 L160 72 L150 62 L150 118 L90 118 L90 62 L80 72 L64 58 Z" fill="#3B7EA1" stroke="#1F2A44" stroke-width="2.5"/>'
        '<line x1="120" y1="42" x2="120" y2="118" stroke="#1F2A44" stroke-width="1.8" stroke-dasharray="4 4"/>',
    ),
    "demo_navy_hoodie.svg": _demo_garment_svg(
        "NAVY HOSTEL HOODIE",
        "#E1E6EE",
        "#1F2A44",
        '<path d="M88 38 C98 22 142 22 152 38 L174 58 L160 78 L150 68 L150 118 L90 118 L90 68 L80 78 L66 58 Z" fill="#283A5E" stroke="#1F2A44" stroke-width="2.5"/>'
        '<rect x="102" y="88" width="36" height="20" rx="4" fill="#E2A63B" opacity="0.85"/>',
    ),
    "demo_denim_jeans.svg": _demo_garment_svg(
        "CHARCOAL DENIM",
        "#E8ECEB",
        "#4E5D6C",
        '<path d="M90 32 L150 32 L156 118 L128 118 L120 72 L112 118 L84 118 Z" fill="#465669" stroke="#1F2A44" stroke-width="2.5"/>'
        '<line x1="92" y1="42" x2="148" y2="42" stroke="#E2A63B" stroke-width="2"/>',
    ),
    "demo_bedsheet.svg": _demo_garment_svg(
        "COTTON BEDSHEET",
        "#F3EFE6",
        "#B57C3C",
        '<rect x="74" y="38" width="92" height="76" rx="6" fill="#FFFFFF" stroke="#1F2A44" stroke-width="2.5"/>'
        '<line x1="74" y1="58" x2="166" y2="58" stroke="#3F7C82" stroke-width="3"/>'
        '<line x1="74" y1="74" x2="166" y2="74" stroke="#E2A63B" stroke-width="3"/>',
    ),
}


def init_db(seed: bool = True) -> None:
    """Create tables if missing and optionally populate demo data on first run."""
    db = get_db()
    db.executescript(SCHEMA_SQL)
    db.commit()

    if not seed:
        return

    existing = db.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if existing > 0:
        return

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    for filename, svg_content in DEMO_ASSETS.items():
        (upload_dir / filename).write_text(svg_content, encoding="utf-8")

    now = utc_now_iso()

    # Seed staff account
    db.execute(
        """
        INSERT INTO users (role, laundry_id, username, name, room, password_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        ("staff", None, "staff", "Ramesh (Laundry Desk)", "Laundry Point", generate_password_hash("staff123"), now),
    )

    # Seed student accounts
    cur1 = db.execute(
        """
        INSERT INTO users (role, laundry_id, username, name, room, password_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        ("student", "2464", None, "Aarav Sharma", "H3-214", generate_password_hash("student123"), now),
    )
    student1_id = cur1.lastrowid

    cur2 = db.execute(
        """
        INSERT INTO users (role, laundry_id, username, name, room, password_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        ("student", "1083", None, "Priya Nair", "H2-109", generate_password_hash("student123"), now),
    )
    student2_id = cur2.lastrowid

    # Seed garments for demo student 2464
    demo_garments = [
        ("g_demo_1", student1_id, "Blue Oxford Shirt", "Shirts", "Sky Blue", "demo_blue_shirt.svg", now),
        ("g_demo_2", student1_id, "Navy Hostel Hoodie", "Ethnic & Winter", "Navy", "demo_navy_hoodie.svg", now),
        ("g_demo_3", student1_id, "Charcoal Denim Jeans", "Trousers & Jeans", "Charcoal", "demo_denim_jeans.svg", now),
        ("g_demo_4", student1_id, "Striped Cotton Bedsheet", "Bedding & Towels", "Cream", "demo_bedsheet.svg", now),
        ("g_demo_5", student2_id, "Blue Kurta / Shirt", "Shirts", "Blue", "demo_blue_shirt.svg", now),
        ("g_demo_6", student2_id, "Hostel Fleece Hoodie", "Ethnic & Winter", "Navy", "demo_navy_hoodie.svg", now),
    ]
    db.executemany(
        """
        INSERT INTO garments (id, user_id, name, category, color, photo_filename, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        demo_garments,
    )

    # Seed orders
    db.execute(
        """
        INSERT INTO orders (id, user_id, laundry_id, student_name, room, stage, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("JW-2464-01", student1_id, "2464", "Aarav Sharma", "H3-214", "ready", "Gentle wash on shirt", now, now),
    )
    db.executemany(
        """
        INSERT INTO order_items (order_id, garment_id, garment_name, category, photo_filename)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            ("JW-2464-01", "g_demo_1", "Blue Oxford Shirt", "Shirts", "demo_blue_shirt.svg"),
            ("JW-2464-01", "g_demo_3", "Charcoal Denim Jeans", "Trousers & Jeans", "demo_denim_jeans.svg"),
        ],
    )

    db.execute(
        """
        INSERT INTO orders (id, user_id, laundry_id, student_name, room, stage, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        ("JW-1083-01", student2_id, "1083", "Priya Nair", "H2-109", "pending", "Bag tied with yellow ribbon", now, now),
    )
    db.executemany(
        """
        INSERT INTO order_items (order_id, garment_id, garment_name, category, photo_filename)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            ("JW-1083-01", "g_demo_5", "Blue Kurta / Shirt", "Shirts", "demo_blue_shirt.svg"),
            ("JW-1083-01", "g_demo_6", "Hostel Fleece Hoodie", "Ethnic & Winter", "demo_navy_hoodie.svg"),
        ],
    )

    db.commit()


def serialize_user(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a users DB row into a safe JSON payload."""
    laundry_id = row["laundry_id"]
    return {
        "id": row["id"],
        "role": row["role"],
        "laundryId": laundry_id,
        "username": row["username"],
        "name": row["name"],
        "room": row["room"],
        "slotDays": get_slot_days(laundry_id) if row["role"] == "student" else "",
        "createdAt": row["created_at"],
    }


def serialize_garment(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a garments DB row into a JSON payload."""
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "color": row["color"],
        "photoUrl": f"/uploads/{row['photo_filename']}",
        "addedAt": row["created_at"],
    }


def fetch_orders_with_details(
    db: sqlite3.Connection,
    where_clause: str = "",
    params: tuple[Any, ...] = (),
) -> list[dict[str, Any]]:
    """Fetch orders joined with their snapshotted garments and any lost report."""
    query = f"SELECT * FROM orders {where_clause} ORDER BY created_at DESC, rowid DESC"
    order_rows = db.execute(query, params).fetchall()
    if not order_rows:
        return []

    order_ids = [row["id"] for row in order_rows]
    placeholders = ",".join("?" for _ in order_ids)

    item_rows = db.execute(
        f"SELECT * FROM order_items WHERE order_id IN ({placeholders})",
        order_ids,
    ).fetchall()
    items_by_order: dict[str, list[dict[str, Any]]] = {oid: [] for oid in order_ids}
    for item in item_rows:
        items_by_order[item["order_id"]].append(
            {
                "id": item["garment_id"],
                "name": item["garment_name"],
                "category": item["category"],
                "photoUrl": f"/uploads/{item['photo_filename']}",
            }
        )

    lost_rows = db.execute(
        f"SELECT * FROM lost_reports WHERE order_id IN ({placeholders})",
        order_ids,
    ).fetchall()
    lost_by_order: dict[str, dict[str, Any]] = {}
    for lr in lost_rows:
        lost_by_order[lr["order_id"]] = {
            "id": lr["id"],
            "garmentIds": json.loads(lr["garment_ids_json"]),
            "note": lr["note"],
            "status": lr["status"],
            "staffNote": lr["staff_note"],
            "reportedAt": lr["reported_at"],
            "resolvedAt": lr["resolved_at"],
        }

    result: list[dict[str, Any]] = []
    for row in order_rows:
        oid = row["id"]
        result.append(
            {
                "key": oid,
                "laundryId": row["laundry_id"],
                "studentName": row["student_name"],
                "room": row["room"],
                "slotDays": get_slot_days(row["laundry_id"]),
                "stage": row["stage"],
                "notes": row["notes"],
                "createdAt": row["created_at"],
                "updatedAt": row["updated_at"],
                "garments": items_by_order.get(oid, []),
                "garmentIds": [g["id"] for g in items_by_order.get(oid, [])],
                "lostReport": lost_by_order.get(oid),
                "qrUrl": f"/api/orders/{oid}/qr.svg",
            }
        )
    return result
