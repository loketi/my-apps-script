import os
import uuid
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from functools import wraps
from flask import current_app, flash, redirect, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename
from . import db
from .models import Document, BusinessProfile, SalesPerson


CURRENCY_NAMES = {
    "KES": "Kenya Shillings",
    "UGX": "Uganda Shillings",
    "TZS": "Tanzania Shillings",
    "USD": "US Dollars",
    "GBP": "British Pounds",
    "EUR": "Euros",
}


ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


def allowed_image(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def save_image(file_storage, prefix="img"):
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_image(file_storage.filename):
        return None
    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    name = f"{prefix}_{uuid.uuid4().hex[:10]}.{ext}"
    upload_dir = current_app.config["UPLOAD_DIR"]
    os.makedirs(upload_dir, exist_ok=True)
    path = os.path.join(upload_dir, name)
    file_storage.save(path)
    return name


def save_logo(file_storage):
    return save_image(file_storage, prefix="logo")


def upload_disk_path(filename):
    if not filename:
        return None
    return os.path.join(current_app.config["UPLOAD_DIR"], filename)


def logo_disk_path(filename):
    return upload_disk_path(filename)


def parse_decimal(value, default="0"):
    if value is None or value == "":
        return Decimal(default)
    try:
        return Decimal(str(value).replace(",", ""))
    except (InvalidOperation, ValueError):
        return Decimal(default)


def parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def money(value, currency=""):
    try:
        amt = Decimal(str(value or 0))
    except Exception:
        amt = Decimal("0")
    formatted = f"{amt:,.2f}"
    return f"{currency} {formatted}".strip()


def get_or_create_profile():
    profile = BusinessProfile.query.first()
    if not profile:
        profile = BusinessProfile(name="My Business", default_currency="KES")
        db.session.add(profile)
        db.session.commit()
    return profile


def ensure_sales_person(name, email=None, phone=None):
    name = (name or "").strip()
    if not name:
        return None
    sp = SalesPerson.query.filter(db.func.lower(SalesPerson.name) == name.lower()).first()
    if sp:
        # update contact details if provided
        if email:
            sp.email = email
        if phone:
            sp.phone = phone
        return sp
    sp = SalesPerson(name=name, email=email or None, phone=phone or None, active=True)
    db.session.add(sp)
    db.session.flush()
    return sp


def next_document_number(doc_type):
    profile = get_or_create_profile()
    mapping = {
        "quotation": ("quote_prefix", "quote_next"),
        "invoice": ("invoice_prefix", "invoice_next"),
        "receipt": ("receipt_prefix", "receipt_next"),
        "delivery_note": ("delivery_prefix", "delivery_next"),
    }
    if doc_type not in mapping:
        raise ValueError("Unknown document type")
    prefix_attr, next_attr = mapping[doc_type]
    prefix = getattr(profile, prefix_attr) or ""
    n = getattr(profile, next_attr) or 1
    # ensure uniqueness (in case of manual edits)
    while True:
        candidate = f"{prefix}{int(n):04d}"
        exists = Document.query.filter_by(number=candidate).first()
        if not exists:
            setattr(profile, next_attr, int(n) + 1)
            db.session.flush()
            return candidate
        n += 1


def docs_created_this_month():
    now = datetime.utcnow()
    start = datetime(now.year, now.month, 1)
    return Document.query.filter(Document.created_at >= start).count()


def can_create_document():
    # Free plan: 5 documents per month. Paid: unlimited.
    if not current_user.is_authenticated:
        return False
    if current_user.plan in ("pro", "business"):
        return True
    limit = current_app.config.get("FREE_PLAN_DOC_LIMIT", 5)
    return docs_created_this_month() < limit


def require_document_quota(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not can_create_document():
            limit = current_app.config.get("FREE_PLAN_DOC_LIMIT", 5)
            flash(f"Free plan limit reached: {limit} documents per month. Upgrade to Pro for unlimited documents.", "warning")
            return redirect(url_for("main.billing"))
        return fn(*args, **kwargs)
    return wrapper


def _words_under_1000(n):
    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
            "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
    parts = []
    h = n // 100
    r = n % 100
    if h:
        parts.append(ones[h] + " Hundred")
    if r:
        if r < 20:
            parts.append(ones[r])
        else:
            t = tens[r // 10]
            o = ones[r % 10]
            parts.append(t + (" " + o if o else ""))
    return " ".join(parts).strip()


def number_to_words(n):
    n = int(n)
    if n == 0:
        return "Zero"
    scales = [
        (10**12, "Trillion"),
        (10**9, "Billion"),
        (10**6, "Million"),
        (10**3, "Thousand"),
    ]
    parts = []
    rem = n
    for value, name in scales:
        q = rem // value
        rem = rem % value
        if q:
            parts.append(_words_under_1000(q) + " " + name)
    if rem:
        parts.append(_words_under_1000(rem))
    return " ".join(parts).strip()


def amount_to_words(amount, currency_code=""):
    """Convert amount to words like 'Two Hundred Thousand Kenya Shillings Only'.
    Handles decimals as cents (e.g. 50 cents) for non-zero fractional part.
    """
    try:
        amt = Decimal(str(amount or 0)).quantize(Decimal("0.01"))
    except Exception:
        amt = Decimal("0.00")
    sign = "Minus " if amt < 0 else ""
    amt = abs(amt)
    whole = int(amt)
    cents = int((amt * 100) % 100)
    currency_name = CURRENCY_NAMES.get((currency_code or "").upper(), (currency_code or "").upper() or "Currency")
    words = number_to_words(whole) + " " + currency_name
    if cents > 0:
        words += f" and {number_to_words(cents)} Cents"
    words += " Only"
    return sign + words
