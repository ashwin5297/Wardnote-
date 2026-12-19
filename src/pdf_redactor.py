"""Private, unreviewed blackout previews. There is no PDF release operation."""
from collections import defaultdict
from pathlib import Path

import pymupdf as pdf

from .release import evaluate
from .scrubber import InputProblem

NOTICE = "UNREVIEWED - DO NOT RELEASE"
NOTICE_HEIGHT = 48


def _notice():
    """Rasterize our own warning separately, never over source glyphs."""
    with pdf.open() as banner:
        page = banner.new_page(width=360, height=NOTICE_HEIGHT)
        page.draw_rect(page.rect, color=None, fill=(.55, .06, .10))
        page.insert_text((12, 20), NOTICE, fontsize=15, fontname="hebo", color=(1, 1, 1))
        page.insert_text((12, 37), "Text edits and approvals do not apply to this PDF.",
                         fontsize=11, color=(1, 1, 1))
        return page.get_pixmap(matrix=pdf.Matrix(2, 2), alpha=False)


def redact_pdf(path, destination, scrubber):
    """Write a private preview only. Return source, proposed text and detections."""
    raw, review = write_preview(path, destination, lambda row: evaluate(row, scrubber))
    return raw, review.clean, review.hits


def page_text(source):
    if source.needs_pass or not source.is_pdf or not 1 <= len(source) <= 250:
        raise InputProblem("Expected an unencrypted text PDF.")
    text, positions = [], []
    for page in source:
        if (any(op != "fill-text" for op, *_ in page.get_bboxlog())
                or page.first_annot or page.first_widget or page.get_links()):
            raise InputProblem("PDF blackout supports plain text pages only.")
        if page.rect.get_area() * 4 > 25_000_000:
            raise InputProblem("PDF page too large to render locally.")
        start = len(text)
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    for char in span["chars"]:
                        text.append(char["c"])
                        positions.extend([(page.number, char["bbox"])] * len(char["c"]))
                text.append("\n")
                positions.append(None)
        if not "".join(text[start:]).strip():
            raise InputProblem("Empty or scanned PDF page.")
    raw = "".join(text)
    return raw, positions


def source_text(path):
    with pdf.open(path) as source:
        return page_text(source)[0]


def write_preview(path, destination, review_record):
    with pdf.open(path) as source, pdf.open() as clean:
        raw, positions = page_text(source)
        review = review_record({"text": raw})
        if review.blocked:
            raise InputProblem("Resolve privacy findings before creating a private PDF preview.")
        boxes = defaultdict(list)
        for hit in review.hits:
            # Map actual character offsets first, including line breaks and
            # duplicate strings. Supplement with overlapping search results.
            groups = defaultdict(list)
            for point in positions[hit.start:hit.end]:
                if point:
                    page_no, bbox = point
                    groups[page_no].append(pdf.Rect(bbox))
            if not groups:
                raise InputProblem("Missing PDF redaction geometry.")
            for page_no, rects in groups.items():
                boxes[page_no].extend(rects)
                # A chart number may also occur in a confirmed clinical dose.
                # Only supplement the matched occurrence's glyphs.
                boxes[page_no].extend(rect for rect in source[page_no].search_for(raw[hit.start:hit.end])
                                      if any(rect.intersects(glyph) for glyph in rects))
        notice = _notice()
        for page in source:
            for rect in boxes[page.number]:
                if rect.is_empty or rect.is_infinite:
                    raise InputProblem("Invalid PDF redaction geometry.")
                page.add_redact_annot(rect, fill=(0, 0, 0))
            if boxes[page.number] and not page.apply_redactions():
                raise InputProblem("Unable to apply redactions.")
            # A fresh document never inherits attachments, metadata, older
            # incremental revisions, embedded fonts or hidden OCR text.
            # Extend the paper so even a full-bleed page retains all clinical
            # pixels and the same coordinates. Bake the warning into every page.
            width = max(360, page.rect.width)
            out = clean.new_page(width=width, height=page.rect.height + NOTICE_HEIGHT)
            pix = page.get_pixmap(matrix=pdf.Matrix(2, 2), alpha=False, annots=False)
            out.insert_image(page.rect, pixmap=pix)
            out.insert_image(pdf.Rect(0, page.rect.height, 360, out.rect.height), pixmap=notice)
        clean.set_metadata({"title": NOTICE, "subject": "Private preview only. Text approval excludes this PDF."})
        clean.save(Path(destination), garbage=4, deflate=True)
    return raw, review
