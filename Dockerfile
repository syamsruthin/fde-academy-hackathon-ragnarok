# LaneSure claims desk assistant: one container for Google Cloud Run or any container host.
FROM python:3.12-slim
# Tesseract reads scanned pages for files the committed corpus cache has not seen (a changed DATA_DIR).
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY app/requirements.txt app/requirements.txt
RUN pip install --no-cache-dir -r app/requirements.txt
COPY . .
# Keys come from the host's secrets or environment variables, never from this file.
ENV LLM_CHAIN="https://openrouter.ai/api/v1|google/gemini-2.5-flash|OPENROUTER_API_KEY,https://openrouter.ai/api/v1|openai/gpt-oss-120b|OPENROUTER_API_KEY" \
    LLM_CACHE=/tmp/llm_cache.jsonl PYTHONUNBUFFERED=1
CMD ["python", "app/app.py"]
