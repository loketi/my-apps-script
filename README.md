# Quotation & Invoice Maker (Flask)

A simple hosted web app for small businesses to create branded quotations, invoices, receipts, and delivery notes.

## Features (MVP)
- Business profile + logo upload
- Customer database (CRUD + search)
- Product/service catalogue
- Document creation: quotation, invoice, receipt, delivery note
- Automatic line totals, subtotal, discount, tax, and grand total
- Configurable taxes (name/rate/default/active), no single hardcoded rate
- Automatic document numbering per document type
- PDF generation (WeasyPrint HTML/CSS templates)
- Payment tracking for invoices/receipts: unpaid / partially paid / paid
- Document history + filters + duplicate/convert
- Currency options: KES, UGX, TZS, USD, GBP, EUR
- Plan limits: Free = 5 documents/month, Pro/Business = unlimited (license key placeholder)

## Stack
- Python + Flask
- SQLite (SQLAlchemy)
- Jinja2 + Bootstrap 5
- WeasyPrint (HTML -> PDF)
- Gunicorn for production

## Run locally

### 1. Install and configure

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY='change-me'
export DATA_DIR='./data'          # sqlite db + uploads stored here
```

### 2. Start the app

Development server (Flask, auto-reload/debug as configured in `run.py`):

```bash
python run.py
```

Or run with Gunicorn (closer to production):

```bash
gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120 run:app
```

Then open http://localhost:8080 (or your chosen `$PORT`).

On first run:
1. Register the admin account at `/register` (only available until the first user is created).
2. Go to **Settings** to set your business name/logo/currency/tax/numbering.
3. Add customers and catalogue items, then create documents.

### 3. Stop the app

- If it's running in the foreground terminal: press `Ctrl+C`.
- If you started it in the background, stop that process (for example, find its PID with `ps`/`pgrep` and run `kill <PID>`).

## WeasyPrint system dependencies
WeasyPrint requires native libraries (Cairo/Pango/GDK-Pixbuf/fontconfig/fonts). If PDF generation fails with a missing-library error, install the system packages for your OS.

Typical Debian/Ubuntu packages:
```bash
sudo apt-get install -y libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libffi8 shared-mime-info fonts-dejavu-core
```

## Velixir deployment notes (recommended target)

This app is designed to run on [Velixir](https://velixir.net/) as a Python web app.

### Important Velixir considerations
- **Persistent storage:** add a Velixir **volume** mounted at `/data` (paid plan). Store SQLite + uploads there.
  - `DATA_DIR=/data` (DB defaults to `/data/app.db`)
  - `UPLOAD_DIR=/data/uploads`
- **Single replica with volume:** an app with a volume runs as a single replica and deploys restart (brief downtime). This is fine for this app.
- **Backups:** enable volume snapshots. Also use periodic manual DB/export backups (file-level DB snapshots can be inconsistent under write load; managed Postgres is the stronger option later).
- **Port:** bind to `$PORT` (Procfile uses gunicorn with `${PORT:-8080}`).
- **WeasyPrint on Velixir:** Velixir builds from source (no Dockerfile). Confirm the build/runtime image includes WeasyPrint’s native libs. If not, the safest fallback is to switch PDF generation to ReportLab.

### Environment variables (production)
- `SECRET_KEY` = long random secret
- `DATA_DIR` = `/data`
- `UPLOAD_DIR` = `/data/uploads`
- `DATABASE_URL` (optional) = SQLAlchemy URL. Default is SQLite at `$DATA_DIR/app.db`.
- `FREE_PLAN_DOC_LIMIT` (optional) = default 5

### Start command
Procfile:
```
web: gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120 run:app
```

Use 1 worker when using SQLite on a mounted volume.

## Data model
- `User` (admin login + plan)
- `BusinessProfile` (branding, numbering, defaults)
- `TaxSetting` (configurable tax rates)
- `Customer`
- `Item` (product/service catalogue)
- `Document` + `DocumentLine` (quote/invoice/receipt/delivery note)
- `Payment` (invoice/receipt payments)

## Plans / commercial logic
- **Free:** 5 documents per month (counted by document creation date)
- **Pro ($19 lifetime):** unlimited documents
- **Business ($39 lifetime):** unlimited documents + multiple templates / richer customer management (license validation is a placeholder in this MVP)

> Note: For a real hosted product, enforce licensing server-side (and do not trust client-side/local-only checks). This MVP includes a simple plan field + license-key placeholder.
