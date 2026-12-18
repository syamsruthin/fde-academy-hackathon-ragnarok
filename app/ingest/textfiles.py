"""Markdown and CSV loaders, with encoding detection for files that are not UTF-8."""
from __future__ import annotations
import csv, io, re
from pathlib import Path

from .core import Chunk, Doc, clean_ws, strip_boilerplate


def read_text(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    from charset_normalizer import from_bytes
    best = from_bytes(raw).best()
    return str(best), best.encoding


def load_md(doc: Doc, path: Path, split_on: str) -> Doc:
    """split_on: 'h2' for one chunk per section, 'qa' for bold-question FAQ items, 'bullet' for bulletin items."""
    text, enc = read_text(path)
    text = strip_boilerplate(text)
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        doc.title = lines[0][2:].strip()
    body = "\n".join(lines[1:])
    body = re.sub(r"(?m)^\*Internal[^\n]*\*\s*$|^\*Customer website page[^\n]*\*\s*$|^\*Archived[^\n]*\*\s*$", "", body)
    if split_on == "h2":
        parts = re.split(r"(?m)^## ", body)
        for p in parts:
            p = p.strip()
            if not p:
                continue
            head, _, rest = p.partition("\n")
            doc.chunks.append(Chunk(text=clean_ws(f"{head}\n{rest}"), locator=head.strip(), heading=head.strip()))
    elif split_on == "qa":
        for q, a in re.findall(r"\*\*(.+?)\*\*\s*\n(.+?)(?=\n\s*\*\*|\Z)", body, re.S):
            doc.chunks.append(Chunk(text=clean_ws(f"Q: {q}\nA: {a}"), locator=f"question: {q.strip()}", heading=q.strip()))
    elif split_on == "bullet":
        items = [clean_ws(b) for b in re.split(r"(?m)^- ", body) if clean_ws(b)]
        for i, b in enumerate(items, 1):
            doc.chunks.append(Chunk(text=f"{doc.title}: {b}", locator=f"item {i}", heading=doc.title))
    if not doc.chunks and clean_ws(body):
        doc.chunks.append(Chunk(text=clean_ws(body), locator="whole document"))
    doc.method = f"markdown ({enc})"
    return doc


def load_csv(doc: Doc, path: Path, key_field: str | None = None) -> Doc:
    text, enc = read_text(path)
    sample = text[:4000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    for i, r in enumerate(rows, 1):
        key = (r.get(key_field) if key_field else None) or next(iter(r.values()), str(i))
        pairs = "; ".join(f"{k}: {v}" for k, v in r.items() if k and v not in (None, ""))
        doc.chunks.append(Chunk(text=pairs, locator=f"row {i} ({key})", extra={"row_key": key}))
    doc.method = f"csv ({enc}, delimiter {dialect.delimiter!r}, {len(rows)} rows)"
    if enc not in ("utf-8-sig", "utf-8"):
        doc.notes.append(f"Not UTF-8: decoded as {enc}.")
    return doc
