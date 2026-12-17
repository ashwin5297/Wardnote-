"""Black out matched characters and rebuild a raster-only review copy."""
from collections import defaultdict
from pathlib import Path

import pymupdf as pdf

from .release import evaluate
from .scrubber import InputProblem


def redact_pdf(path, destination, scrubber):
    """Keep the public three-value API and apply the same release gate."""
    raw, review = reviewed_pdf(path, destination, lambda row: evaluate(row, scrubber))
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


def reviewed_pdf(path, destination, review_record):
    with pdf.open(path) as source, pdf.open() as clean:
        raw, positions = page_text(source)
        review = review_record({"text": raw})
        if review.blocked:
            raise InputProblem("Resolve privacy findings before PDF export.")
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
        for page in source:
            for rect in boxes[page.number]:
                if rect.is_empty or rect.is_infinite:
                    raise InputProblem("Invalid PDF redaction geometry.")
                page.add_redact_annot(rect, fill=(0, 0, 0))
            if boxes[page.number] and not page.apply_redactions():
                raise InputProblem("Unable to apply redactions.")
            # A fresh document never inherits attachments, metadata, older
            # incremental revisions, embedded fonts or hidden OCR text.
            out = clean.new_page(width=page.rect.width, height=page.rect.height)
            pix = page.get_pixmap(matrix=pdf.Matrix(2, 2), alpha=False, annots=False)
            out.insert_image(out.rect, pixmap=pix)
        clean.save(Path(destination), garbage=4, deflate=True)
    return raw, review
