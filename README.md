# JWASH

Laundry tracker built for a campus system where each student has a fixed 4‑digit Laundry ID that determines the two days per week for drop‑off and pick‑up (Sunday is off for everyone).

## What it does

- Students register or sign in with their 4 digit Laundry ID and password, and can update their room number anytime.
- Based on your Laundry ID, the app shows your 2 weekly slot days and whether today is one of them.
- **Wardrobe**: upload a photo of a garment once (with category and optional color). Photos are saved on the server so you don't have to re-upload them for future orders.
- **New Order**: pick garments from your wardrobe, add optional wash/bag notes, and submit. Each order gets a ticket stub and a scannable QR code. Pending orders can be cancelled before staff mark them received.
- **Staff Desk**: staff log in separately to search/filter all orders, move them through `Pending -> Received -> Ready -> Delivered`, inspect garment photos, and manage lost claims.
- **Lost & Found**: look up any 4 digit Laundry ID, select the missing garment(s) linked to their saved photo, and file a claim that staff can investigate and mark resolved.

## About the slot days

Which 2 days an ID gets is calculated with `int(laundry_id) % 3` in `src/jwash/db.py` (`get_slot_days`), which skips sunday. Swap it for the actual slot mapping from your laundry office if needed.

## Tech used

- Backend: Python, Flask, SQLite, `qrcode`
- Frontend: HTML, CSS, vanilla JS (`static/`)

## How to run it

Using `uv`:

```bash
uv sync
uv run jwash
```

Or with `venv` and `pip`:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000` in your browser.

### Demo accounts

Seeded automatically on first run if the database is empty:

- Student: Laundry ID `2464` / password `student123`
- Staff: username `staff` / password `staff123`

## Tests

```bash
uv run pytest -v
```
