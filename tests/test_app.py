"""End-to-end API tests for JWASH Flask backend."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from jwash import create_app


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "test.db"
    upload_dir = tmp_path / "uploads"
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(db_path),
            "UPLOAD_FOLDER": str(upload_dir),
            "SEED_DEMO_DATA": True,
        }
    )
    with app.test_client() as test_client:
        yield test_client


def _register_student(client, name="Rohan Verma", room="H4-112", laundry_id="3120", password="password123"):
    return client.post(
        "/api/auth/register",
        json={
            "name": name,
            "room": room,
            "laundryId": laundry_id,
            "password": password,
        },
    )


def _login_staff(client):
    return client.post(
        "/api/auth/login",
        json={"role": "staff", "username": "staff", "password": "staff123"},
    )


def test_health_and_frontend_served(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}

    home = client.get("/")
    assert home.status_code == 200
    assert b"JWASH" in home.data


def test_student_registration_login_and_profile_update(client):
    # Invalid laundry ID rejected
    bad = _register_student(client, laundry_id="12AB")
    assert bad.status_code == 400

    # Valid registration
    reg = _register_student(client)
    assert reg.status_code == 201
    user = reg.get_json()["user"]
    assert user["laundryId"] == "3120"
    assert user["slotDays"] == "Monday & Thursday"  # 3120 % 3 == 0

    # Duplicate laundry ID rejected
    dup = _register_student(client)
    assert dup.status_code == 409

    # Profile update
    upd = client.patch("/api/auth/profile", json={"room": "H4-305"})
    assert upd.status_code == 200
    assert upd.get_json()["user"]["room"] == "H4-305"

    # Logout and sign back in
    client.post("/api/auth/logout")
    me = client.get("/api/auth/me")
    assert me.get_json()["user"] is None

    login = client.post(
        "/api/auth/login",
        json={"role": "student", "laundryId": "3120", "password": "password123"},
    )
    assert login.status_code == 200
    assert login.get_json()["user"]["room"] == "H4-305"


def test_wardrobe_upload_delete_and_order_lifecycle(client):
    assert _register_student(client, laundry_id="4001").status_code == 201

    # Upload garment image
    img_bytes = io.BytesIO(b"\x89PNG\r\n\x1a\nfake-png-content")
    up = client.post(
        "/api/garments",
        data={
            "name": "White Linen Shirt",
            "category": "Shirts",
            "color": "White",
            "photo": (img_bytes, "shirt.png"),
        },
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    garment = up.get_json()["garment"]
    assert garment["name"] == "White Linen Shirt"
    assert garment["photoUrl"].startswith("/uploads/")

    # Reject unsupported file extension
    bad_up = client.post(
        "/api/garments",
        data={
            "name": "Bad",
            "photo": (io.BytesIO(b"<svg></svg>"), "bad.svg"),
        },
        content_type="multipart/form-data",
    )
    assert bad_up.status_code == 400

    # Create order
    ord_res = client.post(
        "/api/orders",
        json={"garmentIds": [garment["id"]], "notes": "Cold wash"},
    )
    assert ord_res.status_code == 201
    order = ord_res.get_json()["order"]
    assert order["stage"] == "pending"
    assert order["notes"] == "Cold wash"
    assert len(order["garments"]) == 1

    # QR SVG endpoint works
    qr = client.get(order["qrUrl"])
    assert qr.status_code == 200
    assert qr.mimetype == "image/svg+xml"
    assert b"<svg" in qr.data

    # Deleting garment from wardrobe keeps photo & order snapshot intact
    del_g = client.delete(f"/api/garments/{garment['id']}")
    assert del_g.status_code == 200
    img_res = client.get(garment["photoUrl"])
    assert img_res.status_code == 200

    # Student cannot advance stage
    forb = client.patch(f"/api/orders/{order['key']}/stage", json={"stage": "received"})
    assert forb.status_code == 403

    # Cancel pending order succeeds
    cancel = client.delete(f"/api/orders/{order['key']}")
    assert cancel.status_code == 200


def test_staff_desk_and_lost_found_workflow(client):
    # Demo student 2464 signs in
    login = client.post(
        "/api/auth/login",
        json={"role": "student", "laundryId": "2464", "password": "student123"},
    )
    assert login.status_code == 200

    # Lookup orders by Laundry ID
    lookup = client.get("/api/orders/lookup?laundryId=2464")
    assert lookup.status_code == 200
    orders = lookup.get_json()["orders"]
    assert len(orders) >= 1
    target_order = orders[0]
    missing_gid = target_order["garments"][0]["id"]

    # File lost report
    lost_res = client.post(
        f"/api/orders/{target_order['key']}/lost-report",
        json={"garmentIds": [missing_gid], "note": "Shirt was missing from bag"},
    )
    assert lost_res.status_code == 201
    assert lost_res.get_json()["order"]["lostReport"]["status"] == "open"

    # Duplicate lost report blocked
    dup_lost = client.post(
        f"/api/orders/{target_order['key']}/lost-report",
        json={"garmentIds": [missing_gid], "note": "Duplicate"},
    )
    assert dup_lost.status_code == 409

    # Staff logs in, filters, updates stage & resolves lost report
    client.post("/api/auth/logout")
    assert _login_staff(client).status_code == 200

    staff_list = client.get("/api/orders?lostOnly=true&q=2464")
    assert staff_list.status_code == 200
    data = staff_list.get_json()
    assert len(data["orders"]) == 1
    assert data["stats"]["openLost"] == 1

    stage_res = client.patch(
        f"/api/orders/{target_order['key']}/stage",
        json={"stage": "delivered"},
    )
    assert stage_res.status_code == 200
    assert stage_res.get_json()["order"]["stage"] == "delivered"

    resolve_res = client.patch(
        f"/api/orders/{target_order['key']}/lost-report",
        json={"status": "resolved", "staffNote": "Found in iron rack, handed over."},
    )
    assert resolve_res.status_code == 200
    lr = resolve_res.get_json()["order"]["lostReport"]
    assert lr["status"] == "resolved"
    assert lr["staffNote"] == "Found in iron rack, handed over."
