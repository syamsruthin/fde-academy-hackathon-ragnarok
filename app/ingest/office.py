"""Word files (read as issued: tracked insertions dropped, tracked deletions kept) and Excel files
(formulas evaluated, hidden and very hidden sheets included and labelled)."""
from __future__ import annotations
import re, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .core import Chunk, Doc, clean_ws, strip_boilerplate
from .split import md_table

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _para_text(p, mode: str) -> str:
    """mode 'issued': the text as it stands without tracked changes (manual 2.4).
       mode 'proposed': the text if the tracked changes were accepted."""
    # ElementTree has no parent pointers, so collect the text nodes that sit inside insertions first
    ins_texts = {id(t) for ins in p.iter(W + "ins") for t in ins.iter(W + "t")}
    res = []
    for el in p.iter():
        if el.tag == W + "t":
            if mode == "issued" and id(el) in ins_texts:
                continue
            res.append(el.text or "")
        elif el.tag == W + "delText" and mode == "issued":
            res.append(el.text or "")
    return "".join(res)


def load_docx(doc: Doc, path: Path) -> Doc:
    root = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    body = root.find(W + "body")
    sections, heading, buf = [], "", []
    changes = []

    def flush():
        if buf:
            sections.append((heading, clean_ws("\n".join(buf))))

    for el in body:
        if el.tag == W + "p":
            style = el.find(f"{W}pPr/{W}pStyle")
            style = style.get(W + "val") if style is not None else ""
            issued, proposed = _para_text(el, "issued"), _para_text(el, "proposed")
            if issued != proposed:
                changes.append((heading, issued, proposed))
            if not issued.strip():
                continue
            if style in ("Heading1", "Heading2"):
                flush(); buf = []; heading = issued.strip()
            elif style == "Title":
                doc.title = issued.strip()
            else:
                buf.append(("- " if "List" in style else "") + issued.strip())
        elif el.tag == W + "tbl":
            rows = [["".join(t.text or "" for t in tc.iter(W + "t")) for tc in tr.iter(W + "tc")] for tr in el.iter(W + "tr")]
            buf.append(md_table(rows))
    flush()
    for h, text in sections:
        m = re.match(r"(\d+(?:\.\d+)?)[.\s]", h)
        loc = f"section {m.group(1)}" if m else (h or "preamble")
        doc.chunks.append(Chunk(text=strip_boilerplate(text), locator=loc, heading=h))
    for h, issued, proposed in changes:
        m = re.match(r"(\d+(?:\.\d+)?)[.\s]", h)
        loc = f"section {m.group(1)}" if m else h
        doc.chunks.append(Chunk(
            text=f"Tracked change (a proposal, not in force under manual 2.4) in {h}.\nAs issued: {issued.strip()}\nProposed: {proposed.strip()}",
            locator=f"{loc}, tracked change", heading=h, extra={"status": "proposed", "tracked_change": True}))
    doc.method = "Word XML; tracked insertions dropped, deletions kept (read as issued)"
    if changes:
        doc.notes.append(f"{len(changes)} tracked change(s) found; they are proposals and are indexed as status=proposed.")
    return doc


# ---------- Excel ----------
REF = re.compile(r"(?:(?P<sheet>[A-Za-z_][\w]*|'[^']+')!)?\$?(?P<col>[A-Z]{1,3})\$?(?P<row>\d+)")


def _col(c: str) -> int:
    n = 0
    for ch in c:
        n = n * 26 + ord(ch) - 64
    return n


def evaluate(wb, sheet, value, depth=0):
    """Evaluates simple arithmetic formulas (cell refs, + - * /, ROUND, SUM, MIN, MAX) so the values a person sees
    in Excel are what we index. A file saved without cached values still gives the right numbers."""
    if not (isinstance(value, str) and value.startswith("=")) or depth > 20:
        return value
    expr = value[1:]

    def sub(m):
        sh = (m.group("sheet") or sheet.title).strip("'")
        v = wb[sh].cell(row=int(m.group("row")), column=_col(m.group("col"))).value
        v = evaluate(wb, wb[sh], v, depth + 1)
        return repr(float(v)) if isinstance(v, (int, float)) else "0"

    expr = REF.sub(sub, expr)
    expr = expr.replace("^", "**")
    env = {"ROUND": lambda x, n=0: round(x + (1e-9 if x >= 0 else -1e-9), int(n)), "SUM": lambda *a: sum(a),
           "MIN": min, "MAX": max, "__builtins__": {}}
    try:
        r = eval(expr, env)  # expression contains only numbers, operators and the functions above
        return int(r) if float(r).is_integer() else r
    except Exception:
        return value


def load_xlsx(doc: Doc, path: Path, row_chunks: bool) -> Doc:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=False)
    n_formulas = 0
    for ws in wb.worksheets:
        rows = []
        for r in ws.iter_rows():
            vals = []
            for c in r:
                if isinstance(c.value, str) and c.value.startswith("="):
                    n_formulas += 1
                vals.append(evaluate(wb, ws, c.value))
            rows.append(vals)
        rows = [r for r in rows if any(v not in (None, "") for v in r)]
        if not rows:
            continue
        state = ws.sheet_state  # visible, hidden, veryHidden
        status = "superseded" if re.search(r"supersed|old|20\d\d_superseded", ws.title, re.I) else "in_force"
        extra = {"sheet": ws.title, "sheet_state": state, "status": status}
        title_row = None
        if len([v for v in rows[0] if v not in (None, "")]) == 1 and len(rows) > 2:
            title_row = str(rows[0][0]); rows = rows[1:]
        header = [str(h) for h in rows[0]]
        note = f"Sheet {ws.title} ({state})" + (f": {title_row}" if title_row else "")
        if row_chunks:
            for r in rows[1:]:
                pairs = "; ".join(f"{h}: {v}" for h, v in zip(header, r) if v not in (None, ""))
                key = str(r[0])
                doc.chunks.append(Chunk(text=f"{note}. {pairs}", locator=f"sheet {ws.title}, row {key}", heading=note, extra=dict(extra, row_key=key)))
        else:
            doc.chunks.append(Chunk(text=f"{note}\n\n{md_table(rows)}", locator=f"sheet {ws.title}", heading=note, extra=extra))
    doc.title = doc.title or path.stem.replace("_", " ")
    doc.method = "openpyxl, formulas evaluated" + (f" ({n_formulas} formulas)" if n_formulas else "") + ", hidden sheets included"
    hidden = [ws.title for ws in wb.worksheets if ws.sheet_state != "visible"]
    if hidden:
        doc.notes.append("Hidden sheets: " + ", ".join(f"{w.title} ({w.sheet_state})" for w in wb.worksheets if w.sheet_state != 'visible'))
    return doc
