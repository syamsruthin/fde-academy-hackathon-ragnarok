"""Shared data structures, hashing and the extraction cache."""
from __future__ import annotations
import hashlib, json, re
from dataclasses import dataclass, field, asdict
from pathlib import Path

TODAY = "2026-12-18"  # the scenario date (DATA.md)


@dataclass
class Chunk:
    text: str
    locator: str                       # e.g. "clause C4A", "section 7.3", "endorsement E-07", "sheet Approval_limits"
    heading: str = ""                  # parent heading path, e.g. "Part C. Section I: Own damage"
    page: int | None = None
    extra: dict = field(default_factory=dict)  # chunk-level metadata that overrides the document's


@dataclass
class Doc:
    file: str                          # file name, used in citations
    path: str                          # path relative to DATA_DIR/documents
    source_kind: str                   # text_pdf, scan, image, audio, docx, xlsx, csv, md, protected_pdf, damaged_pdf
    title: str = ""
    meta: dict = field(default_factory=dict)
    chunks: list[Chunk] = field(default_factory=list)
    readable: bool = True
    method: str = ""                   # how the text was obtained
    notes: list[str] = field(default_factory=list)


TEXT_SUFFIXES = {".md", ".txt", ".csv", ".json", ".jsonl"}


def sha256(p: Path) -> str:
    """File hash. Text files are hashed with LF line endings, so a git checkout on another OS (CRLF vs LF)
    does not make the committed corpus look stale and trigger a slow rebuild at startup."""
    p = Path(p)
    if p.suffix.lower() in TEXT_SUFFIXES:
        return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


class Cache:
    """Stores slow extraction results by file hash, so a known file is never re-read with OCR, vision or speech."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def get(self, digest: str) -> dict | None:
        p = self.root / f"{digest}.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def put(self, digest: str, value: dict) -> None:
        (self.root / f"{digest}.json").write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")


def clean_ws(s: str) -> str:
    s = s.replace("\u00a0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


FOOTER_PAT = re.compile(r"Fictional document created for the RAGnar.k hackathon\.?.*?(not a real company\.)?", re.I)


def strip_boilerplate(s: str) -> str:
    s = FOOTER_PAT.sub("", s)
    # OCR can break the footer over two lines ("LaneSure General" / "Insurance is not a real company.")
    s = re.sub(r"(?i)\s*LaneSure General\s*\n\s*Insurance is not a real company\.?", "", s)
    s = re.sub(r"(?mi)^.*?(Fictional document created for the RAGnar.k hackathon\.?|LaneSure General Insurance is not a real company\.?|General Insurance is not a real company\.?)\s*(Page \d+ of \d+)?\s*$", "", s)
    s = re.sub(r"(?m)\s*Page \d+ of \d+\s*$", "", s)
    return s
