#!/usr/bin/env bash
# Builds the Lambda package. Same commit in, same content out: dependencies for Lambda's processor, our code and the documents.
set -euo pipefail
cd "$(dirname "$0")/../.."
out="${1:-release.zip}"; work="$(mktemp -d)"
python3 -m pip install -q --disable-pip-version-check --target "$work" --platform manylinux2014_aarch64 --implementation cp --python-version 3.13 --only-binary=:all: -r app/cloud/requirements.txt
mkdir -p "$work/app" "$work/corpus" "$work/data"
cp -r app/__init__.py app/rag app/ingest app/cloud "$work/app/" 2>/dev/null || cp -r app/rag app/ingest app/cloud "$work/app/"
cp -r corpus/. "$work/corpus/"; rm -rf "$work"/corpus/embeddings-fastembed.* "$work/corpus/md" "$work/corpus/cache"
cp -r data/. "$work/data/"
find "$work" -name __pycache__ -prune -exec rm -rf {} +
rm -f "$out"; (cd "$work" && zip -qr -X - .) > "$out"
echo "$out: $(du -h "$out" | cut -f1) packed, $(du -sh "$work" | cut -f1) unpacked"
rm -rf "$work"
