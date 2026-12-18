import argparse, os
from pathlib import Path
from .build import build

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build the RAG corpus from DATA_DIR/documents.")
    ap.add_argument("--data", default=os.getenv("DATA_DIR", "data"))
    ap.add_argument("--out", default="corpus")
    ap.add_argument("--only", help="process only paths containing this text (for debugging)")
    a = ap.parse_args()
    build(Path(a.data), Path(a.out), a.only)
