"""PDF loaders: text PDFs (with tables), scanned PDFs (OCR the image, never trust a hidden text layer),
password-protected PDFs and damaged PDFs."""
from __future__ import annotations
import io, re, warnings
from pathlib import Path

from .core import Chunk, Doc, clean_ws, strip_boilerplate
from .split import split_clauses, md_table
from . import media

warnings.filterwarnings("ignore")


def _open_fitz(path: Path, password: str | None = None):
    import pymupdf
    d = pymupdf.open(path)
    if d.needs_pass:
        if not password or not d.authenticate(password):
            raise PermissionError("password needed")
    return d


def page_is_scan(page) -> bool:
    """A page is a scan when one image covers most of it. Its text layer (if any) may be a decoy or bad OCR."""
    area = page.rect.width * page.rect.height
    for im in page.get_images(full=True):
        for r in page.get_image_rects(im[0]):
            if r.width * r.height / area > 0.6:
                return True
    return False


def page_image_regions(page, min_share=0.05):
    area = page.rect.width * page.rect.height
    out = []
    for im in page.get_images(full=True):
        for r in page.get_image_rects(im[0]):
            if min_share < r.width * r.height / area <= 0.6:
                out.append(r)
    return out


def text_pdf_pages(path: Path, password: str | None = None) -> list[str]:
    """Text of each page, in reading order, with tables rendered as Markdown tables."""
    import pdfplumber
    pages = []
    with pdfplumber.open(path, password=password or "") as pdf:
        for p in pdf.pages:
            # a watermark's letters (e.g. the diagonal DRAFT on the v6 draft, ~105 pt) would otherwise mix into lines
            p = p.filter(lambda o: o.get("object_type") != "char" or (o.get("size") or 0) < 40)
            tables = sorted(p.find_tables(), key=lambda t: t.bbox[1])
            parts, top = [], 0
            for t in tables:
                x0, t_top, x1, t_bot = t.bbox
                if t_top > top + 1:
                    band = p.crop((0, top, p.width, t_top))
                    parts.append(band.extract_text(layout=True) or "")
                parts.append("\n" + md_table(t.extract()) + "\n")
                top = t_bot
            if top < p.height - 1:
                parts.append(p.crop((0, top, p.width, p.height)).extract_text(layout=True) or "")
            pages.append("\n".join(parts))
    return pages


def remove_running_lines(pages: list[str]) -> list[str]:
    """Drops header and footer lines that repeat on most pages."""
    if len(pages) < 2:
        return pages
    from collections import Counter
    cnt = Counter()
    for pg in pages:
        ls = [l.strip() for l in pg.splitlines() if l.strip()]
        # only the top and bottom lines of a page can be running headers or footers; a document that repeats its
        # body on two pages (the other insurer's health wording) must keep its clauses
        cnt.update(set(ls[:3] + ls[-3:]))
    rep = {l for l, c in cnt.items() if c >= max(2, int(len(pages) * 0.6)) and not l.startswith("|")}
    return ["\n".join(l for l in pg.splitlines() if l.strip() not in rep) for pg in pages]


ENDORSEMENT_ROW = re.compile(r"^\|\s*E-\s*(\d{2})\s*\|")


def annexure_rows_to_chunks(chunks: list[Chunk]) -> list[Chunk]:
    """Turns each row of an endorsement register table into its own chunk, with status and effective date."""
    out = []
    for c in chunks:
        lines = c.text.splitlines()
        rows = [l for l in lines if ENDORSEMENT_ROW.match(l)]
        tab = [l for l in lines if l.startswith("|")]
        if not rows and c.locator.startswith("Annexure") and len(tab) > 4 and len(c.text) > 1500:
            # a long table (Annexure A, documents by type of claim): one chunk per row, header repeated, so a
            # question about one claim type retrieves that row
            head = tab[:2]
            body = [l for l in tab[2:] if l.strip("|- ") and l.strip() != head[0].strip()]
            intro = clean_ws("\n".join(l for l in lines if not l.startswith("|")))
            if intro:
                out.append(Chunk(text=intro, locator=c.locator, heading=c.heading, page=c.page))
            groups: dict[str, list[str]] = {}
            for r in body:
                groups.setdefault(r.strip().strip("|").split("|")[0].strip(), []).append(r)
            for first, rs in groups.items():
                out.append(Chunk(text=clean_ws("\n".join(head + rs)), locator=f"{c.locator.split(':')[0]}, {first}"[:120],
                                 heading=c.locator, page=c.page))
            continue
        if not rows:
            out.append(c)
            continue
        keep = [l for l in lines if not ENDORSEMENT_ROW.match(l)]
        if clean_ws("\n".join(keep)):
            out.append(Chunk(text=clean_ws("\n".join(keep)), locator=c.locator, heading=c.heading, page=c.page))
        for r in rows:
            cells = [x.strip() for x in r.strip().strip("|").split("|")]
            eid = "E-" + ENDORSEMENT_ROW.match(r).group(1)
            amends, change, eff, status = (cells + [""] * 5)[1:5]
            st = status.lower()
            norm = "in_force" if st.startswith("approved") else "withdrawn" if "withdrawn" in st else "proposed" if "proposed" in st else st
            text = f"Endorsement {eid} (Annexure C register). Amends {amends}. Change: {change}. Effective: {eff}. Status: {status}."
            out.append(Chunk(text=text, locator=f"Annexure C, endorsement {eid}", heading=c.heading, page=c.page,
                             extra={"endorsement": eid, "amends": amends, "effective_from_text": eff,
                                    "status": norm, "status_text": status}))
    return out


def load_text_pdf(doc: Doc, path: Path, mode: str, password: str | None = None) -> Doc:
    pages = remove_running_lines([strip_boilerplate(p) for p in text_pdf_pages(path, password)])
    lines, page_idx = [], []
    for i, pg in enumerate(pages):
        for l in pg.splitlines():
            lines.append(l)
            page_idx.append(i + 1)
    if mode == "whole":
        doc.chunks = [Chunk(text=clean_ws("\n".join(l.strip() for l in lines)), locator="whole document", page=1)]
    else:
        doc.chunks = split_clauses("\n".join(lines), mode, page_of_line=lambda k: page_idx[k] if k < len(page_idx) else None)
    doc.chunks = annexure_rows_to_chunks(doc.chunks)
    doc.method = "pdf text layer + pdfplumber tables" + (" (decrypted)" if password else "")
    return doc


def load_pdf(doc: Doc, path: Path, mode: str, cache, digest: str, password_finder=None) -> Doc:
    # 1. Open, decrypting or noting damage
    password = None
    try:
        d = _open_fitz(path)
    except PermissionError:
        password = password_finder(path) if password_finder else None
        try:
            d = _open_fitz(path, password)
            doc.source_kind = "protected_pdf"
            doc.notes.append("Password-protected; opened with the password issued by the IT service desk (not shown).")
        except Exception:
            doc.readable, doc.source_kind, doc.method = False, "protected_pdf", "could not decrypt"
            doc.chunks = [Chunk(text="This protected file could not be opened.", locator="whole file", extra={"readable": False})]
            return doc
    except Exception as e:
        doc.readable, doc.source_kind, doc.method = False, "damaged_pdf", f"unreadable: {type(e).__name__}"
        doc.notes.append("The file is damaged and cannot be read. Manual 2.8: never infer what an unreadable document says.")
        doc.chunks = [Chunk(text="This document is damaged and could not be read. Its contents are unknown.",
                            locator="whole file", extra={"readable": False})]
        return doc

    # 2. Scanned pages are OCR'd from the image
    scan_pages = [i for i, pg in enumerate(d) if page_is_scan(pg)]
    if scan_pages and len(scan_pages) == len(d):
        doc.source_kind = "scan"
        hidden = clean_ws(" ".join(pg.get_text() for pg in d))
        res = media.read_scanned_pdf(path, d, cache, digest)
        doc.method, doc.readable = res["method"], res["readable"]
        if hidden and res["readable"]:
            doc.notes.append("The file carries a hidden text layer that differs from the image; the image was read instead.")
        if not res["readable"]:
            doc.notes.append("OCR confidence too low: treated as unreadable (manual 2.8).")
            doc.chunks = [Chunk(text="This scanned document is illegible and could not be read. Its contents are unknown.",
                                locator="whole file", extra={"readable": False, "ocr_confidence": res.get("confidence")})]
            return doc
        text = strip_boilerplate(res["text"])
        doc.chunks = split_clauses(text, mode) if mode != "whole" else [Chunk(text=clean_ws(text), locator="whole document")]
        return doc

    # 3. Text PDF, plus OCR of any embedded images (for example a rate table pasted as a picture)
    load_text_pdf(doc, path, mode, password)
    for i, pg in enumerate(d):
        regions = page_image_regions(pg)
        if regions:
            res = media.read_pdf_image_regions(path, pg, regions, cache, f"{digest}-p{i+1}")
            if res.get("text"):
                doc.chunks.append(Chunk(text=clean_ws(res["text"]), locator=f"table image on page {i+1}", page=i + 1,
                                        extra={"from_image": True, "method": res["method"]}))
                doc.method += f"; page {i+1} image read by {res['method']}"
    return doc
