"""Splits document text into clause-level chunks, keeping the clause id as the citation locator."""
from __future__ import annotations
import re
from .core import Chunk, clean_ws

# Clause ids used across LaneSure documents: A1, C4A, N2, S3, R4 (wordings, add-ons, guidelines, grievance policy)
CLAUSE_ID = re.compile(r"^\s*([A-Z]{1,2}\d{1,2}[A-Z]?)\s+([A-Z₹(\"'].*)$")
# Manual sections: 1.14, 7.3, 10.4
SECTION_ID = re.compile(r"^\s*(\d{1,2}\.\d{1,2})\s+([A-Z₹(\"'].*)$")
# Headings that open a new part, schedule, annexure or numbered chapter
HEADING = re.compile(
    r"^\s*(Part [A-Z]\.\s.*|Schedule [A-Z]\b.*|Annexure [A-Z]\b.*|Section [IVX]+\b.*|Section [A-Z]: .*|\d{1,2}\.\s+[A-Z][A-Za-z ,'&-]{2,50}|Situation [A-Z]\b.*|Exceptions?\b.*|Contents)$"
)


def split_clauses(text: str, mode: str, page_of_line=None) -> list[Chunk]:
    """mode 'clause' uses A1-style ids; mode 'section' uses 1.14-style ids. Text between ids becomes part of the
    previous chunk; text before the first id under a heading becomes a heading-level chunk."""
    rx = CLAUSE_ID if mode == "clause" else SECTION_ID
    chunks: list[Chunk] = []
    heading = ""
    cur_id, cur_lines, cur_page = None, [], None

    def flush():
        nonlocal cur_id, cur_lines, cur_page
        body = clean_ws("\n".join(l.strip() for l in cur_lines))
        if body:
            if cur_id:
                loc = ("clause " if mode == "clause" else "section ") + cur_id
            else:
                loc = heading or "preamble"
            chunks.append(Chunk(text=body, locator=loc, heading=heading, page=cur_page))
        cur_id, cur_lines, cur_page = None, [], None

    # Some PDFs put a clause id alone on its line and the text on the next ("F1" / "Notify ..."): join them first
    raw = text.splitlines()
    lines, j = [], 0
    while j < len(raw):
        if mode == "clause" and re.fullmatch(r"\s*[A-Z]{1,2}\d{1,2}[A-Z]?\s*", raw[j]) and j + 1 < len(raw) and raw[j + 1].strip():
            lines.append(raw[j].strip() + " " + raw[j + 1].strip()); lines.append(""); j += 2
            continue
        lines.append(raw[j]); j += 1
    for i, line in enumerate(lines):
        pg = page_of_line(min(i, len(raw) - 1)) if page_of_line else None
        line = line.rstrip()                 # pdfplumber layout mode pads lines to the page width
        h = HEADING.match(line)
        m = rx.match(line)
        if not m and re.match(r"^\s*[†‡*]\s+\S", line):
            # a footnote belongs to the chunk whose text carries its marker, not to whatever chunk is open
            mark = line.strip()[0]
            owner = next((c for c in reversed(chunks) if mark in c.text and "\n" + mark + " " not in c.text), None)
            if owner is not None and (not cur_lines or mark not in "\n".join(cur_lines)):
                owner.text = clean_ws(owner.text + "\n" + line.strip())
                continue
        if h and not m:
            flush()
            new = clean_ws(h.group(1))
            # keep the annexure as the parent of a worked situation, e.g. "Annexure B, Situation A"
            if new.startswith("Situation") and heading.startswith("Annexure"):
                parent = heading.split(",")[0].split(":")[0]
                new = f"{parent}, {new}"
            heading = new
            continue
        if m:
            flush()
            cur_id, cur_lines, cur_page = m.group(1), [m.group(2)], pg
            continue
        if line.strip():
            if cur_page is None:
                cur_page = pg
            cur_lines.append(line)
    flush()
    # a document that prints the same clauses twice (the other insurer's health wording) keeps one copy
    seen, out = set(), []
    for c in chunks:
        k = (c.locator, " ".join(c.text.split()))
        if k not in seen:
            seen.add(k); out.append(c)
    return out


def md_table(rows: list[list]) -> str:
    rows = [[clean_ws(str(c or "")).replace("\n", " ").replace("|", "\\|") for c in r] for r in rows if any(c not in (None, "") for c in r)]
    if not rows:
        return ""
    w = max(len(r) for r in rows)
    rows = [r + [""] * (w - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * w]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)
