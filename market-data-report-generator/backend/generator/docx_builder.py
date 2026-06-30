"""
Phase 5 — Professional Word Document Generator (unbranded).

Produces a polished, report-grade .docx (and, via pdf_builder, an identical PDF):

  Page 1  — COVER / TITLE PAGE   (report title, date, market metadata; no header/footer)
  Page 2  — CONTENTS             (bordered table: No. | Section | Page)
  Page 3+ — THE REPORT           (each screenshot under a section heading; 2 per page)

The document is built DYNAMICALLY from the user's selection: only the selected sections
appear in the Contents table and the body — there are no placeholders for unselected items.

Pagination is deterministic — exactly 2 sections per page (cover=1, contents=2, content
starts on page 3) — so the Contents table page numbers are exact in both Word and PDF.
Images are tagged 192 DPI by the processor, so width-in-inches renders at the right size.

No company branding (no logo, no footer text, no company name) appears anywhere.
"""
import os
from datetime import datetime

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from config.branding import (
    PRIMARY_RED_RGB, DARK_GRAY_RGB, HEADING_FONT, BODY_FONT,
    HEADING_SIZE, BODY_SIZE, FOOTER_SIZE, MARGIN_INCHES,
)
from config.settings import OUTPUT_DIR

A4_WIDTH_IN = 8.27
A4_HEIGHT_IN = 11.69
CONTENT_WIDTH_IN = A4_WIDTH_IN - 2 * MARGIN_INCHES  # ~6.27in

RED = RGBColor(*PRIMARY_RED_RGB)
GRAY = RGBColor(*DARK_GRAY_RGB)
BLACK = RGBColor(0, 0, 0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

SECTIONS_PER_PAGE = 2          # deterministic layout → accurate Contents page numbers
FIRST_CONTENT_PAGE = 3         # page 1 = cover, page 2 = contents
# Cap each image so that ANY two sections (heading + image + spacing) always fit on one A4
# page. A tall pair (e.g. an option-chain + the long-options chain) at 3.9in overflowed and
# spilled a blank page; 3.4in keeps every pair within the printable area (no stray blank pages).
IMAGE_MAX_HEIGHT_IN = 3.4


class DocxBuilder:
    """Assembles a professional, branded market-data Word report."""

    # (shot_id, section_title) — order/wording matches the reference PDF.
    LAYOUT = [
        ("nifty_daily",        "Nifty : Daily Chart"),
        ("nifty_15min",        "Nifty Chart ( 15 min )"),
        ("nifty_5min",         "Nifty Chart ( 5 min )"),
        ("banknifty_daily",    "Bank Nifty Chart ( Daily )"),
        ("banknifty_15min",    "Bank Nifty Chart ( 15 min )"),
        ("nse_market_breadth", "NSE Market Breadth"),
        ("nifty_option_chain", "Nifty Monthly Expiry : 30th June"),
        ("nifty_option_leaps", "Nifty Long Options : Expiry 29th Dec 2026"),
        ("nifty_futures",      "Nifty Future Data"),
        ("fii_dii",            "FII / DII Data"),
        ("nifty_pcr",          "Nifty PCR (Put-Call Ratio)"),
        ("india_vix",          "India VIX and US Market Data"),
        ("bitcoin",            "Bitcoin"),
        ("usd_inr",            "USD / INR"),
        ("dxy",                "US Dollar Index (DXY)"),
        ("brent_oil",          "Brent Oil"),
        ("gold_silver",        "Gold and Silver"),
        ("us_bond_yield",      "US Bond Yield (10Y)"),
        ("india_bond_yield",   "India Bond Yield (10Y)"),
    ]

    def __init__(self, output_dir: str = None):
        self.output_dir = output_dir or OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)
        self.doc = Document()

    # ------------------------------------------------------------------ #
    #  Low-level XML helpers                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _shade(cell, hex_color):
        """Fill a table cell with a solid background color."""
        tcPr = cell._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), hex_color)
        tcPr.append(shd)

    @staticmethod
    def _set_cell_borders(cell, color="DDDDDD", size="4"):
        tcPr = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for edge in ("top", "left", "bottom", "right"):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), size)
            e.set(qn("w:space"), "0")
            e.set(qn("w:color"), color)
            borders.append(e)
        tcPr.append(borders)

    def _para_border(self, paragraph, edge="bottom", color="ED2939", size="18"):
        pPr = paragraph._p.get_or_add_pPr()
        pBdr = OxmlElement("w:pBdr")
        b = OxmlElement(f"w:{edge}")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), size)
        b.set(qn("w:space"), "6")
        b.set(qn("w:color"), color)
        pBdr.append(b)
        pPr.append(pBdr)

    def _page_number_field(self, paragraph):
        run = paragraph.add_run()
        f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
        it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = "PAGE"
        f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "end")
        run._r.append(f1); run._r.append(it); run._r.append(f2)
        return run

    # ------------------------------------------------------------------ #
    #  Page / section setup                                              #
    # ------------------------------------------------------------------ #

    def _setup_page(self):
        sec = self.doc.sections[0]
        sec.page_width = Inches(A4_WIDTH_IN)
        sec.page_height = Inches(A4_HEIGHT_IN)
        sec.top_margin = Inches(MARGIN_INCHES)
        sec.bottom_margin = Inches(MARGIN_INCHES)
        sec.left_margin = Inches(MARGIN_INCHES)
        sec.right_margin = Inches(MARGIN_INCHES)
        # Cover page gets no running header/footer.
        sec.different_first_page_header_footer = True

    def _build_running_header(self, title_text: str):
        # Unbranded running header: just the report title on the right + a red rule.
        sec = self.doc.sections[0]
        header = sec.header
        header.is_linked_to_previous = False
        hp = header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        rr = hp.add_run(title_text)
        rr.bold = True; rr.font.size = Pt(10); rr.font.color.rgb = GRAY; rr.font.name = HEADING_FONT
        line = header.add_paragraph()
        self._para_border(line, "bottom", "ED2939", "18")

    def _build_running_footer(self):
        # Unbranded running footer: a red rule + page number only (no company text).
        sec = self.doc.sections[0]
        footer = sec.footer
        footer.is_linked_to_previous = False
        line = footer.paragraphs[0]
        self._para_border(line, "bottom", "ED2939", "12")
        rp = footer.add_paragraph(); rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pr = rp.add_run("Page "); pr.font.size = Pt(FOOTER_SIZE); pr.font.color.rgb = GRAY
        self._page_number_field(rp)

    # ------------------------------------------------------------------ #
    #  Page 1 — Cover                                                    #
    # ------------------------------------------------------------------ #

    def _spacer(self, pts):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        r = p.add_run("")
        r.font.size = Pt(pts)
        return p

    def _build_cover(self, report_dt, market_status):
        # An unbranded cover. Spacers are kept modest so the whole cover fits on ONE A4 page
        # (the previous oversized spacing overflowed onto a blank second page and pushed the
        # Contents off page 2, which is what produced the stray empty pages).
        # Top red rule
        top = self.doc.add_paragraph()
        self._para_border(top, "bottom", "ED2939", "36")

        self._spacer(110)

        # Main title
        title_p = self.doc.add_paragraph(); title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        tr = title_p.add_run("Market Data Report")
        tr.bold = True; tr.font.size = Pt(40); tr.font.color.rgb = BLACK; tr.font.name = HEADING_FONT

        # Subtitle
        sub_p = self.doc.add_paragraph(); sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sr = sub_p.add_run("Day-End Market Summary")
        sr.font.size = Pt(16); sr.font.color.rgb = RED; sr.font.name = HEADING_FONT
        sr.bold = True

        self._spacer(10)
        # Thin centered divider
        div = self.doc.add_paragraph(); div.alignment = WD_ALIGN_PARAGRAPH.CENTER
        dr = div.add_run("—" * 12); dr.font.color.rgb = RED; dr.font.size = Pt(12)

        self._spacer(30)

        # Metadata block (centered, label : value)
        for label, value in [
            ("Date", report_dt.strftime("%d %B %Y")),
            ("Time", report_dt.strftime("%I:%M %p IST")),
            ("Market Status", market_status),
        ]:
            p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            a = p.add_run(f"{label}   "); a.bold = True; a.font.size = Pt(13); a.font.color.rgb = GRAY
            b = p.add_run(value); b.font.size = Pt(13); b.font.color.rgb = BLACK

        self._spacer(90)

        # Generation timestamp (no company name)
        gen = self.doc.add_paragraph(); gen.alignment = WD_ALIGN_PARAGRAPH.CENTER
        gr = gen.add_run(f"Generated {report_dt.strftime('%d %b %Y, %I:%M %p IST')}")
        gr.font.size = Pt(9); gr.font.color.rgb = GRAY; gr.italic = True

        # Bottom red rule
        self._spacer(10)
        bot = self.doc.add_paragraph()
        self._para_border(bot, "bottom", "ED2939", "36")

        self.doc.add_page_break()

    # ------------------------------------------------------------------ #
    #  Page 2 — Contents (tabular)                                       #
    # ------------------------------------------------------------------ #

    def _build_contents(self, layout, page_for_index):
        h = self.doc.add_paragraph()
        hr = h.add_run("Contents")
        hr.bold = True; hr.font.size = Pt(24); hr.font.color.rgb = BLACK; hr.font.name = HEADING_FONT
        self._para_border(h, "bottom", "ED2939", "18")
        self._spacer(8)

        table = self.doc.add_table(rows=1, cols=3)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.allow_autofit = False
        widths = [Inches(0.7), Inches(4.6), Inches(0.97)]

        # Header row
        hdr = table.rows[0].cells
        for cell, text, align in (
            (hdr[0], "No.", WD_ALIGN_PARAGRAPH.CENTER),
            (hdr[1], "Section", WD_ALIGN_PARAGRAPH.LEFT),
            (hdr[2], "Page", WD_ALIGN_PARAGRAPH.CENTER),
        ):
            self._shade(cell, "ED2939")
            self._set_cell_borders(cell, "ED2939", "4")
            p = cell.paragraphs[0]; p.alignment = align
            r = p.add_run(text); r.bold = True; r.font.size = Pt(11)
            r.font.color.rgb = WHITE; r.font.name = HEADING_FONT

        # Data rows — only the selected sections.
        for i, (shot_id, title) in enumerate(layout):
            row = table.add_row().cells
            page_no = page_for_index(i)
            shade = "FFFFFF" if i % 2 == 0 else "F6F6F8"
            for cell, text, align, bold in (
                (row[0], str(i + 1), WD_ALIGN_PARAGRAPH.CENTER, False),
                (row[1], title, WD_ALIGN_PARAGRAPH.LEFT, False),
                (row[2], str(page_no), WD_ALIGN_PARAGRAPH.CENTER, True),
            ):
                self._shade(cell, shade)
                self._set_cell_borders(cell, "E2E2E6", "4")
                p = cell.paragraphs[0]; p.alignment = align
                r = p.add_run(text); r.font.size = Pt(10.5)
                r.font.color.rgb = BLACK if align != WD_ALIGN_PARAGRAPH.CENTER else GRAY
                if bold:
                    r.bold = True; r.font.color.rgb = RED

        # Set column widths on every cell (Word honors per-cell width reliably)
        for r in table.rows:
            for ci, w in enumerate(widths):
                r.cells[ci].width = w

        self.doc.add_page_break()

    # ------------------------------------------------------------------ #
    #  Page 3+ — Report sections                                         #
    # ------------------------------------------------------------------ #

    def _add_section(self, index, shot_id, title, image_path):
        # Page break before each new page's first section (every SECTIONS_PER_PAGE).
        if index > 0 and index % SECTIONS_PER_PAGE == 0:
            self.doc.add_page_break()

        tp = self.doc.add_paragraph()
        tr = tp.add_run(title)
        tr.bold = True; tr.font.size = Pt(HEADING_SIZE)
        tr.font.color.rgb = BLACK; tr.font.name = HEADING_FONT
        # thin red underline accent under each section title
        self._para_border(tp, "bottom", "ED2939", "6")
        tp.paragraph_format.space_after = Pt(6)

        ip = self.doc.add_paragraph(); ip.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if image_path and os.path.exists(image_path):
            from PIL import Image
            with Image.open(image_path) as im:
                w_px, h_px = im.size
            aspect = (h_px / w_px) if w_px else 0.6
            tw = CONTENT_WIDTH_IN
            th = tw * aspect
            if th > IMAGE_MAX_HEIGHT_IN:
                th = IMAGE_MAX_HEIGHT_IN
                tw = th / aspect
            ip.add_run().add_picture(image_path, width=Inches(tw))
        else:
            ph = ip.add_run(f"[ {title} — capture unavailable ]")
            ph.italic = True; ph.font.color.rgb = RED; ph.font.size = Pt(BODY_SIZE)
        sp = self.doc.add_paragraph(); sp.paragraph_format.space_after = Pt(10)

    # ------------------------------------------------------------------ #
    #  Update-fields-on-open (so Word refreshes PAGE fields for the PDF) #
    # ------------------------------------------------------------------ #

    def _set_update_fields_on_open(self):
        settings = self.doc.settings.element
        upd = OxmlElement("w:updateFields")
        upd.set(qn("w:val"), "true")
        settings.append(upd)

    # ------------------------------------------------------------------ #
    #  Public build                                                      #
    # ------------------------------------------------------------------ #

    def build(self, image_map: dict, selected_ids: list = None,
              report_dt: datetime = None, market_status: str = "Closed",
              filename: str = None) -> str:
        report_dt = report_dt or datetime.now()
        title_text = f"Market Data — {report_dt.strftime('%d %B %Y')}"

        # Build the layout DYNAMICALLY: keep only the sections the user selected, in the
        # canonical LAYOUT order. If selected_ids is None, include everything (legacy/all).
        if selected_ids is None:
            layout = list(self.LAYOUT)
        else:
            sel = set(selected_ids)
            layout = [(sid, title) for sid, title in self.LAYOUT if sid in sel]
        if not layout:
            # Nothing selected resolved to a known section — fall back to the full layout
            # rather than emitting an empty report.
            layout = list(self.LAYOUT)

        self._setup_page()
        self._build_running_header(title_text)
        self._build_running_footer()

        # Deterministic page number for section i (cover=1, contents=2, content from 3).
        def page_for_index(i):
            return FIRST_CONTENT_PAGE + (i // SECTIONS_PER_PAGE)

        # Page 1 — cover
        self._build_cover(report_dt, market_status)
        # Page 2 — contents (only the selected sections)
        self._build_contents(layout, page_for_index)
        # Page 3+ — sections (only the selected sections)
        for i, (shot_id, title) in enumerate(layout):
            self._add_section(i, shot_id, title, image_map.get(shot_id))

        self._set_update_fields_on_open()

        if not filename:
            filename = f"Market_Data_{report_dt.strftime('%Y-%m-%d')}.docx"
        out_path = os.path.join(self.output_dir, filename)
        self.doc.save(out_path)
        print(f"[OK] Word document saved -> {out_path}")
        return out_path


def _test():
    from processor.crop import PROCESSED_DIR
    image_map = {}
    for shot_id, _ in DocxBuilder.LAYOUT:
        p = os.path.join(PROCESSED_DIR, f"{shot_id}.png")
        image_map[shot_id] = p if os.path.exists(p) else None
    DocxBuilder().build(image_map, market_status="Closed")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _test()
