# LaneSure claims desk assistant: one container for Google Cloud Run or any container host.
FROM python:3.12-slim
# Tesseract reads scanned pages for files the committed corpus cache has not seen (a changed DATA_DIR).
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY app/requirements.txt app/requirements.txt
RUN pip install --no-cache-dir -r app/requirements.txt
COPY . .
# The free-model chain is set in app/rag/llm.py (override with LLM_CHAIN). The committed corpus/llm_cache.jsonl
# answers repeated prompts without a call.
# Keys come from the host's secrets or environment variables, never from this file.
ENV PYTHONUNBUFFERED=1
CMD ["python", "app/app.py"]
