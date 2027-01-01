import os
from datetime import date, datetime
from decimal import Decimal
from flask import (Blueprint, render_template, request, redirect, url_for, flash,
                   send_file, current_app, abort)
from flask_login import login_required, current_user
from . import db
from .models import (BusinessProfile, TaxSetting, Customer, Item, Document,
                     DocumentLine, Payment, SalesPerson)
from .utils import (get_or_create_profile, save_logo, save_image, upload_disk_path, logo_disk_path, parse_decimal,
                    parse_date, money, next_document_number, require_document_quota,
                    docs_created_this_month, can_create_document, amount_to_words, ensure_sales_person)

bp = Blueprint("main", __name__)


@bp.app_template_filter("money")
def money_filter(value, currency=""):
    return money(value, currency)


@bp.app_template_filter("datefmt")
def datefmt(value, fmt="%d %b %Y"):
    if not value:
        return ""
    if isinstance(value, str):
        return value
    return value.strftime(fmt)


@bp.route("/")
@login_required
def dashboard():
    stats = {
        "customers": Customer.query.count(),
        "items": Item.query.count(),
        "quotations": Document.query.filter_by(doc_type="quotation").count(),
        "invoices": Document.query.filter_by(doc_type="invoice").count(),
        "unpaid": Document.query.filter_by(doc_type="invoice", payment_status="unpaid").count(),
        "partial": Document.query.filter_by(doc_type="invoice", payment_status="partial").count(),
        "paid": Document.query.filter_by(doc_type="invoice", payment_status="paid").count(),
    }
    recent = Document.query.order_by(Document.created_at.desc()).limit(8).all()
    month_count = docs_created_this_month()
    limit = current_app.config.get("FREE_PLAN_DOC_LIMIT", 5)
    return render_template("dashboard.html", stats=stats, recent=recent, month_count=month_count, limit=limit)


# ---------- Settings / Business profile ----------
@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    profile = get_or_create_profile()
    taxes = TaxSetting.query.order_by(TaxSetting.active.desc(), TaxSetting.name.asc()).all()
    if request.method == "POST":
        profile.name = (request.form.get("name") or "").strip() or profile.name
        profile.email = (request.form.get("email") or "").strip() or None
        profile.phone = (request.form.get("phone") or "").strip() or None
        profile.address = (request.form.get("address") or "").strip() or None
        profile.tax_id = (request.form.get("tax_id") or "").strip() or None
        profile.default_currency = request.form.get("default_currency") or profile.default_currency
        profile.default_notes = (request.form.get("default_notes") or "").strip() or None
        profile.default_terms = (request.form.get("default_terms") or "").strip() or None
        profile.quote_prefix = (request.form.get("quote_prefix") or "QT-").strip()
        profile.invoice_prefix = (request.form.get("invoice_prefix") or "INV-").strip()
        profile.receipt_prefix = (request.form.get("receipt_prefix") or "RCPT-").strip()
        profile.delivery_prefix = (request.form.get("delivery_prefix") or "DN-").strip()
        profile.document_template = request.form.get("document_template") or profile.document_template
        profile.bank_name = (request.form.get("bank_name") or "").strip() or None
        profile.bank_account_name = (request.form.get("bank_account_name") or "").strip() or None
        profile.bank_account_number = (request.form.get("bank_account_number") or "").strip() or None
        profile.bank_swift_code = (request.form.get("bank_swift_code") or "").strip() or None
        profile.bank_branch = (request.form.get("bank_branch") or "").strip() or None
        profile.bank_code = (request.form.get("bank_code") or "").strip() or None
        profile.bank_branch_code = (request.form.get("bank_branch_code") or "").strip() or None

        # numbering next values (allow manual correction)
        for field in ["quote_next", "invoice_next", "receipt_next", "delivery_next"]:
            val = request.form.get(field)
            if val:
                try:
                    setattr(profile, field, max(1, int(val)))
                except ValueError:
                    pass

        # logo upload (optional)
        logo = request.files.get("logo")
        new_logo_saved = False
        if logo and logo.filename:
            saved = save_logo(logo)
            if saved:
                old = upload_disk_path(profile.logo_path)
                if profile.logo_path and old and os.path.exists(old):
                    try:
                        os.remove(old)
                    except OSError:
                        pass
                profile.logo_path = saved
                new_logo_saved = True
            else:
                flash("Logo not saved. Allowed types: png, jpg, jpeg, gif, webp.", "warning")

        # Optional header image
        header_image = request.files.get("header_image")
        new_header_saved = False
        if header_image and header_image.filename:
            saved = save_image(header_image, prefix="header")
            if saved:
                old = upload_disk_path(profile.header_image_path)
                if profile.header_image_path and old and os.path.exists(old):
                    try:
                        os.remove(old)
                    except OSError:
                        pass
                profile.header_image_path = saved
                new_header_saved = True
            else:
                flash("Header image not saved. Allowed types: png, jpg, jpeg, gif, webp.", "warning")
        if request.form.get("remove_header_image") == "1" and profile.header_image_path and not new_header_saved:
            old = upload_disk_path(profile.header_image_path)
            if old and os.path.exists(old):
                try:
                    os.remove(old)
                except OSError:
                    pass
            profile.header_image_path = None

        # Optional footer image
        footer_image = request.files.get("footer_image")
        new_footer_saved = False
        if footer_image and footer_image.filename:
            saved = save_image(footer_image, prefix="footer")
            if saved:
                old = upload_disk_path(profile.footer_image_path)
                if profile.footer_image_path and old and os.path.exists(old):
                    try:
                        os.remove(old)
                    except OSError:
                        pass
                profile.footer_image_path = saved
                new_footer_saved = True
            else:
                flash("Footer image not saved. Allowed types: png, jpg, jpeg, gif, webp.", "warning")
        if request.form.get("remove_footer_image") == "1" and profile.footer_image_path and not new_footer_saved:
            old = upload_disk_path(profile.footer_image_path)
            if old and os.path.exists(old):
                try:
                    os.remove(old)
                except OSError:
                    pass
            profile.footer_image_path = None

        if request.form.get("remove_logo") == "1" and profile.logo_path and not new_logo_saved:
            old = upload_disk_path(profile.logo_path)
            if old and os.path.exists(old):
                try:
                    os.remove(old)
                except OSError:
                    pass
            profile.logo_path = None

        db.session.commit()
        flash("Settings saved.", "success")
        return redirect(url_for("main.settings"))

    return render_template("settings/index.html", profile=profile, taxes=taxes)


@bp.route("/settings/taxes", methods=["POST"])
@login_required
def save_tax():
    tax_id = request.form.get("tax_id")
    name = (request.form.get("name") or "").strip()
    rate = parse_decimal(request.form.get("rate"), "0")
    is_default = bool(request.form.get("is_default"))
    active = bool(request.form.get("active", "1"))
    if not name:
        flash("Tax name is required.", "danger")
        return redirect(url_for("main.settings"))
    if tax_id:
        tax = db.session.get(TaxSetting, int(tax_id))
        if not tax:
            abort(404)
    else:
        tax = TaxSetting()
        db.session.add(tax)
    tax.name = name
    tax.rate = rate
    tax.active = active
    tax.is_default = is_default
    if is_default:
        TaxSetting.query.filter(TaxSetting.id != (tax.id or 0)).update({TaxSetting.is_default: False})
    db.session.commit()
    # ensure one default exists
    if not TaxSetting.query.filter_by(is_default=True, active=True).first():
        first = TaxSetting.query.filter_by(active=True).first()
        if first:
            first.is_default = True
            db.session.commit()
    flash("Tax setting saved.", "success")
    return redirect(url_for("main.settings"))


@bp.route("/settings/taxes/<int:tax_id>/delete", methods=["POST"])
@login_required
def delete_tax(tax_id):
    tax = db.session.get(TaxSetting, tax_id)
    if not tax:
        abort(404)
    db.session.delete(tax)
    db.session.commit()
    # ensure a default remains
    if not TaxSetting.query.filter_by(is_default=True).first():
        first = TaxSetting.query.filter_by(active=True).first()
        if first:
            first.is_default = True
            db.session.commit()
    flash("Tax deleted.", "info")
    return redirect(url_for("main.settings"))


# ---------- Customers ----------
@bp.route("/customers")
@login_required
def customers():
    q = (request.args.get("q") or "").strip()
    query = Customer.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(Customer.name.ilike(like), Customer.company.ilike(like),
                   Customer.email.ilike(like), Customer.phone.ilike(like))
        )
    items = query.order_by(Customer.created_at.desc()).all()
    return render_template("customers/list.html", customers=items, q=q)


@bp.route("/customers/new", methods=["GET", "POST"])
@login_required
def customer_new():
    sales_people = SalesPerson.query.filter_by(active=True).order_by(SalesPerson.name.asc()).all()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        if not name:
            flash("Customer name is required.", "danger")
            return render_template("customers/form.html", customer=None, sales_people=sales_people)
        c = Customer(
            name=name,
            company=(request.form.get("company") or "").strip() or None,
            email=(request.form.get("email") or "").strip() or None,
            phone=(request.form.get("phone") or "").strip() or None,
            address=(request.form.get("address") or "").strip() or None,
            tax_id=(request.form.get("tax_id") or "").strip() or None,
            notes=(request.form.get("notes") or "").strip() or None,
            sales_person_id=int(request.form["sales_person_id"]) if request.form.get("sales_person_id") else None,
        )
        db.session.add(c)
        db.session.commit()
        flash("Customer added.", "success")
        return redirect(url_for("main.customers"))
    return render_template("customers/form.html", customer=None, sales_people=sales_people)


@bp.route("/customers/<int:customer_id>/edit", methods=["GET", "POST"])
@login_required
def customer_edit(customer_id):
    c = db.session.get(Customer, customer_id)
    if not c:
        abort(404)
    sales_people = SalesPerson.query.filter_by(active=True).order_by(SalesPerson.name.asc()).all()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        if not name:
            flash("Customer name is required.", "danger")
            return render_template("customers/form.html", customer=c, sales_people=sales_people)
        c.name = name
        c.company = (request.form.get("company") or "").strip() or None
        c.email = (request.form.get("email") or "").strip() or None
        c.phone = (request.form.get("phone") or "").strip() or None
        c.address = (request.form.get("address") or "").strip() or None
        c.tax_id = (request.form.get("tax_id") or "").strip() or None
        c.notes = (request.form.get("notes") or "").strip() or None
        c.sales_person_id = int(request.form["sales_person_id"]) if request.form.get("sales_person_id") else None
        db.session.commit()
        flash("Customer updated.", "success")
        return redirect(url_for("main.customers"))
    return render_template("customers/form.html", customer=c, sales_people=sales_people)


@bp.route("/customers/<int:customer_id>/delete", methods=["POST"])
@login_required
def customer_delete(customer_id):
    c = db.session.get(Customer, customer_id)
    if not c:
        abort(404)
    # detach documents rather than deleting history
    for d in c.documents:
        d.customer_id = None
    db.session.delete(c)
    db.session.commit()
    flash("Customer deleted.", "info")
    return redirect(url_for("main.customers"))


# ---------- Sales People ----------
@bp.route("/sales-people")
@login_required
def sales_people():
    people = SalesPerson.query.order_by(SalesPerson.active.desc(), SalesPerson.name.asc()).all()
    return render_template("sales_people/list.html", sales_people=people)


@bp.route("/sales-people/new", methods=["GET", "POST"])
@login_required
def sales_person_new():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        if not name:
            flash("Sales person name is required.", "danger")
            return render_template("sales_people/form.html", person=None)
        sp = SalesPerson(
            name=name,
            email=(request.form.get("email") or "").strip() or None,
            phone=(request.form.get("phone") or "").strip() or None,
            active=bool(request.form.get("active")),
        )
        db.session.add(sp)
        db.session.commit()
        flash("Sales person added.", "success")
        return redirect(url_for("main.sales_people"))
    return render_template("sales_people/form.html", person=None)


@bp.route("/sales-people/<int:person_id>/edit", methods=["GET", "POST"])
@login_required
def sales_person_edit(person_id):
    sp = db.session.get(SalesPerson, person_id)
    if not sp:
        abort(404)
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        if not name:
            flash("Sales person name is required.", "danger")
            return render_template("sales_people/form.html", person=sp)
        sp.name = name
        sp.email = (request.form.get("email") or "").strip() or None
        sp.phone = (request.form.get("phone") or "").strip() or None
        sp.active = bool(request.form.get("active"))
        db.session.commit()
        flash("Sales person updated.", "success")
        return redirect(url_for("main.sales_people"))
    return render_template("sales_people/form.html", person=sp)


@bp.route("/sales-people/<int:person_id>/delete", methods=["POST"])
@login_required
def sales_person_delete(person_id):
    sp = db.session.get(SalesPerson, person_id)
    if not sp:
        abort(404)
    # detach from customers/docs
    Customer.query.filter_by(sales_person_id=sp.id).update({Customer.sales_person_id: None})
    Document.query.filter_by(sales_person_id=sp.id).update({Document.sales_person_id: None})
    db.session.delete(sp)
    db.session.commit()
    flash("Sales person deleted.", "info")
    return redirect(url_for("main.sales_people"))


# ---------- Items ----------
@bp.route("/items")
@login_required
def items():
    q = (request.args.get("q") or "").strip()
    query = Item.query
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Item.name.ilike(like), Item.description.ilike(like)))
    items = query.order_by(Item.active.desc(), Item.name.asc()).all()
    return render_template("items/list.html", items=items, q=q)


@bp.route("/items/new", methods=["GET", "POST"])
@login_required
def item_new():
    profile = get_or_create_profile()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        if not name:
            flash("Item name is required.", "danger")
            return render_template("items/form.html", item=None, profile=profile)
        it = Item(
            kind=request.form.get("kind") or "service",
            name=name,
            description=(request.form.get("description") or "").strip() or None,
            unit_price=parse_decimal(request.form.get("unit_price"), "0"),
            currency=request.form.get("currency") or profile.default_currency,
            taxable=bool(request.form.get("taxable")),
            active=bool(request.form.get("active")),
        )
        db.session.add(it)
        db.session.commit()
        flash("Item saved.", "success")
        return redirect(url_for("main.items"))
    return render_template("items/form.html", item=None, profile=profile)


@bp.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def item_edit(item_id):
    it = db.session.get(Item, item_id)
    if not it:
        abort(404)
    profile = get_or_create_profile()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        if not name:
            flash("Item name is required.", "danger")
            return render_template("items/form.html", item=it, profile=profile)
        it.kind = request.form.get("kind") or it.kind
        it.name = name
        it.description = (request.form.get("description") or "").strip() or None
        it.unit_price = parse_decimal(request.form.get("unit_price"), "0")
        it.currency = request.form.get("currency") or it.currency
        it.taxable = bool(request.form.get("taxable"))
        it.active = bool(request.form.get("active"))
        db.session.commit()
        flash("Item updated.", "success")
        return redirect(url_for("main.items"))
    return render_template("items/form.html", item=it, profile=profile)


@bp.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def item_delete(item_id):
    it = db.session.get(Item, item_id)
    if not it:
        abort(404)
    db.session.delete(it)
    db.session.commit()
    flash("Item deleted.", "info")
    return redirect(url_for("main.items"))


# ---------- Documents ----------
DOC_TYPES = {"quotation", "invoice", "receipt", "delivery_note"}


def _doc_type_or_404(doc_type):
    if doc_type not in DOC_TYPES:
        abort(404)
    return doc_type


@bp.route("/documents")
@login_required
def documents():
    doc_type = request.args.get("type") or ""
    status = request.args.get("status") or ""
    payment_status = request.args.get("payment_status") or ""
    q = (request.args.get("q") or "").strip()
    query = Document.query
    if doc_type in DOC_TYPES:
        query = query.filter_by(doc_type=doc_type)
    if status:
        query = query.filter_by(status=status)
    if payment_status:
        query = query.filter_by(payment_status=payment_status)
    if q:
        like = f"%{q}%"
        query = query.outerjoin(Customer).filter(
            db.or_(Document.number.ilike(like), Customer.name.ilike(like), Customer.company.ilike(like))
        )
    docs = query.order_by(Document.created_at.desc()).all()
    return render_template("documents/list.html", documents=docs, q=q, doc_type=doc_type, status=status, payment_status=payment_status)


def _collect_lines_from_form(form):
    descriptions = form.getlist("line_description[]")
    quantities = form.getlist("line_quantity[]")
    prices = form.getlist("line_unit_price[]")
    discounts = form.getlist("line_discount_percent[]")
    tax_rates = form.getlist("line_tax_rate[]")
    tax_enableds = form.getlist("line_tax_enabled[]")
    item_ids = form.getlist("line_item_id[]")
    lines = []
    for i, desc in enumerate(descriptions):
        desc = (desc or "").strip()
        qty = parse_decimal(quantities[i] if i < len(quantities) else "1", "1")
        price = parse_decimal(prices[i] if i < len(prices) else "0", "0")
        disc = parse_decimal(discounts[i] if i < len(discounts) else "0", "0")
        rate = parse_decimal(tax_rates[i] if i < len(tax_rates) else "0", "0")
        tax_enabled = False
        # checkbox arrays are tricky; we use hidden+checkbox pattern ("0"/"1")
        if i < len(tax_enableds):
            tax_enabled = str(tax_enableds[i]) == "1"
        item_id = None
        if i < len(item_ids) and item_ids[i]:
            try:
                item_id = int(item_ids[i])
            except ValueError:
                item_id = None
        # skip completely empty rows
        if not desc and qty == 0 and price == 0:
            continue
        if not desc:
            continue
        lines.append({
            "item_id": item_id,
            "description": desc,
            "quantity": qty,
            "unit_price": price,
            "discount_percent": disc,
            "tax_rate": rate,
            "tax_enabled": tax_enabled,
        })
    return lines


def _resolve_sales_person(form, customer=None):
    sp_id = form.get("sales_person_id")
    sp = None
    if sp_id:
        try:
            sp = db.session.get(SalesPerson, int(sp_id))
        except (ValueError, TypeError):
            sp = None
    # fallback to customer assignment
    if not sp and customer and customer.sales_person_id:
        sp = db.session.get(SalesPerson, customer.sales_person_id)
    return sp


def _copy_lines(src_doc, target_doc):
    target_doc.lines.clear()
    for l in src_doc.lines:
        target_doc.lines.append(DocumentLine(
            item_id=l.item_id,
            position=l.position,
            description=l.description,
            quantity=l.quantity,
            unit_price=l.unit_price,
            discount_percent=l.discount_percent,
            discount_amount=l.discount_amount,
            tax_enabled=l.tax_enabled,
            tax_rate=l.tax_rate,
            tax_amount=l.tax_amount,
            line_total=l.line_total,
        ))


def _sync_linked_documents(quotation):
    # When a quotation is modified, propagate item/customer/currency/sales/totals
    # to linked invoices and delivery notes. Preserves numbers, dates, statuses,
    # and invoice payment records.
    if not quotation or quotation.doc_type != "quotation":
        return []
    updated = []

    invoices = Document.query.filter_by(source_quotation_id=quotation.id, doc_type="invoice").all()
    for inv in invoices:
        inv.customer_id = quotation.customer_id
        inv.currency = quotation.currency
        inv.sales_person = quotation.sales_person
        inv.sales_person_id = quotation.sales_person_id
        inv.notes = quotation.notes
        inv.terms = quotation.terms
        _copy_lines(quotation, inv)
        inv.recompute_totals()
        inv.amount_in_words = amount_to_words(inv.total, inv.currency)
        updated.append(inv)

        # also sync delivery notes linked to this invoice
        dns = Document.query.filter_by(source_invoice_id=inv.id, doc_type="delivery_note").all()
        for dn in dns:
            dn.customer_id = quotation.customer_id
            dn.currency = quotation.currency
            dn.sales_person = quotation.sales_person
            dn.sales_person_id = quotation.sales_person_id
            dn.notes = quotation.notes
            dn.terms = quotation.terms
            dn.source_quotation_id = quotation.id
            _copy_lines(quotation, dn)
            dn.recompute_totals()
            dn.payment_status = "na"
            updated.append(dn)

    # delivery notes linked directly to quotation (no invoice link)
    direct_dns = Document.query.filter_by(source_quotation_id=quotation.id, doc_type="delivery_note").all()
    for dn in direct_dns:
        if dn in updated:
            continue
        dn.customer_id = quotation.customer_id
        dn.currency = quotation.currency
        dn.sales_person = quotation.sales_person
        dn.sales_person_id = quotation.sales_person_id
        dn.notes = quotation.notes
        dn.terms = quotation.terms
        _copy_lines(quotation, dn)
        dn.recompute_totals()
        dn.payment_status = "na"
        updated.append(dn)
    return updated


def _apply_document_form(doc, form):
    profile = get_or_create_profile()
    doc.customer_id = int(form.get("customer_id")) if form.get("customer_id") else None
    customer = db.session.get(Customer, doc.customer_id) if doc.customer_id else None
    doc.issue_date = parse_date(form.get("issue_date")) or date.today()
    doc.due_date = parse_date(form.get("due_date"))
    doc.currency = form.get("currency") or profile.default_currency
    doc.status = form.get("status") or "draft"
    doc.notes = (form.get("notes") or "").strip() or None
    doc.terms = (form.get("terms") or "").strip() or None

    # Sales person (selectable, defaults from customer assignment)
    sp = _resolve_sales_person(form, customer)
    doc.sales_person_id = sp.id if sp else None
    doc.sales_person = sp.name if sp else ((form.get("sales_person") or "").strip() or None)

    # Paper trail links
    source_quotation_id = form.get("source_quotation_id")
    source_invoice_id = form.get("source_invoice_id")
    doc.source_quotation_id = int(source_quotation_id) if source_quotation_id else None
    doc.source_invoice_id = int(source_invoice_id) if source_invoice_id else None
    # Validate link types
    if doc.source_quotation_id:
        q = db.session.get(Document, doc.source_quotation_id)
        if not q or q.doc_type != "quotation":
            doc.source_quotation_id = None
        if doc.id and q and q.id == doc.id:
            doc.source_quotation_id = None
    if doc.source_invoice_id:
        inv = db.session.get(Document, doc.source_invoice_id)
        if not inv or inv.doc_type != "invoice":
            doc.source_invoice_id = None
        if doc.id and inv and inv.id == doc.id:
            doc.source_invoice_id = None
    # Delivery notes can link to both; invoices usually link to quotation.
    if doc.doc_type == "quotation":
        doc.source_quotation_id = None
        doc.source_invoice_id = None
    if doc.doc_type == "invoice":
        doc.source_invoice_id = None
    # If delivery note linked to an invoice, infer quotation link when missing.
    if doc.doc_type == "delivery_note" and doc.source_invoice_id and not doc.source_quotation_id:
        inv = db.session.get(Document, doc.source_invoice_id)
        if inv and inv.source_quotation_id:
            doc.source_quotation_id = inv.source_quotation_id

    doc.prepared_by = (form.get("prepared_by") or "").strip() or None

    manual_words = (form.get("amount_in_words") or "").strip()
    doc.amount_in_words = manual_words or None

    # replace lines
    doc.lines.clear()
    lines = _collect_lines_from_form(form)
    for idx, data in enumerate(lines):
        doc.lines.append(DocumentLine(position=idx, **data))

    doc.recompute_totals()
    # Auto-generate amount in words for quotations/invoices when not manually provided.
    if doc.doc_type in ("quotation", "invoice") and not doc.amount_in_words:
        doc.amount_in_words = amount_to_words(doc.total, doc.currency)
    # for non-invoice/receipt ensure payment status N/A
    if doc.doc_type not in ("invoice", "receipt"):
        doc.payment_status = "na"


@bp.route("/documents/new/<doc_type>", methods=["GET", "POST"])
@login_required
@require_document_quota
def document_new(doc_type):
    doc_type = _doc_type_or_404(doc_type)
    profile = get_or_create_profile()
    customers = Customer.query.order_by(Customer.name.asc()).all()
    items = Item.query.filter_by(active=True).order_by(Item.name.asc()).all()
    taxes = TaxSetting.query.filter_by(active=True).order_by(TaxSetting.name.asc()).all()
    default_tax = TaxSetting.query.filter_by(active=True, is_default=True).first()
    sales_people = SalesPerson.query.filter_by(active=True).order_by(SalesPerson.name.asc()).all()
    quotations = Document.query.filter_by(doc_type="quotation").order_by(Document.created_at.desc()).all()
    invoices = Document.query.filter_by(doc_type="invoice").order_by(Document.created_at.desc()).all()

    if request.method == "POST":
        doc = Document(doc_type=doc_type)
        doc.number = next_document_number(doc_type)
        _apply_document_form(doc, request.form)
        if not doc.lines:
            db.session.rollback()
            flash("Add at least one line item.", "danger")
            return render_template("documents/form.html", doc=None, doc_type=doc_type, customers=customers, items=items,
                                   taxes=taxes, default_tax=default_tax, profile=profile, sales_people=sales_people,
                                   quotations=quotations, invoices=invoices)
        db.session.add(doc)
        db.session.commit()
        flash(f"{doc.doc_type_label} {doc.number} created.", "success")
        return redirect(url_for("main.document_view", document_id=doc.id))

    # defaults for new doc
    preset_customer_id = request.args.get("customer_id")
    preset_quotation_id = request.args.get("quotation_id")
    preset_invoice_id = request.args.get("invoice_id")
    doc_defaults = {
        "currency": profile.default_currency,
        "issue_date": date.today().isoformat(),
        "notes": profile.default_notes or "",
        "terms": profile.default_terms or "",
        "customer_id": int(preset_customer_id) if preset_customer_id and preset_customer_id.isdigit() else None,
        "source_quotation_id": int(preset_quotation_id) if preset_quotation_id and preset_quotation_id.isdigit() else None,
        "source_invoice_id": int(preset_invoice_id) if preset_invoice_id and preset_invoice_id.isdigit() else None,
    }
    # Prefill from quotation when creating invoice/delivery note
    source_doc = None
    if doc_type == "invoice" and doc_defaults["source_quotation_id"]:
        source_doc = db.session.get(Document, doc_defaults["source_quotation_id"])
    elif doc_type == "delivery_note" and doc_defaults["source_invoice_id"]:
        source_doc = db.session.get(Document, doc_defaults["source_invoice_id"])
        if source_doc and source_doc.source_quotation_id and not doc_defaults["source_quotation_id"]:
            doc_defaults["source_quotation_id"] = source_doc.source_quotation_id
    elif doc_type == "delivery_note" and doc_defaults["source_quotation_id"]:
        source_doc = db.session.get(Document, doc_defaults["source_quotation_id"])

    prefill_lines = None
    if source_doc:
        doc_defaults["customer_id"] = source_doc.customer_id
        doc_defaults["currency"] = source_doc.currency
        doc_defaults["notes"] = source_doc.notes or ""
        doc_defaults["terms"] = source_doc.terms or ""
        doc_defaults["sales_person_id"] = source_doc.sales_person_id
        prefill_lines = source_doc.lines

    return render_template("documents/form.html", doc=None, doc_type=doc_type, customers=customers, items=items,
                           taxes=taxes, default_tax=default_tax, profile=profile, doc_defaults=doc_defaults,
                           sales_people=sales_people, quotations=quotations, invoices=invoices, prefill_lines=prefill_lines)


@bp.route("/documents/<int:document_id>")
@login_required
def document_view(document_id):
    doc = db.session.get(Document, document_id)
    if not doc:
        abort(404)
    return render_template("documents/view.html", doc=doc)


@bp.route("/documents/<int:document_id>/edit", methods=["GET", "POST"])
@login_required
def document_edit(document_id):
    doc = db.session.get(Document, document_id)
    if not doc:
        abort(404)
    profile = get_or_create_profile()
    customers = Customer.query.order_by(Customer.name.asc()).all()
    items = Item.query.filter_by(active=True).order_by(Item.name.asc()).all()
    taxes = TaxSetting.query.filter_by(active=True).order_by(TaxSetting.name.asc()).all()
    default_tax = TaxSetting.query.filter_by(active=True, is_default=True).first()
    sales_people = SalesPerson.query.filter_by(active=True).order_by(SalesPerson.name.asc()).all()
    quotations = Document.query.filter(Document.doc_type == "quotation", Document.id != doc.id).order_by(Document.created_at.desc()).all()
    invoices = Document.query.filter(Document.doc_type == "invoice", Document.id != doc.id).order_by(Document.created_at.desc()).all()
    if request.method == "POST":
        _apply_document_form(doc, request.form)
        if not doc.lines:
            db.session.rollback()
            flash("Add at least one line item.", "danger")
            return render_template("documents/form.html", doc=doc, doc_type=doc.doc_type, customers=customers, items=items,
                                   taxes=taxes, default_tax=default_tax, profile=profile, sales_people=sales_people,
                                   quotations=quotations, invoices=invoices)
        synced = []
        if doc.doc_type == "quotation":
            synced = _sync_linked_documents(doc)
        db.session.commit()
        if synced:
            names = ", ".join(sorted({d.number for d in synced}))
            flash(f"Document updated. Linked documents updated: {names}.", "success")
        else:
            flash("Document updated.", "success")
        return redirect(url_for("main.document_view", document_id=doc.id))
    return render_template("documents/form.html", doc=doc, doc_type=doc.doc_type, customers=customers, items=items,
                           taxes=taxes, default_tax=default_tax, profile=profile, sales_people=sales_people,
                           quotations=quotations, invoices=invoices)


@bp.route("/documents/<int:document_id>/delete", methods=["POST"])
@login_required
def document_delete(document_id):
    doc = db.session.get(Document, document_id)
    if not doc:
        abort(404)
    db.session.delete(doc)
    db.session.commit()
    flash("Document deleted.", "info")
    return redirect(url_for("main.documents"))


@bp.route("/documents/<int:document_id>/duplicate", methods=["POST"])
@login_required
@require_document_quota
def document_duplicate(document_id):
    src = db.session.get(Document, document_id)
    if not src:
        abort(404)
    doc = Document(
        doc_type=src.doc_type,
        number=next_document_number(src.doc_type),
        customer_id=src.customer_id,
        issue_date=date.today(),
        due_date=src.due_date,
        currency=src.currency,
        status="draft",
        payment_status="na" if src.doc_type not in ("invoice", "receipt") else "unpaid",
        notes=src.notes,
        terms=src.terms,
        amount_in_words=src.amount_in_words,
        sales_person=src.sales_person,
    )
    for l in src.lines:
        doc.lines.append(DocumentLine(
            item_id=l.item_id,
            position=l.position,
            description=l.description,
            quantity=l.quantity,
            unit_price=l.unit_price,
            discount_percent=l.discount_percent,
            discount_amount=l.discount_amount,
            tax_enabled=l.tax_enabled,
            tax_rate=l.tax_rate,
            tax_amount=l.tax_amount,
            line_total=l.line_total,
        ))
    doc.recompute_totals()
    db.session.add(doc)
    db.session.commit()
    flash(f"Duplicated as {doc.number}.", "success")
    return redirect(url_for("main.document_edit", document_id=doc.id))


@bp.route("/documents/<int:document_id>/convert/<target_type>", methods=["POST"])
@login_required
@require_document_quota
def document_convert(document_id, target_type):
    target_type = _doc_type_or_404(target_type)
    src = db.session.get(Document, document_id)
    if not src:
        abort(404)
    doc = Document(
        doc_type=target_type,
        number=next_document_number(target_type),
        customer_id=src.customer_id,
        issue_date=date.today(),
        due_date=src.due_date,
        currency=src.currency,
        status="draft",
        payment_status="na" if target_type not in ("invoice", "receipt") else "unpaid",
        notes=src.notes,
        terms=src.terms,
        amount_in_words=src.amount_in_words,
        sales_person=src.sales_person,
        sales_person_id=src.sales_person_id,
    )
    # Set paper-trail links based on source type
    if src.doc_type == "quotation" and target_type == "invoice":
        doc.source_quotation_id = src.id
    elif src.doc_type == "quotation" and target_type == "delivery_note":
        doc.source_quotation_id = src.id
    elif src.doc_type == "invoice" and target_type == "delivery_note":
        doc.source_invoice_id = src.id
        doc.source_quotation_id = src.source_quotation_id
    elif src.doc_type == "quotation" and target_type == "receipt":
        doc.source_quotation_id = src.id
    elif src.doc_type == "invoice" and target_type == "receipt":
        doc.source_invoice_id = src.id
        doc.source_quotation_id = src.source_quotation_id

    _copy_lines(src, doc)
    doc.recompute_totals()
    if doc.doc_type in ("quotation", "invoice") and not doc.amount_in_words:
        doc.amount_in_words = amount_to_words(doc.total, doc.currency)
    db.session.add(doc)
    db.session.commit()
    flash(f"Converted to {doc.doc_type_label} {doc.number}.", "success")
    return redirect(url_for("main.document_view", document_id=doc.id))


# ---------- Payments ----------
@bp.route("/documents/<int:document_id>/payments", methods=["POST"])
@login_required
def payment_add(document_id):
    doc = db.session.get(Document, document_id)
    if not doc:
        abort(404)
    if doc.doc_type not in ("invoice", "receipt"):
        flash("Payments apply to invoices and receipts only.", "warning")
        return redirect(url_for("main.document_view", document_id=doc.id))
    amount = parse_decimal(request.form.get("amount"), "0")
    if amount <= 0:
        flash("Payment amount must be greater than zero.", "danger")
        return redirect(url_for("main.document_view", document_id=doc.id))
    p = Payment(
        document_id=doc.id,
        date=parse_date(request.form.get("date")) or date.today(),
        amount=amount,
        method=(request.form.get("method") or "").strip() or None,
        reference=(request.form.get("reference") or "").strip() or None,
        notes=(request.form.get("notes") or "").strip() or None,
    )
    db.session.add(p)
    db.session.flush()
    doc.recompute_payment_status()
    db.session.commit()
    flash("Payment recorded.", "success")
    return redirect(url_for("main.document_view", document_id=doc.id))


@bp.route("/documents/<int:document_id>/payments/<int:payment_id>/delete", methods=["POST"])
@login_required
def payment_delete(document_id, payment_id):
    doc = db.session.get(Document, document_id)
    if not doc:
        abort(404)
    p = db.session.get(Payment, payment_id)
    if not p or p.document_id != doc.id:
        abort(404)
    db.session.delete(p)
    db.session.flush()
    doc.recompute_payment_status()
    db.session.commit()
    flash("Payment removed.", "info")
    return redirect(url_for("main.document_view", document_id=doc.id))


# ---------- PDF ----------
@bp.route("/documents/<int:document_id>/pdf")
@login_required
def document_pdf(document_id):
    doc = db.session.get(Document, document_id)
    if not doc:
        abort(404)
    profile = get_or_create_profile()

    # Embed images as base64 for reliable WeasyPrint rendering.
    import base64, mimetypes
    def to_data_uri(path):
        if path and os.path.exists(path):
            mime = mimetypes.guess_type(path)[0] or "image/png"
            with open(path, "rb") as f:
                return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")
        return None

    header_image_data_uri = to_data_uri(upload_disk_path(profile.header_image_path))
    footer_image_data_uri = to_data_uri(upload_disk_path(profile.footer_image_path))

    html = render_template(
        "documents/pdf.html",
        doc=doc,
        profile=profile,
        header_image_data_uri=header_image_data_uri,
        footer_image_data_uri=footer_image_data_uri,
    )
    try:
        from weasyprint import HTML
        pdf_bytes = HTML(string=html, base_url=request.url_root).write_pdf()
    except Exception as e:
        current_app.logger.exception("PDF generation failed")
        flash(f"PDF generation failed: {e}. If hosting on Velixir, confirm WeasyPrint system dependencies are available (Cairo/Pango).", "danger")
        return redirect(url_for("main.document_view", document_id=doc.id))

    from io import BytesIO
    buf = BytesIO(pdf_bytes)
    buf.seek(0)
    filename = f"{doc.number}.pdf"
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=filename)


# ---------- Billing / plan ----------
@bp.route("/billing", methods=["GET", "POST"])
@login_required
def billing():
    limit = current_app.config.get("FREE_PLAN_DOC_LIMIT", 5)
    month_count = docs_created_this_month()
    if request.method == "POST":
        # Simple manual plan switch / license-key placeholder (no payment processor wired).
        # For a real hosted product, validate license server-side.
        plan = request.form.get("plan") or "free"
        key = (request.form.get("license_key") or "").strip()
        if plan == "free":
            current_user.plan = "free"
            db.session.commit()
            flash("Plan set to Free.", "info")
        elif plan in ("pro", "business"):
            # Accept any non-empty key as a placeholder; replace with real validation.
            if not key:
                flash("Enter a license key to activate a paid plan (placeholder validation).", "warning")
                return render_template("billing.html", month_count=month_count, limit=limit)
            current_user.plan = plan
            db.session.commit()
            flash(f"{plan.title()} plan activated.", "success")
        return redirect(url_for("main.billing"))
    return render_template("billing.html", month_count=month_count, limit=limit)


# ---------- Uploads (logo preview) ----------
@bp.route("/uploads/<path:filename>")
@login_required
def uploaded_file(filename):
    # Serve uploaded logos from the data/uploads dir.
    safe = os.path.basename(filename)
    path = os.path.join(current_app.config["UPLOAD_DIR"], safe)
    if not os.path.exists(path):
        abort(404)
    return send_file(path)


@bp.route("/favicon.ico")
@bp.route("/favicon")
def favicon():
    # Use the configured business logo as favicon when available.
    from .models import BusinessProfile
    profile = BusinessProfile.query.first()
    if not profile or not profile.logo_path:
        abort(404)
    safe = os.path.basename(profile.logo_path)
    path = os.path.join(current_app.config["UPLOAD_DIR"], safe)
    if not os.path.exists(path):
        abort(404)
    return send_file(path)
