"""Generate JWASH project documentation PDF."""
import os, sys, textwrap
from pathlib import Path

BASE = Path(r'C:\Users\aditi\.gemini\antigravity\scratch\j-wash')
OUT = BASE / 'JWASH_Project_Report.pdf'

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Preformatted,
        PageBreak, Table, TableStyle, HRFlowable
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'reportlab'])
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Preformatted,
        PageBreak, Table, TableStyle, HRFlowable
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT

# --- Styles ---
styles = getSampleStyleSheet()

styles.add(ParagraphStyle(
    'CoverTitle', parent=styles['Title'],
    fontSize=28, leading=34, spaceAfter=12,
    textColor=colors.HexColor('#059669'), alignment=TA_CENTER
))
styles.add(ParagraphStyle(
    'CoverSub', parent=styles['Normal'],
    fontSize=14, leading=18, alignment=TA_CENTER,
    textColor=colors.HexColor('#64748B'), spaceAfter=6
))
styles.add(ParagraphStyle(
    'SectionHead', parent=styles['Heading1'],
    fontSize=16, leading=20, spaceBefore=18, spaceAfter=10,
    textColor=colors.HexColor('#1B2B3A'),
    borderWidth=0, borderPadding=0,
))
styles.add(ParagraphStyle(
    'SubHead', parent=styles['Heading2'],
    fontSize=12, leading=15, spaceBefore=12, spaceAfter=6,
    textColor=colors.HexColor('#059669'),
))
styles.add(ParagraphStyle(
    'Body', parent=styles['Normal'],
    fontSize=10, leading=14, spaceAfter=8,
    textColor=colors.HexColor('#1B2B3A'),
))
styles.add(ParagraphStyle(
    'CodeBlock', fontName='Courier', fontSize=7.5, leading=10,
    spaceAfter=8, spaceBefore=4,
    backColor=colors.HexColor('#F0F7F4'),
    borderWidth=0.5, borderColor=colors.HexColor('#D1D9D6'),
    borderPadding=6,
    textColor=colors.HexColor('#1B2B3A'),
))

def add_section(story, title):
    story.append(HRFlowable(width='100%', thickness=1, color=colors.HexColor('#D1D9D6'), spaceAfter=4))
    story.append(Paragraph(title, styles['SectionHead']))

def add_sub(story, title):
    story.append(Paragraph(title, styles['SubHead']))

def add_body(story, text):
    story.append(Paragraph(text, styles['Body']))

def add_code(story, text, max_lines=40):
    lines = text.splitlines()
    if len(lines) > max_lines:
        lines = lines[:max_lines] + [f'  ... ({len(lines) - max_lines} more lines)']
    # Escape XML entities for reportlab
    cleaned = '\n'.join(lines)
    cleaned = cleaned.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    story.append(Preformatted(cleaned, styles['CodeBlock']))

def read_file(rel_path):
    p = BASE / rel_path
    if p.exists():
        return p.read_text(encoding='utf-8', errors='replace')
    return f'(file not found: {rel_path})'

# --- Build Story ---
story = []

# Cover Page
story.append(Spacer(1, 2 * inch))
story.append(Paragraph('JWASH', styles['CoverTitle']))
story.append(Paragraph('Laundry & Wardrobe Tracker', styles['CoverSub']))
story.append(Spacer(1, 0.3 * inch))
story.append(Paragraph('Project Documentation', styles['CoverSub']))
story.append(Spacer(1, 0.5 * inch))
story.append(Paragraph('November 2026', styles['CoverSub']))
story.append(PageBreak())

# Table of Contents
add_section(story, 'Table of Contents')
toc_items = [
    '1. Project Overview',
    '2. Tech Stack',
    '3. Backend Architecture',
    '4. Frontend Design',
    '5. Database Schema',
    '6. API Reference',
    '7. Dependencies',
    '8. How to Run',
]
for item in toc_items:
    add_body(story, f'&bull; {item}')
story.append(PageBreak())

# 1. Project Overview
add_section(story, '1. Project Overview')
add_body(story, '<b>JWASH</b> is a laundry tracking web application designed for environments where each user has a fixed 4-digit Laundry ID that determines their weekly pickup/dropoff schedule.')
add_body(story, '<b>Key Features:</b>')
features = [
    '<b>Digital Wardrobe</b> - Upload garment photos once; they are saved server-side and reused for every future laundry order.',
    '<b>Order Management</b> - Bundle garments into pickup orders, receive a unique ticket key and scannable QR code for each.',
    '<b>Order Lifecycle</b> - Orders move through stages: Submitted, Received, Ready, Delivered. Students and staff each see the relevant status.',
    '<b>Staff Desk</b> - Staff can search/filter all orders, advance wash stages, inspect garment photos, and manage lost item claims.',
    '<b>Lost &amp; Found</b> - Look up any Laundry ID, select which garment(s) went missing (with photos), and file claims that staff investigate.',
    '<b>Slot Schedule</b> - Each Laundry ID is assigned 2 weekly slot days (Sunday off for everyone). The app shows today\'s eligibility.',
]
for f in features:
    add_body(story, f'&bull; {f}')
story.append(PageBreak())

# 2. Tech Stack
add_section(story, '2. Tech Stack')
stack = [
    ['Component', 'Technology', 'Why'],
    ['Backend', 'Python + Flask', 'Lightweight, well-documented micro-framework ideal for small REST APIs'],
    ['Database', 'SQLite', 'Zero-config, file-based DB perfect for single-server apps'],
    ['QR Codes', 'qrcode library', 'Generates scannable QR PNGs from order keys'],
    ['Auth', 'Flask sessions', 'Simple cookie-based sessions; no external auth service needed'],
    ['Frontend', 'HTML + CSS + JS', 'Vanilla SPA with no build step; fast to load, easy to deploy'],
    ['Typography', 'Google Fonts', 'Work Sans (body) + Space Mono (monospace accents)'],
    ['Icons', 'Inline SVG + Font Awesome', 'No extra image files; scalable vector icons'],
    ['Package Mgmt', 'uv / pip', 'Fast Python dependency management with lockfile support'],
]
t = Table(stack, colWidths=[1.2*inch, 1.5*inch, 3.5*inch])
t.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#059669')),
    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,-1), 9),
    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#D1D9D6')),
    ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#F6FAF8')),
    ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ('TOPPADDING', (0,0), (-1,-1), 6),
    ('BOTTOMPADDING', (0,0), (-1,-1), 6),
    ('LEFTPADDING', (0,0), (-1,-1), 8),
]))
story.append(t)
story.append(PageBreak())

# 3. Backend Architecture
add_section(story, '3. Backend Architecture')

add_sub(story, '3.1 Application Entry Point (app.py)')
add_body(story, 'The root <font face="Courier">app.py</font> imports the Flask app factory and runs the development server:')
add_code(story, read_file('app.py'))

add_sub(story, '3.2 Flask App Factory (src/jwash/app.py)')
add_body(story, 'The main application module defines all routes, session management, file uploads, and QR generation. Key sections:')
app_code = read_file('src/jwash/app.py')
add_code(story, app_code, max_lines=55)

add_sub(story, '3.3 Database Layer (src/jwash/db.py)')
add_body(story, 'Handles SQLite connection, schema creation, seed data, and slot-day calculation:')
db_code = read_file('src/jwash/db.py')
add_code(story, db_code, max_lines=55)

add_sub(story, '3.4 Order Lifecycle')
add_body(story, 'Each order moves through four stages:')
lifecycle = [
    ['Stage', 'Triggered By', 'Description'],
    ['Pending', 'Student', 'Order submitted; waiting for staff to confirm receipt'],
    ['Received', 'Staff', 'Staff confirmed they have the laundry bag'],
    ['Ready', 'Staff', 'Washing done; garments ready for student pickup'],
    ['Delivered', 'Staff', 'Student has collected their garments'],
]
lt = Table(lifecycle, colWidths=[1.2*inch, 1.2*inch, 3.8*inch])
lt.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1B2B3A')),
    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,-1), 9),
    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#D1D9D6')),
    ('BACKGROUND', (0,1), (-1,-1), colors.white),
    ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ('TOPPADDING', (0,0), (-1,-1), 5),
    ('BOTTOMPADDING', (0,0), (-1,-1), 5),
]))
story.append(lt)
story.append(PageBreak())

# 4. Frontend Design
add_section(story, '4. Frontend Design')
add_body(story, 'The frontend is a single-page application built with vanilla HTML, CSS, and JavaScript. No framework or build step is required.')

add_sub(story, '4.1 HTML Structure (index.html)')
add_body(story, 'The page contains multiple <font face="Courier">&lt;section class="view"&gt;</font> elements. Only one is visible at a time (toggled by JS). Key views: Login, Wardrobe, New Order, My Orders, Lost &amp; Found, Staff Desk.')
add_code(story, read_file('static/index.html'), max_lines=35)

add_sub(story, '4.2 Styling (style.css)')
add_body(story, 'The CSS uses CSS custom properties for theming (emerald green primary, warm amber accent), glassmorphism-inspired modals, smooth transitions, and a fully responsive layout.')
add_code(story, read_file('static/style.css'), max_lines=40)

add_sub(story, '4.3 JavaScript SPA Logic (script.js)')
add_body(story, 'All API communication uses <font face="Courier">fetch()</font> with JSON payloads. The state object tracks the current user, garments, orders, and active tab. Key patterns:')
add_body(story, '&bull; <b>Tab navigation</b> - <font face="Courier">switchView()</font> hides all views and shows the selected one, loading data as needed.')
add_body(story, '&bull; <b>Wardrobe grid</b> - Garment cards are rendered dynamically with category filter pills and search.')
add_body(story, '&bull; <b>Ticket component</b> - <font face="Courier">makeTicket()</font> builds a reusable order card with QR stub, stage stepper, and garment thumbnails.')
add_body(story, '&bull; <b>Toast notifications</b> - Non-blocking messages slide in from the right on success/error.')
add_code(story, read_file('static/script.js'), max_lines=40)
story.append(PageBreak())

# 5. Database Schema
add_section(story, '5. Database Schema')
add_body(story, 'SQLite tables created in <font face="Courier">db.py</font>:')
schema = [
    ['Table', 'Columns', 'Purpose'],
    ['users', 'id, name, room, laundry_id, password_hash, role, created_at', 'Student and staff accounts'],
    ['garments', 'id, user_id, name, category, color, photo_path, created_at', 'Saved wardrobe items with photos'],
    ['orders', 'id, key, user_id, notes, stage, created_at', 'Laundry orders with lifecycle stage'],
    ['order_items', 'id, order_id, garment_id', 'Many-to-many link: order to garments'],
    ['lost_reports', 'id, order_id, note, status, staff_note, created_at', 'Missing garment claims'],
    ['lost_report_items', 'id, lost_report_id, garment_id', 'Which garments are reported missing'],
]
st = Table(schema, colWidths=[1.3*inch, 2.8*inch, 2.1*inch])
st.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#059669')),
    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTNAME', (0,1), (1,-1), 'Courier'),
    ('FONTSIZE', (0,0), (-1,-1), 8.5),
    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#D1D9D6')),
    ('BACKGROUND', (0,1), (-1,-1), colors.white),
    ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ('TOPPADDING', (0,0), (-1,-1), 5),
    ('BOTTOMPADDING', (0,0), (-1,-1), 5),
]))
story.append(st)
story.append(Spacer(1, 0.3*inch))

# 6. API Reference
add_section(story, '6. API Reference')
api_rows = [
    ['Method', 'Endpoint', 'Description'],
    ['POST', '/api/auth/register', 'Create a new student account'],
    ['POST', '/api/auth/login', 'Sign in (student or staff)'],
    ['POST', '/api/auth/logout', 'End the current session'],
    ['GET', '/api/auth/me', 'Get current user info (session check)'],
    ['PATCH', '/api/auth/profile', 'Update student name/room'],
    ['GET', '/api/garments', 'List all garments for logged-in student'],
    ['POST', '/api/garments', 'Upload a new garment (multipart form)'],
    ['DELETE', '/api/garments/:id', 'Remove a garment from wardrobe'],
    ['GET', '/api/orders', 'List orders (student: own; staff: all with filters)'],
    ['POST', '/api/orders', 'Create a new laundry order'],
    ['DELETE', '/api/orders/:key', 'Cancel a pending order'],
    ['PATCH', '/api/orders/:key/stage', 'Advance order stage (staff only)'],
    ['GET', '/api/orders/lookup', 'Look up orders by Laundry ID'],
    ['POST', '/api/orders/:key/lost-report', 'File a lost garment report'],
    ['PATCH', '/api/orders/:key/lost-report', 'Update lost report status (staff)'],
]
at = Table(api_rows, colWidths=[0.8*inch, 2.5*inch, 2.9*inch])
at.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1B2B3A')),
    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTNAME', (0,1), (0,-1), 'Helvetica-Bold'),
    ('FONTNAME', (1,1), (1,-1), 'Courier'),
    ('FONTSIZE', (0,0), (-1,-1), 8.5),
    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#D1D9D6')),
    ('BACKGROUND', (0,1), (-1,-1), colors.white),
    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F6FAF8')]),
    ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ('TOPPADDING', (0,0), (-1,-1), 4),
    ('BOTTOMPADDING', (0,0), (-1,-1), 4),
]))
story.append(at)
story.append(PageBreak())

# 7. Dependencies
add_section(story, '7. Dependencies')
add_sub(story, 'requirements.txt')
add_code(story, read_file('requirements.txt'))
add_sub(story, 'pyproject.toml')
add_code(story, read_file('pyproject.toml'))

# 8. How to Run
add_section(story, '8. How to Run')
add_sub(story, 'Using uv (recommended)')
add_code(story, 'uv sync\nuv run jwash')
add_sub(story, 'Using pip + venv')
add_code(story, 'python -m venv .venv\n# Windows: .venv\\Scripts\\activate\n# Linux/Mac: source .venv/bin/activate\npip install -r requirements.txt\npython app.py')
add_body(story, 'Then open <font face="Courier" color="#059669">http://127.0.0.1:5000</font> in your browser.')

add_sub(story, 'Demo Accounts')
demo = [
    ['Role', 'Username / ID', 'Password'],
    ['Student', '2464', 'student123'],
    ['Student', '1083', 'student123'],
    ['Staff', 'staff', 'staff123'],
]
dt = Table(demo, colWidths=[1.2*inch, 2*inch, 2*inch])
dt.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#059669')),
    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,-1), 10),
    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#D1D9D6')),
    ('BACKGROUND', (0,1), (-1,-1), colors.white),
    ('TOPPADDING', (0,0), (-1,-1), 6),
    ('BOTTOMPADDING', (0,0), (-1,-1), 6),
]))
story.append(dt)
add_body(story, '')
add_sub(story, 'Running Tests')
add_code(story, 'uv run pytest -v')

# --- Build PDF ---
doc = SimpleDocTemplate(
    str(OUT), pagesize=letter,
    topMargin=0.75*inch, bottomMargin=0.75*inch,
    leftMargin=0.85*inch, rightMargin=0.85*inch,
    title='JWASH Project Documentation',
    author='JWASH Team',
)

def add_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(colors.HexColor('#64748B'))
    canvas.drawCentredString(letter[0] / 2, 0.5 * inch, f'JWASH Project Documentation  |  Page {doc.page}')
    canvas.restoreState()

doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
print(f'PDF saved to {OUT}')
