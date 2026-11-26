# JWASH

Hostel laundry & digital wardrobe tracker built around campus laundry rules — every student has a permanent 4-digit Laundry ID that determines their two weekly drop-off/pickup slot days (with Sunday closed campus-wide).

## Features

- **Real Authentication & Roles**:
  - Students can register or sign in with their 4-digit Laundry ID and password (plus update their room/hostel number).
  - Laundry Staff sign in to a dedicated Staff Desk session.
- **Server-Persisted Digital Wardrobe**:
  - Upload garment photos once (`PNG`, `JPG`, `WEBP`, `GIF` up to 8 MB) with category and color tags.
  - Files are stored on disk under `uploads/` and metadata in SQLite (`instance/jwash.db`), with search, category filters, and photo lightbox.
- **Laundry Orders & Scannable QR Ticket Stubs**:
  - Bundle saved wardrobe garments into an order with optional wash/bag notes.
  - Every order gets a unique ticket key (`JW-<ID>-<HASH>`), a server-generated SVG QR code (`/api/orders/<id>/qr.svg`), and a 4-step stage tracker (`Submitted` -> `Received` -> `Ready` -> `Delivered`).
  - Students can cancel `pending` orders before staff confirm receipt.
- **Lost & Found Workflow**:
  - Look up orders by 4-digit Laundry ID, select missing garment(s) linked to saved photos, and file a lost claim.
  - Staff can track (`open` -> `investigating` -> `resolved`) and add resolution notes.
- **Staff Desk**:
  - Live summary KPIs (`Total`, `Pending`, `Received`, `Ready`, `Open Lost Claims`), search by Laundry ID / student / room / order key, stage filtering, quick stage advancement, and claim resolution modal.

## Tech Stack

- **Backend**: Python, Flask, SQLite, Werkzeug password hashing, `qrcode` (SVG)
- **Frontend**: Vanilla HTML, CSS, and JavaScript (`static/`)

## Running Locally

Using [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run jwash
```

Or with standard `venv` + `pip`:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Demo Accounts (seeded automatically on first run)

- **Student**: Laundry ID `2464` / Password `student123`
- **Staff**: Username `staff` / Password `staff123`

## Running Tests

```bash
uv run pytest -v
```

## Project Structure

```text
├── app.py                   # Convenience runner
├── pyproject.toml           # Project dependencies & entrypoint
├── requirements.txt         # Exported pip requirements
├── src/jwash/
│   ├── __init__.py          # Package entrypoint
│   ├── app.py               # Flask app factory & REST API routes
│   └── db.py                # SQLite schema, seed data & serialization
├── static/
│   ├── index.html           # SPA markup
│   ├── style.css            # Styling
│   └── script.js            # Frontend state & API integration
└── tests/
    └── test_app.py          # Pytest API test suite
```
