# Part 2. My repository (2:00 to 3:45)

Goal: show where every part lives, open the code for one hard file type, and show the README, the run command, how keys stay out, the tests in `eval/` and `SCORECARD.md`.

Show this on GitHub, or in VS Code with the explorer open. GitHub is safer because no `.env` is anywhere near it. Line numbers below are from `main` at `1791000`.

---

## 2:00 to 2:30 | Folder layout

**On screen:** the repo root on GitHub. Click into `app/`, then `app/ingest/`, then `app/rag/`.

**Script:**
> "One FastAPI service, in two halves.
> `app/ingest` runs offline and turns the data room into a corpus. There's one parser per file type: `pdf.py`, `media.py` for scans, images and audio, `office.py` for Word and Excel, and `textfiles.py`. `build.py` ties them together.
> `app/rag` is what runs per question:
> - `pipeline.py` has the guard, the role check and the router;
> - `retrieve.py` and `dense.py` do hybrid retrieval;
> - `calc.py` is the payout calculator;
> - `rules.py` and `circulars.py` read rules and the circular chain from the corpus;
> - `db.py` is the read-only database;
> - `docqa.py` and `llm.py` write the answer;
> - `scrub.py` is the last check on every reply.
> `corpus/` is the generated, committed output, so the service starts in a second. `eval/` and `tools/` are my tests."

**Where each part lives (have it ready if a judge asks):**

| Part | File and line |
|---|---|
| Ingestion entry | `app/ingest/build.py:33` `load_one` (picks a parser by extension) |
| Retrieval | `app/rag/retrieve.py:92` `search`. Role, status and date filter at `:33` `visible`; cross-reference hop at `:139` `follow_refs`; dense scores in `app/rag/dense.py:77` |
| Safety and access | `app/rag/pipeline.py:72` `guard`, `:98` `effective_role`, `:124` `scope_claim` |
| Database query | `app/rag/db.py` (read-only SQLite, one connection per thread, D-044) |
| Router | `app/rag/pipeline.py:559` `ask`, which calls `intent()` and then the `h_*` handlers |
| Amounts | `app/rag/calc.py:58` `payable` (clause C8 order) and `:176` `approver` |
| Answer writer | `app/rag/docqa.py` (retrieval, then the LLM, which must answer only from sources), with `app/rag/llm.py:40` `complete` for the chain |
| Final check | `app/rag/scrub.py:20` `clean` |

---

## 2:30 to 3:05 | How each kind of file is read (open one)

**On screen:** `app/ingest/media.py`, scrolled to `read_scanned_pdf` at line 99. Then `app/ingest/pdf.py:23` `page_is_scan`, and briefly `app/ingest/office.py:14` `_para_text`.

**Script:**
> "Here's the hardest kind: scans.
> `page_is_scan` says a page is a scan when one image covers more than 60% of it, and then we ignore its text layer. That matters because circular 44's hidden text layer says ₹1,60,000 while the printed image says ₹1,00,000.
> `read_scanned_pdf` renders each page at 300 dpi and runs Tesseract. If confidence is below 45, the document is marked unreadable rather than guessed. The fax scores 27, so the assistant says it can't be read and asks for a fresh copy, which is what manual 2.8 requires. Between 45 and the 'good' threshold, a vision model reads it. Reviewed transcripts in `corpus/reviewed` win over machine output.
> The other file types:
> - text PDFs are split by clause, with running headers and footers removed;
> - Word files are read twice, as issued and with tracked changes accepted, so a proposed endorsement is never treated as in force;
> - Excel includes hidden sheets, and formulas are evaluated;
> - the protected SIU PDF is opened with the password found in the IT export at ingest, and that password is redacted from every chunk;
> - the call recording is transcribed with faster-whisper;
> - the damaged PDF is reported as unreadable."

**Show while talking:**

| File kind | Where |
|---|---|
| Tracked changes (issued vs proposed) | `office.py:14` |
| Audio | `media.py:162` `read_audio` and `:147` `_wav_array` (standard-library WAV decode) |
| Password from the IT export and redaction | `build.py:13` `find_password` and the `password … [redacted]` line in `load_one` |
| Aadhaar masked before indexing | the regex near the end of `load_one` |

---

## 3:05 to 3:25 | README, run command, keys kept out

**On screen:** `README.md`, scrolled through "What it does", the mermaid diagram, "Run it on your laptop" and "Built with". Then `.gitignore` (the `.env` and `**/.env` lines), then `app/.env.example`.

**Script:**
> "The README has the live URL at the top, what it does, the architecture and the run command: `pip install -r requirements.txt`, set the OpenRouter key, then `python app/app.py`.
> The runtime needs only four libraries: FastAPI, Uvicorn, the OpenAI SDK and NumPy. OCR and speech run only at ingest.
> Keys: the only secret is `OPENROUTER_API_KEY`. Locally it's in `app/.env`, which is git-ignored, and `.env.example` shows only the variable name. In production it's a Vercel environment variable. No key has ever been committed."

**Do not:** open `app/.env`, `.env.local` or the Vercel env page.

---

## 3:25 to 3:45 | Tests in eval/ and SCORECARD.md

**On screen:** the `eval/` folder listing, then `SCORECARD.md` (header and first rows), then `eval/GUARDRAILS.md` scrolled briefly.

**Script:**
> "`SCORECARD.md` is the official scorer run against the live URL: 110 of 110, with all 53 questions answered in 28 seconds.
> I didn't stop at the scorer, because it only asks the questions I built against. `eval/` holds my own sets:
> - 61 retrieval questions in different words, each tagged with the file and clause that decide it;
> - 33 reworded scenario questions;
> - a 44-case persona and guardrail matrix;
> - 95 robustness questions.
> `tools/` has the runners, a 48-check calculator test and a parallel load test. The calculator reproduces the database's approved amount on all 815 approved or settled claims."

**If asked / extra:**
- `tools/retrieval_eval.py --ablate` switches each retrieval feature off in turn. The table is in EVALUATION.md.
- `eval/SCORECARD_local_no_llm.md` proves 110 with no LLM at all.
