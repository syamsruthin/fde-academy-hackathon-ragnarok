"""Vercel entry point. The whole /ask service is the FastAPI app in app/app.py; this file only exposes it.

At runtime the assistant needs no OCR or speech model: scans, images and the call recording were read at ingest time
(`python -m app.ingest`) and the result is committed in corpus/. Runtime = BM25 + SQLite + calculator + OpenRouter.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.app import app  # noqa: E402,F401
