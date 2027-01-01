<!-- Aider Studio repo map — auto-generated. Do not edit by hand. -->
# Repository Map

_36 files indexed · 0 summarized. Summaries, outlines (with line numbers) and metadata only — NOT file contents. To work on a file's actual code, `/read` or `/add` it by the path shown._

## .clasp.json
- {

## .env.example
- SECRET_KEY=change-me-to-a-long-random-secret

## .gitignore
- # Python

## app/__init__.py
- def create_app():  ·L13
- def load_user(user_id):  ·L40
- def inject_globals():  ·L45
- def ensure_schema_upgrades():  ·L68
- def add_column(table, col_name, col_type_sql):  ·L77

## app/auth.py
- def login():  ·L10
- def register():  ·L27
- def logout():  ·L58

## app/models.py
- class User(UserMixin, db.Model):  ·L8
- def set_password(self, password):  ·L16
- def check_password(self, password):  ·L19
- def is_paid(self):  ·L23
- class BusinessProfile(db.Model):  ·L27
- class TaxSetting(db.Model):  ·L60
- def __repr__(self):  ·L67
- class SalesPerson(db.Model):  ·L71
- def __repr__(self):  ·L81
- class Customer(db.Model):  ·L85

## app/routes.py
- def money_filter(value, currency=""):  ·L18
- def datefmt(value, fmt="%d %b %Y"):  ·L23
- def dashboard():  ·L33
- def settings():  ·L52
- def save_tax():  ·L171
- def delete_tax(tax_id):  ·L206
- def customers():  ·L225
- def customer_new():  ·L240
- def customer_edit(customer_id):  ·L266
- def customer_delete(customer_id):  ·L292

## app/seed.py
- def ensure_seed_data():  ·L6

## app/static/css/app.css
- body { background: #f6f7fb; }

## app/static/js/app.js
- function toNum(v) {  ·L2
- const n = parseFloat(String(v || '').replace(/,/g, ''));  ·L3
- function fmt(n) {  ·L7
- const CURRENCY_NAMES = { KES: 'Kenya Shillings', UGX: 'Uganda Shillings', TZS: 'Tanzania Shillings', USD: 'US Dollars', GBP: 'British Pounds', EUR: 'Euros' };  ·L14
- function wordsUnder1000(n) {  ·L16
- const ones = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];  ·L17
- const tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];  ·L18
- const parts = [];  ·L19
- const h = Math.floor(n / 100);  ·L20
- const r = n % 100;  ·L21

## app/templates/auth/login.html
- {% extends "base.html" %}

## app/templates/auth/register.html
- {% extends "base.html" %}

## app/templates/base.html
- <!doctype html>

## app/templates/billing.html
- {% extends "base.html" %}

## app/templates/customers/form.html
- {% extends "base.html" %}

## app/templates/customers/list.html
- {% extends "base.html" %}

## app/templates/dashboard.html
- {% extends "base.html" %}

## app/templates/documents/form.html
- {% extends "base.html" %}

## app/templates/documents/list.html
- {% extends "base.html" %}

## app/templates/documents/pdf.html
- <!doctype html>

## app/templates/documents/view.html
- {% extends "base.html" %}

## app/templates/items/form.html
- {% extends "base.html" %}

## app/templates/items/list.html
- {% extends "base.html" %}

## app/templates/sales_people/form.html
- {% extends "base.html" %}

## app/templates/sales_people/list.html
- {% extends "base.html" %}

## app/templates/settings/index.html
- {% extends "base.html" %}

## app/utils.py
- def allowed_image(filename):  ·L26
- def save_image(file_storage, prefix="img"):  ·L30
- def save_logo(file_storage):  ·L44
- def upload_disk_path(filename):  ·L48
- def logo_disk_path(filename):  ·L54
- def parse_decimal(value, default="0"):  ·L58
- def parse_date(value):  ·L67
- def money(value, currency=""):  ·L78
- def get_or_create_profile():  ·L87
- def ensure_sales_person(name, email=None, phone=None):  ·L96

## appsscript.json
- {

## current-server-details.pdf
- (document — metadata only, not loaded)
- PDF document · 563 KB · process with code, not by reading into context

## launch-script
- source .venv/bin/activate

## nixpacks.toml
- # Best-effort config for Nixpacks-based builders (Velixir builds from source).

## Procfile
- web: gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 120 run:app

## README.md
- # Quotation & Invoice Maker (Flask)  ·L1
- ## Features (MVP)  ·L5
- ## Stack  ·L19
- ## Run locally  ·L26
- ### 1. Install and configure  ·L28
- ### 2. Start the app  ·L38
- ### 3. Stop the app  ·L59
- ## WeasyPrint system dependencies  ·L64
- ## Velixir deployment notes (recommended target)  ·L72
- ### Important Velixir considerations  ·L76

## requirements.txt
- Flask==3.0.3

## run.py
- import os

## velixir user login creds
- https://quoteinvoice.velixir.run/
