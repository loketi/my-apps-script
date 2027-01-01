from datetime import datetime, date
from decimal import Decimal
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from . import db


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    name = db.Column(db.String(255), nullable=False, default="Admin")
    password_hash = db.Column(db.String(255), nullable=False)
    plan = db.Column(db.String(20), nullable=False, default="free")  # free, pro, business
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_paid(self):
        return self.plan in ("pro", "business")


class BusinessProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False, default="My Business")
    email = db.Column(db.String(255))
    phone = db.Column(db.String(100))
    address = db.Column(db.Text)
    tax_id = db.Column(db.String(100))
    logo_path = db.Column(db.String(500))
    header_image_path = db.Column(db.String(500))
    footer_image_path = db.Column(db.String(500))
    default_currency = db.Column(db.String(10), default="KES")
    default_notes = db.Column(db.Text)
    default_terms = db.Column(db.Text)
    quote_prefix = db.Column(db.String(20), default="QT-")
    invoice_prefix = db.Column(db.String(20), default="INV-")
    receipt_prefix = db.Column(db.String(20), default="RCPT-")
    delivery_prefix = db.Column(db.String(20), default="DN-")
    quote_next = db.Column(db.Integer, default=1)
    invoice_next = db.Column(db.Integer, default=1)
    receipt_next = db.Column(db.Integer, default=1)
    delivery_next = db.Column(db.Integer, default=1)
    # business tier template selection
    document_template = db.Column(db.String(50), default="classic")
    # Bank details (shown on quotations/invoices)
    bank_name = db.Column(db.String(255))
    bank_account_name = db.Column(db.String(255))
    bank_account_number = db.Column(db.String(100))
    bank_swift_code = db.Column(db.String(100))
    bank_branch = db.Column(db.String(255))
    bank_code = db.Column(db.String(100))
    bank_branch_code = db.Column(db.String(100))


class TaxSetting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    rate = db.Column(db.Numeric(7, 4), nullable=False, default=Decimal("0.0000"))  # percent e.g. 16.0000
    is_default = db.Column(db.Boolean, default=False)
    active = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f"<Tax {self.name} {self.rate}%>"


class SalesPerson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255))
    phone = db.Column(db.String(100))
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    customers = db.relationship("Customer", backref="sales_person", lazy=True)

    def __repr__(self):
        return f"<SalesPerson {self.name}>"


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    company = db.Column(db.String(255))
    email = db.Column(db.String(255))
    phone = db.Column(db.String(100))
    address = db.Column(db.Text)
    tax_id = db.Column(db.String(100))
    notes = db.Column(db.Text)
    sales_person_id = db.Column(db.Integer, db.ForeignKey("sales_person.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    documents = db.relationship("Document", backref="customer", lazy=True)

    @property
    def display_name(self):
        if self.company:
            return f"{self.name} ({self.company})"
        return self.name


class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(20), nullable=False, default="service")  # product or service
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    unit_price = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    currency = db.Column(db.String(10), default="KES")
    taxable = db.Column(db.Boolean, default=True)
    active = db.Column(db.Boolean, default=True)


class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    doc_type = db.Column(db.String(20), nullable=False)  # quotation, invoice, receipt, delivery_note
    number = db.Column(db.String(50), nullable=False, unique=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=True)
    issue_date = db.Column(db.Date, nullable=False, default=date.today)
    due_date = db.Column(db.Date, nullable=True)
    currency = db.Column(db.String(10), nullable=False, default="KES")
    status = db.Column(db.String(20), nullable=False, default="draft")  # draft, issued
    payment_status = db.Column(db.String(20), nullable=False, default="unpaid")  # unpaid, partial, paid, na
    notes = db.Column(db.Text)
    terms = db.Column(db.Text)
    amount_in_words = db.Column(db.Text)
    sales_person = db.Column(db.String(255))
    sales_person_id = db.Column(db.Integer, db.ForeignKey("sales_person.id"), nullable=True)
    prepared_by = db.Column(db.String(255))
    source_quotation_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=True)
    source_invoice_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=True)
    subtotal = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    discount_total = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    tax_total = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    total = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    amount_paid = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    lines = db.relationship("DocumentLine", backref="document", cascade="all, delete-orphan", lazy=True, order_by="DocumentLine.position")
    payments = db.relationship("Payment", backref="document", cascade="all, delete-orphan", lazy=True, order_by="Payment.date.desc()")

    sales_person_ref = db.relationship("SalesPerson", foreign_keys=[sales_person_id])
    source_quotation = db.relationship("Document", foreign_keys=[source_quotation_id], remote_side="Document.id", backref="derived_invoices")
    source_invoice = db.relationship("Document", foreign_keys=[source_invoice_id], remote_side="Document.id", backref="derived_delivery_notes")

    @property
    def doc_type_label(self):
        return {
            "quotation": "Quotation",
            "invoice": "Invoice",
            "receipt": "Receipt",
            "delivery_note": "Delivery Note",
        }.get(self.doc_type, self.doc_type)

    @property
    def balance_due(self):
        total = self.total or Decimal("0")
        paid = self.amount_paid or Decimal("0")
        bal = total - paid
        return bal if bal > 0 else Decimal("0")

    def recompute_totals(self):
        subtotal = Decimal("0")
        discount_total = Decimal("0")
        tax_total = Decimal("0")
        for line in self.lines:
            qty = Decimal(str(line.quantity or 0))
            price = Decimal(str(line.unit_price or 0))
            line_gross = qty * price
            discount = Decimal(str(line.discount_amount or 0))
            if line.discount_percent and Decimal(str(line.discount_percent)) > 0:
                discount = line_gross * (Decimal(str(line.discount_percent)) / Decimal("100"))
            taxable_amount = line_gross - discount
            if taxable_amount < 0:
                taxable_amount = Decimal("0")
            tax = Decimal("0")
            rate = Decimal(str(line.tax_rate or 0))
            if line.tax_enabled and rate > 0:
                tax = taxable_amount * (rate / Decimal("100"))
            line.discount_amount = discount.quantize(Decimal("0.01"))
            line.tax_amount = tax.quantize(Decimal("0.01"))
            line.line_total = (taxable_amount + tax).quantize(Decimal("0.01"))
            subtotal += line_gross
            discount_total += discount
            tax_total += tax
        self.subtotal = subtotal.quantize(Decimal("0.01"))
        self.discount_total = discount_total.quantize(Decimal("0.01"))
        self.tax_total = tax_total.quantize(Decimal("0.01"))
        self.total = (self.subtotal - self.discount_total + self.tax_total).quantize(Decimal("0.01"))
        self.recompute_payment_status()

    def recompute_payment_status(self):
        # Only invoices/receipts track payment meaningfully; quotations/delivery notes are N/A by default.
        if self.doc_type not in ("invoice", "receipt"):
            if self.payment_status not in ("na",):
                self.payment_status = "na"
            return
        paid = sum((Decimal(str(p.amount or 0)) for p in self.payments), Decimal("0"))
        self.amount_paid = paid.quantize(Decimal("0.01"))
        total = Decimal(str(self.total or 0))
        if total <= 0:
            self.payment_status = "unpaid"
        elif paid <= 0:
            self.payment_status = "unpaid"
        elif paid < total:
            self.payment_status = "partial"
        else:
            self.payment_status = "paid"


class DocumentLine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("item.id"), nullable=True)
    position = db.Column(db.Integer, default=0)
    description = db.Column(db.String(500), nullable=False)
    quantity = db.Column(db.Numeric(14, 3), nullable=False, default=Decimal("1"))
    unit_price = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    discount_percent = db.Column(db.Numeric(7, 4), default=Decimal("0"))
    discount_amount = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    tax_enabled = db.Column(db.Boolean, default=False)
    tax_rate = db.Column(db.Numeric(7, 4), default=Decimal("0"))  # percent
    tax_amount = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))
    line_total = db.Column(db.Numeric(14, 2), default=Decimal("0.00"))

    item = db.relationship("Item")


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("document.id"), nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)
    amount = db.Column(db.Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    method = db.Column(db.String(50))
    reference = db.Column(db.String(100))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
