"""ReportLab Platypus PDF generation for documents.

Reproduces the layout of the former WeasyPrint template (documents/pdf.html)
using pure-Python ReportLab and bundled DejaVu Sans fonts (no system libraries).
"""

import os
from io import BytesIO
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily, stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

PAGE_W, PAGE_H = A4
MARGIN_X = 16 * mm
TOP_MARGIN = 20 * mm
BOTTOM_MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_X

# DejaVu Sans metrics (unitsPerEm = 2048) used by CSS line boxes in WeasyPrint.
_ASCENT = 1901.0 / 2048.0
_DESCENT = 483.0 / 2048.0

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
_fonts_ready = False


def _ensure_fonts():
    global _fonts_ready
    if _fonts_ready:
        return
    pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(FONT_DIR, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))
    registerFontFamily(
        "DejaVu",
        normal="DejaVu",
        bold="DejaVu-Bold",
        italic="DejaVu",
        boldItalic="DejaVu-Bold",
    )
    _fonts_ready = True


def _baseline_offset(size, leading):
    """Distance from a CSS line-box top to the text baseline."""
    half_leading = (leading - (_ASCENT + _DESCENT) * size) / 2.0
    return half_leading + _ASCENT * size


def _pre_line(value, default="-"):
    """CSS white-space: pre-line equivalent inside a Paragraph."""
    text = str(value) if value else default
    text = text.replace("\r\n", "\n").strip("\n")
    return escape(text).replace("\n", "<br/>")


def _trim_fmt(value, decimals):
    s = f"{value:.{decimals}f}"
    return s.rstrip("0").rstrip(".") or "0"


class _TrackedLine(Flowable):
    """Single-line text with CSS letter-spacing, baseline, underline and bottom border."""

    def __init__(
        self,
        text,
        font="DejaVu",
        size=7.5,
        color="#222222",
        align="left",
        char_space=0.0,
        underline=False,
        leading=None,
        pad_bottom=0.0,
        border_width=0.0,
        border_color=None,
        space_after=0.0,
    ):
        super().__init__()
        self.text = text
        self.font = font
        self.size = size
        self.color = colors.HexColor(color)
        self.align = align
        self.char_space = char_space
        self.underline = underline
        self.leading = leading if leading is not None else size * 1.4
        self.pad_bottom = pad_bottom
        self.border_width = border_width
        self.border_color = colors.HexColor(border_color) if border_color else None
        self.space_after = space_after
        self.spaceBefore = 0
        self.spaceAfter = 0

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        content_h = self.leading + self.pad_bottom + self.border_width
        self.height = content_h + self.space_after
        return availWidth, self.height

    def draw(self):
        c = self.canv
        c.saveState()
        lb_bottom = self.space_after + self.border_width + self.pad_bottom
        baseline_y = lb_bottom + self.leading - _baseline_offset(self.size, self.leading)

        tw = stringWidth(self.text, self.font, self.size) + self.char_space * max(0, len(self.text) - 1)
        if self.align == "center":
            x = (self.width - tw) / 2.0
        elif self.align == "right":
            x = self.width - tw
        else:
            x = 0.0

        t = c.beginText(x, baseline_y)
        t.setFont(self.font, self.size)
        t.setFillColor(self.color)
        if self.char_space:
            t.setCharSpace(self.char_space)
        t.textOut(self.text)
        c.drawText(t)

        if self.underline:
            uy = baseline_y - self.size * 0.14
            c.setStrokeColor(self.color)
            c.setLineWidth(max(0.5, self.size * 0.06))
            c.line(x, uy, x + tw, uy)

        if self.border_width and self.border_color:
            by = self.space_after + self.border_width / 2.0
            c.setStrokeColor(self.border_color)
            c.setLineWidth(self.border_width)
            c.line(0, by, self.width, by)
        c.restoreState()


class _NumberedCanvas(canvas.Canvas):
    """Two-pass canvas that stamps 'Page X of Y' on every page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def _draw_page_number(self, page_count):
        self.saveState()
        self.setFont("DejaVu", 7.5)
        self.setFillColor(colors.HexColor("#777777"))
        self.drawRightString(PAGE_W - MARGIN_X, 8 * mm, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def _status_badge(status):
    palette = {
        "paid": ("#d1f2df", "#166534"),
        "unpaid": ("#fde2e2", "#991b1b"),
        "partial": ("#fff3cd", "#92400e"),
    }
    bg, fg = palette.get(status, ("#eeeeee", "#222222"))
    text = (status or "").upper()
    badge_style = ParagraphStyle(
        f"badge_{status}",
        fontName="DejaVu",
        fontSize=7.5,
        leading=10.5,
        alignment=TA_CENTER,
        textColor=colors.HexColor(fg),
        spaceBefore=0,
        spaceAfter=0,
    )
    col_w = stringWidth(text, "DejaVu", 7.5) + 12.0  # 8px left/right padding
    tbl = Table([[Paragraph(escape(text), badge_style)]], colWidths=[col_w], cornerRadii=[7.5] * 4)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)),
        ("LEFTPADDING", (0, 0), (-1, -1), 6.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6.0),
        ("TOPPADDING", (0, 0), (-1, -1), 1.292),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.292),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    tbl.hAlign = "RIGHT"
    return tbl


def _image_size(path):
    with PILImage.open(path) as im:
        return im.size


def build_document_pdf(doc, profile, header_image_path=None, footer_image_path=None):
    """Render a Document to PDF bytes using ReportLab Platypus."""
    _ensure_fonts()

    tmpl = profile.document_template if profile.document_template in ("classic", "modern", "minimal") else "classic"
    modern = tmpl == "modern"
    minimal = tmpl == "minimal"
    accent = "#0f4c81" if modern else None

    def ps(name, **kw):
        base = dict(
            fontName="DejaVu",
            fontSize=9.0,
            leading=12.6,
            textColor=colors.HexColor("#222222"),
            spaceBefore=0,
            spaceAfter=0,
        )
        base.update(kw)
        return ParagraphStyle(name, **base)

    body_style = ps("body")
    muted_style = ps("muted", textColor=colors.HexColor("#666666"))
    small_muted_style = ps("small_muted", fontSize=7.5, leading=10.5, textColor=colors.HexColor("#666666"))
    cust_name_style = ps("cust_name", fontName="DejaVu-Bold", fontSize=9.75, leading=13.65)
    meta_label_style = ps("meta_label", textColor=colors.HexColor("#666666"))
    meta_val_style = ps("meta_val", alignment=TA_RIGHT)
    meta_val_bold_style = ps("meta_val_bold", fontName="DejaVu-Bold", alignment=TA_RIGHT)
    cell_muted_style = ps("cell_muted", textColor=colors.HexColor("#666666"))
    cell_right_style = ps("cell_right", alignment=TA_RIGHT)
    tot_label_style = ps("tot_label", textColor=colors.HexColor("#555555"))
    tot_val_style = ps("tot_val", alignment=TA_RIGHT)
    tot_label_bold_style = ps("tot_label_bold", fontName="DejaVu-Bold", textColor=colors.HexColor("#555555"))
    tot_val_bold_style = ps("tot_val_bold", fontName="DejaVu-Bold", alignment=TA_RIGHT)
    tot_grand_l_style = ps(
        "tot_grand_l",
        fontName="DejaVu-Bold",
        fontSize=10.5,
        leading=14.7,
        textColor=colors.HexColor(accent or "#222222"),
    )
    tot_grand_r_style = ps(
        "tot_grand_r",
        fontName="DejaVu-Bold",
        fontSize=10.5,
        leading=14.7,
        alignment=TA_RIGHT,
        textColor=colors.HexColor(accent or "#222222"),
    )
    foot_style = ps("foot", fontSize=7.5, leading=10.5, textColor=colors.HexColor("#777777"))

    header_path = header_image_path if header_image_path and os.path.exists(header_image_path) else None
    footer_path = footer_image_path if footer_image_path and os.path.exists(footer_image_path) else None

    story = [NextPageTemplate("later")]

    # Document title (h1.doc-title) and tax ID line (.doc-tax-id)
    h1_size = {"classic": 18.0, "modern": 21.0, "minimal": 16.5}[tmpl]
    h1_font = "DejaVu" if minimal else "DejaVu-Bold"
    h1_cs = 1.5 if minimal else 0.375
    story.append(_TrackedLine(
        doc.doc_type_label.upper(),
        font=h1_font,
        size=h1_size,
        color=accent or "#222222",
        align="center",
        char_space=h1_cs,
        underline=True,
        leading=h1_size * 1.4,
        space_after=3.0,  # margin-bottom: 4px
    ))
    story.append(_TrackedLine(
        f"Tax ID / VAT / PIN: {profile.tax_id or '-'}",
        font="DejaVu",
        size=7.5,
        color="#444444",
        align="center",
        underline=True,
        leading=10.5,
        space_after=13.5,  # margin-bottom: 18px
    ))

    # Left column: customer / recipient block
    if doc.doc_type in ("invoice", "receipt"):
        bill_label = "BILL TO"
    elif doc.doc_type == "delivery_note":
        bill_label = "DELIVER TO"
    else:
        bill_label = "PREPARED FOR"

    left_flow = [_TrackedLine(
        bill_label,
        size=7.5,
        color=accent or "#666666",
        char_space=0.6,
        leading=10.5,
        pad_bottom=0.0 if minimal else 3.0,
        border_width=0.0 if minimal else 0.75,
        border_color=accent or "#dddddd",
        space_after=4.5,
    )]
    c = doc.customer
    if c:
        left_flow.append(Paragraph(escape(c.name or ""), cust_name_style))
        left_flow.append(Spacer(1, 1.5))  # .customer-name margin-bottom: 2px
        if c.company:
            left_flow.append(Paragraph(escape(c.company), body_style))
        if c.address:
            left_flow.append(Paragraph(_pre_line(c.address, default=""), small_muted_style))
        if c.email:
            left_flow.append(Paragraph(escape(c.email), small_muted_style))
        if c.phone:
            left_flow.append(Paragraph(escape(c.phone), small_muted_style))
        if c.tax_id:
            left_flow.append(Paragraph("Tax ID: " + escape(c.tax_id), small_muted_style))
    else:
        left_flow.append(Paragraph("—", muted_style))

    # Right column: document meta table
    right_w = 0.44 * CONTENT_W
    meta_rows = [
        [Paragraph("Number", meta_label_style), Paragraph(escape(doc.number), meta_val_bold_style)],
        [Paragraph("Date", meta_label_style), Paragraph(doc.issue_date.strftime("%d %b %Y") if doc.issue_date else "", meta_val_style)],
    ]
    if doc.due_date:
        meta_rows.append([Paragraph("Due date", meta_label_style), Paragraph(doc.due_date.strftime("%d %b %Y"), meta_val_style)])
    meta_rows.append([Paragraph("Currency", meta_label_style), Paragraph(escape(doc.currency), meta_val_style)])
    if doc.doc_type in ("invoice", "receipt"):
        meta_rows.append([Paragraph("Payment", meta_label_style), _status_badge(doc.payment_status)])
    if doc.source_quotation:
        meta_rows.append([Paragraph("Quotation Ref", meta_label_style), Paragraph(escape(doc.source_quotation.number), meta_val_style)])
    if doc.source_invoice:
        meta_rows.append([Paragraph("Invoice Ref", meta_label_style), Paragraph(escape(doc.source_invoice.number), meta_val_style)])

    meta_tbl = Table(meta_rows, colWidths=[0.45 * right_w, 0.55 * right_w])
    meta_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
    ]))

    meta_outer = Table(
        [[left_flow, "", meta_tbl]],
        colWidths=[0.52 * CONTENT_W, CONTENT_W - 0.52 * CONTENT_W - right_w, right_w],
    )
    meta_outer.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(meta_outer)
    # .meta-row margin-bottom: 20px collapses with table.items margin-top: 10px -> max(15, 7.5)
    story.append(Spacer(1, 15.0))

    # Items table
    headers = ["#", "Description", "Qty", "Unit price", "Disc.", "Tax", "Amount"]
    widths_pct = [5, 39, 10, 16, 10, 8, 12]
    data = [[
        _TrackedLine(
            h.upper(),
            font="DejaVu-Bold",
            size=7.5,
            color="#ffffff" if modern else "#222222",
            char_space=0.3,
            leading=10.5,
        )
        for h in headers
    ]]
    for idx, line in enumerate(doc.lines, 1):
        disc = f"{_trim_fmt(line.discount_percent, 2)}%" if (line.discount_percent and line.discount_percent > 0) else "-"
        tax = f"{_trim_fmt(line.tax_rate, 2)}%" if (line.tax_enabled and line.tax_rate > 0) else "-"
        data.append([
            Paragraph(str(idx), cell_muted_style),
            Paragraph(escape(line.description or ""), body_style),
            Paragraph(_trim_fmt(line.quantity, 3), cell_right_style),
            Paragraph(f"{line.unit_price:,.2f}", cell_right_style),
            Paragraph(escape(disc), cell_right_style),
            Paragraph(escape(tax), cell_right_style),
            Paragraph(f"{line.line_total:,.2f}", cell_right_style),
        ])

    items_tbl = Table(
        data,
        colWidths=[p / 100.0 * CONTENT_W for p in widths_pct],
        repeatRows=1,
        splitByRow=1,
    )
    th_bg = accent or ("#ffffff" if minimal else "#f5f5f5")
    th_border_w = 1.5 if minimal else (0.0 if modern else 0.75)
    items_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(th_bg)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
        ("TOPPADDING", (0, 0), (-1, 0), 6.0),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6.0 + th_border_w),
        ("TOPPADDING", (0, 1), (-1, -1), 6.0),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 6.75),
    ]
    if minimal:
        items_style.append(("LINEBELOW", (0, 0), (-1, 0), 1.5, colors.HexColor("#222222")))
    elif not modern:
        items_style.append(("LINEBELOW", (0, 0), (-1, 0), 0.75, colors.HexColor("#bbbbbb")))
    items_style.append((
        "LINEBELOW",
        (0, 1),
        (-1, -1),
        0.75,
        colors.HexColor("#eeeeee" if minimal else "#e5e5e5"),
    ))
    items_tbl.setStyle(TableStyle(items_style))
    story.append(items_tbl)

    # Totals block (320px wide, right aligned)
    def tot_row(label, value, kind="normal"):
        if kind == "grand":
            return [Paragraph(escape(label), tot_grand_l_style), Paragraph(escape(value), tot_grand_r_style)]
        if kind == "bold":
            return [Paragraph(escape(label), tot_label_bold_style), Paragraph(escape(value), tot_val_bold_style)]
        return [Paragraph(escape(label), tot_label_style), Paragraph(escape(value), tot_val_style)]

    cur = doc.currency
    tot_rows = [tot_row("Subtotal", f"{cur} {doc.subtotal:,.2f}")]
    if doc.discount_total and doc.discount_total > 0:
        tot_rows.append(tot_row("Discount", f"- {cur} {doc.discount_total:,.2f}"))
    if doc.tax_total and doc.tax_total > 0:
        tot_rows.append(tot_row("Tax", f"{cur} {doc.tax_total:,.2f}"))
    grand_idx = len(tot_rows)
    tot_rows.append(tot_row("Total", f"{cur} {doc.total:,.2f}", "grand"))
    if doc.doc_type in ("invoice", "receipt"):
        tot_rows.append(tot_row("Amount paid", f"{cur} {doc.amount_paid:,.2f}"))
        tot_rows.append(tot_row("Balance due", f"{cur} {doc.balance_due:,.2f}", "bold"))

    grand_border_w = 0.75 if minimal else 1.5
    grand_border_color = accent or ("#222222" if minimal else "#333333")
    tot_tbl = Table(tot_rows, colWidths=[120.0, 120.0])
    tot_tbl.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.75),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.75),
        ("TOPPADDING", (0, grand_idx), (-1, grand_idx), 3.75 + grand_border_w),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEABOVE", (0, grand_idx), (-1, grand_idx), grand_border_w, colors.HexColor(grand_border_color)),
    ]))
    tot_tbl.hAlign = "RIGHT"
    story.append(KeepTogether([Spacer(1, 10.5), tot_tbl]))

    # Notes / pre-line blocks (.notes with page-break-inside: avoid)
    def add_notes(title, body_html, margin_top=21.0):
        title_style = ps(
            f"notes_title_{margin_top}",
            fontSize=7.5,
            leading=10.5,
            textColor=colors.HexColor("#666666"),
            spaceBefore=margin_top,
            spaceAfter=3.0,
        )
        story.append(KeepTogether([
            Paragraph(escape(title.upper()), title_style),
            Paragraph(body_html, body_style),
        ]))

    if doc.doc_type in ("quotation", "invoice"):
        add_notes("Amount in Words", _pre_line(doc.amount_in_words), margin_top=13.5)
        bank_fields = [
            ("Bank Name:", profile.bank_name),
            ("Bank Account Holder Name:", profile.bank_account_name),
            ("Bank Account Number:", profile.bank_account_number),
            ("SWIFT Code:", profile.bank_swift_code),
            ("Bank Branch:", profile.bank_branch),
            ("Bank Code:", profile.bank_code),
            ("Branch Code:", profile.bank_branch_code),
        ]
        bank_html = "<br/>".join(
            f"<b>{escape(label)}</b> {escape(str(val) if val else '-')}" for label, val in bank_fields
        )
        add_notes("Bank Details", bank_html, margin_top=10.5)
        add_notes("Name of Sales Person", _pre_line(doc.sales_person), margin_top=10.5)

    if doc.notes:
        add_notes("Notes", _pre_line(doc.notes))
    if doc.terms:
        add_notes("Terms & conditions", _pre_line(doc.terms))
    if doc.doc_type == "invoice":
        add_notes("Prepared by", _pre_line(doc.prepared_by), margin_top=13.5)

    # Footer image (in-flow, object-fit: contain within 100% width and max-height 90px)
    if footer_path:
        iw, ih = _image_size(footer_path)
        scale = min(CONTENT_W / float(iw), 67.5 / float(ih))
        img = Image(footer_path, width=iw * scale, height=ih * scale)
        img.hAlign = "CENTER"
        img.spaceBefore = 13.5
        img.spaceAfter = 0
        story.append(img)

    # Footer bar (.footer)
    foot_tbl = Table(
        [[Paragraph(escape(f"{doc.doc_type_label} {doc.number}"), foot_style), Paragraph("", foot_style)]],
        colWidths=[CONTENT_W / 2.0, CONTENT_W / 2.0],
    )
    foot_tbl.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.75, colors.HexColor(accent or "#dddddd")),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 7.875),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    foot_tbl.spaceBefore = 22.5
    foot_tbl.spaceAfter = 0
    story.append(foot_tbl)

    # Page templates: letterhead full-bleed at top of page 1 only; content pushed below it.
    header_h = 0.0
    if header_path:
        iw, ih = _image_size(header_path)
        header_h = (210 * mm) * ih / float(iw)
        first_frame_top = PAGE_H - header_h - 10.5  # 14px margin-bottom below header image
    else:
        first_frame_top = PAGE_H - TOP_MARGIN
    later_frame_top = PAGE_H - TOP_MARGIN

    def draw_first_page(canv, _doc):
        if header_path and header_h > 0:
            canv.drawImage(
                header_path,
                0,
                PAGE_H - header_h,
                width=210 * mm,
                height=header_h,
                mask="auto",
            )

    frame_first = Frame(
        MARGIN_X, BOTTOM_MARGIN, CONTENT_W, first_frame_top - BOTTOM_MARGIN,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="first_frame",
    )
    frame_later = Frame(
        MARGIN_X, BOTTOM_MARGIN, CONTENT_W, later_frame_top - BOTTOM_MARGIN,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="later_frame",
    )

    buf = BytesIO()
    pdf_doc = BaseDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title=str(doc.number),
        author=str(profile.name or ""),
    )
    pdf_doc.addPageTemplates([
        PageTemplate(id="first", frames=[frame_first], onPage=draw_first_page, autoNextPageTemplate="later"),
        PageTemplate(id="later", frames=[frame_later]),
    ])
    pdf_doc.build(story, canvasmaker=_NumberedCanvas)
    return buf.getvalue()
