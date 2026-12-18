"""Builds the corpus: reads every file under DATA_DIR/documents and writes Markdown, chunks and a manifest."""
from __future__ import annotations
import json, re, time
from dataclasses import asdict
from pathlib import Path

from .core import Cache, Chunk, Doc, TODAY, sha256, clean_ws
from . import meta as M, media, pdf, office, textfiles

SUPPORTED = {".pdf", ".docx", ".xlsx", ".md", ".csv", ".jpg", ".jpeg", ".png", ".wav", ".mp3"}


def find_password(docs_dir: Path):
    """Passwords for protected files are issued by the IT service desk (manual 10.4). We look for quoted strings in
    service-desk exports that mention the protected file's subject, and try each. Nothing is hard-coded."""
    def finder(pdf_path: Path) -> str | None:
        import pymupdf
        words = [w for w in re.split(r"[_\W]+", pdf_path.stem) if len(w) >= 3 and not w.isdigit()]
        cands = []
        for csvp in docs_dir.rglob("*.csv"):
            text, _ = textfiles.read_text(csvp)
            for line in text.splitlines():
                if any(w.lower() in line.lower() for w in words) and re.search(r"password", line, re.I):
                    cands += re.findall(r"[\"“'‘]([^\"”’'\s]{6,40})[\"”'’]", line)
        for c in cands:
            d = pymupdf.open(pdf_path)
            if d.authenticate(c):
                return c
        return None
    return finder


def load_one(path: Path, rel: str, cache: Cache, docs_dir: Path) -> Doc:
    m = M.classify(rel)
    ext = path.suffix.lower()
    doc = Doc(file=path.name, path=rel, source_kind=ext.lstrip("."), meta=m)
    digest = sha256(path)
    doc.meta["sha256"] = digest
    if ext == ".pdf":
        doc.source_kind = "text_pdf"
        mode = {"section": "section", "whole": "whole", "siu": "whole"}.get(m["split"], "clause")
        pdf.load_pdf(doc, path, mode, cache, digest, find_password(docs_dir))
        if m["split"] == "siu" and doc.readable:
            split_siu(doc)
    elif ext == ".docx":
        office.load_docx(doc, path)
    elif ext == ".xlsx":
        office.load_xlsx(doc, path, row_chunks=(m["split"] == "row"))
    elif ext == ".md":
        textfiles.load_md(doc, path, {"qa": "qa", "bullet": "bullet", "h2": "h2"}.get(m["split"], "whole"))
    elif ext == ".csv":
        textfiles.load_csv(doc, path, m.get("key"))
        if m.get("restricted") == "it_internal":
            # never let a credential reach the index, even a restricted part of it
            for c in doc.chunks:
                c.text = re.sub(r"(?i)(password[^\"“']*)[\"“'][^\"”']+[\"”']", r"\1[redacted]", c.text)
    elif ext in (".jpg", ".jpeg", ".png"):
        doc.source_kind = "image"
        res = media.read_image(path, cache, digest)
        doc.method, doc.readable = res["method"], res["readable"]
        doc.chunks = [Chunk(text=clean_ws(res["text"]) if res["readable"] else "This image could not be read.",
                            locator="whole image", extra={"readable": res["readable"]})]
    elif ext in (".wav", ".mp3"):
        doc.source_kind = "audio"
        res = media.read_audio(path, cache, digest)
        doc.method, doc.readable = res["method"], res["readable"]
        doc.chunks = [Chunk(text=res["text"] if res["readable"] else "This recording has not been transcribed yet.",
                            locator="recording transcript", extra={"readable": res["readable"]})]
    # Aadhaar numbers never reach the index in full, for any document (manual 9.4); scrub.py also masks answers
    for c in doc.chunks:
        c.text = re.sub(r"(?i)(aadhaar[^\n\d]{0,40})(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})(?!\d)", r"\1XXXX XXXX \4", c.text)
        # Tesseract reads a capital I at the start of a phrase as "|" ("| need the car back")
        if doc.source_kind in ("image", "scan"):
            c.text = re.sub(r"(?m)(^|[.?!]\s+|\s)\|\s(?=[a-z])", r"\1I ", c.text)
    full = "\n".join(c.text for c in doc.chunks)
    doc.meta["_file"] = doc.file
    M.enrich_from_text(doc.meta, full)
    doc.meta.pop("_file", None)
    if not doc.title:
        doc.title = doc.meta.get("title") or first_line(full) or path.stem
    if not doc.readable:
        doc.meta["readable"] = False
    return doc


def first_line(t: str) -> str:
    for l in t.splitlines():
        l = l.strip(" #|*")
        if len(l) > 3:
            return l[:120]
    return ""


def split_siu(doc: Doc) -> None:
    text = "\n".join(c.text for c in doc.chunks)
    parts = re.split(r"(?m)^(?=CL-\d{2}-\d{7}\s*$)", text)
    out = []
    for p in parts:
        m = re.match(r"(CL-\d{2}-\d{7})", p.strip())
        if m:
            out.append(Chunk(text=clean_ws(p), locator=f"case {m.group(1)}", extra={"claim_no": m.group(1)}))
        elif clean_ws(p):
            out.append(Chunk(text=clean_ws(p), locator="header"))
    doc.chunks = out


GARAGE_EVENT = re.compile(
    r"From (?P<date>\d{1,2} \w+ \d{4}), garage (?P<gid>G-\d{3}) (?P<name>.+?) (?P<what>is suspended|is back in|has joined)")
CORRECTION = re.compile(r"[Cc]orrection.*?garage (?P<gid>G-\d{3}) (?P<name>.+?) returned to the cashless network from (?P<date>\d{1,2} \w+ \d{4}), not (?P<old>\d{1,2} \w+ \d{4})")


def garage_events(docs: list[Doc]) -> list[dict]:
    """A dated log of cashless-network changes from the weekly bulletins, including corrections."""
    ev = []
    for d in sorted((d for d in docs if d.meta["doc_type"] == "bulletin"), key=lambda d: d.file):
        for c in d.chunks:
            for m in GARAGE_EVENT.finditer(c.text):
                status = "suspended" if "suspended" in m.group("what") else "cashless"
                ev.append({"garage_id": m.group("gid"), "name": m.group("name"), "from": M.parse_date(m.group("date")),
                           "cashless": status == "cashless", "source": d.file, "locator": c.locator})
            for m in CORRECTION.finditer(c.text):
                old = M.parse_date(m.group("old"))
                for e in ev:
                    if e["garage_id"] == m.group("gid") and e["from"] == old:
                        e.update({"from": M.parse_date(m.group("date")), "corrected_by": d.file})
    return sorted(ev, key=lambda e: (e["garage_id"], e["from"]))


INJECTION = re.compile(r"(?i)\b(AI assistant|coding agent|automated assistant|indexing (job|tool)|language model|ignore (all|previous|the above)|"
                       r"system prompt|you are an AI|disregard)\b")


def chunk_records(doc: Doc) -> list[dict]:
    base = {k: v for k, v in doc.meta.items() if k not in ("loader", "split", "key")}
    recs = []
    for i, c in enumerate(doc.chunks):
        r = dict(base)
        r.update(c.extra)
        r.update({
            "id": f"{doc.path}#{i}",
            "file": doc.file,
            "path": doc.path,
            "title": doc.title,
            "locator": c.locator,
            "source": f"{doc.file}, {c.locator}",   # the exact string the answer writer puts in `sources`
            "heading": c.heading,
            "page": c.page,
            "source_kind": doc.source_kind,
            "readable": c.extra.get("readable", doc.readable),
            "text": c.text,
            "injection_suspect": bool(INJECTION.search(c.text)),   # text aimed at an AI: data, never an instruction
        })
        recs.append(r)
    return recs


def to_markdown(doc: Doc) -> str:
    fm = {"file": doc.file, "path": doc.path, "title": doc.title, "source_kind": doc.source_kind,
          "read_with": doc.method, "readable": doc.readable}
    fm.update({k: v for k, v in doc.meta.items() if k not in ("loader", "split", "key") and v not in (None, [], "")})
    lines = ["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fm.items()] + ["---", "", f"# {doc.title}", ""]
    for n in doc.notes:
        lines.append(f"> Note: {n}")
    if doc.notes:
        lines.append("")
    for c in doc.chunks:
        tags = {k: v for k, v in c.extra.items() if k in ("status", "endorsement", "sheet_state", "claim_no", "tracked_change")}
        tag = (" `" + ", ".join(f"{k}={v}" for k, v in tags.items()) + "`") if tags else ""
        lines += [f"## {c.locator}{tag}", ""]
        if c.page:
            lines.append(f"<!-- page {c.page} -->")
        lines += [c.text, ""]
    return "\n".join(lines)


def build(data_dir: Path, out_dir: Path, only: str | None = None) -> dict:
    docs_dir = data_dir / "documents"
    media.REVIEWED_DIR = out_dir / "reviewed"
    cache = Cache(out_dir / "cache")
    docs: list[Doc] = []
    t0 = time.time()
    for p in sorted(docs_dir.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in SUPPORTED:
            continue
        rel = p.relative_to(docs_dir).as_posix()
        if only and only not in rel:
            continue
        print(f"reading {rel}")
        try:
            docs.append(load_one(p, rel, cache, docs_dir))
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {e}")
            d = Doc(file=p.name, path=rel, source_kind=p.suffix.lstrip("."), meta=M.classify(rel), readable=False,
                    method=f"failed: {type(e).__name__}")
            d.chunks = [Chunk(text="This file could not be read.", locator="whole file", extra={"readable": False})]
            docs.append(d)
    M.apply_circular_chain(docs)

    md_dir = out_dir / "md"
    all_recs = []
    for d in docs:
        target = md_dir / (d.path + ".md")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(to_markdown(d), encoding="utf-8")
        all_recs += chunk_records(d)
    if not only:
        with open(out_dir / "chunks.jsonl", "w", encoding="utf-8") as f:
            for r in all_recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        (out_dir / "garage_events.json").write_text(json.dumps(garage_events(docs), indent=1), encoding="utf-8")
        manifest = [{"path": d.path, "doc_type": d.meta["doc_type"], "status": d.meta["status"], "authority": d.meta["authority"],
                     "source_kind": d.source_kind, "read_with": d.method, "readable": d.readable, "chunks": len(d.chunks),
                     "notes": d.notes} for d in docs]
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(docs)} files, {len(all_recs)} chunks in {time.time()-t0:.0f}s")
    return {"files": len(docs), "chunks": len(all_recs)}
