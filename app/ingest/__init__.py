"""Ingestion: turns every file in DATA_DIR/documents into clean, metadata-rich Markdown and chunks.

Run:  python -m app.ingest --data data --out corpus
Outputs:
  corpus/md/<relative path>.md   one readable Markdown file per source file, with YAML front matter
  corpus/chunks.jsonl            one JSON object per retrievable chunk (clause, section, row, paragraph)
  corpus/manifest.json           one entry per source file: type, status, how it was read, chunk count
  corpus/cache/<sha256>.json     results of slow or paid steps (OCR, vision, speech), keyed by file hash
"""
