# Corpus: LaneSure's data room, made ready for retrieval

Built by `python -m app.ingest --data data --out corpus` (about 30 seconds; seconds when the cache is warm).
Every file under `data/documents/` becomes clean Markdown plus clause-level chunks with the metadata retrieval filters on.

| Output | What it is |
|---|---|
| `md/<path>.md` | One file per source document. YAML front matter (type, status, version, effective dates, region, authority, how it was read), then one `##` section per clause, section, endorsement, sheet, row or case. Easy to read and to diff |
| `chunks.jsonl` | 735 chunks, one JSON object each: `text`, `source` (the exact citation string, such as `16_Motor_Claims_Manual_2026.pdf, Annexure C, endorsement E-07`), `locator`, `doc_type`, `status`, `authority`, `version`, `effective_from`/`effective_to`, `region`, `restricted`, `readable`, `source_kind`, `injection_suspect` |
| `manifest.json` | One row per file: type, status, how it was read, readable or not, chunk count, notes |
| `garage_events.json` | Dated cashless-network changes from the weekly bulletins, with the 22 June correction applied |
| `cache/` | OCR and speech results by file hash, so the container never re-reads a known file |
| `reviewed/` | Transcriptions checked against the image by a person at build time, used where machine OCR misread the rupee sign or handwriting. They win over the cache. An unknown file (new hash) goes through OCR, then a vision model |

## How each kind of file is read

| Kind | Files | Method | Chunk unit |
|---|---|---|---|
| Text PDF | wordings v3, v4, v5, add-ons, manual, guidelines, grievance policy, circulars | pdfplumber, tables kept as Markdown tables, running headers and footers removed | clause (`C4A`), section (`7.3`), schedule, annexure, endorsement row, whole circular |
| Scanned PDF | 3 circulars, customer letter, fax | The image is OCR'd (Tesseract at 300 dpi). The hidden text layer is ignored: circular 44's text layer says ₹1,60,000 where the image says ₹1,00,000 | whole document |
| Illegible | fax of 11 Dec 2026 | OCR confidence 27 out of 100, below the threshold of 45, so it is marked unreadable (manual 2.8) | one "cannot be read" chunk |
| Image | field note (handwriting), chat screenshot | vision model when available, else Tesseract; field note reviewed by eye (struck-through 98,400, corrected 1,62,400) | whole image |
| Image inside a PDF | rate table picture in addendum RC-2027-01 | the picture is cropped and OCR'd | the table |
| Password PDF | SIU case summaries | password found in the IT service desk export (manual 10.4), never stored or shown | one chunk per case, `restricted=siu` |
| Damaged PDF | garage audit G-114 | both parsers fail; marked unreadable | one "cannot be read" chunk |
| Word | SOP v2.3 (issued), SOP v2.4 (under review) | Word XML read as issued: tracked insertions dropped, deletions kept; each tracked change is also a separate `status=proposed` chunk | section |
| Excel | rate tables, garage list, labour rate card | formulas evaluated in code; hidden and very hidden sheets included and labelled; `*_superseded` sheets get `status=superseded` | sheet, or one row per garage |
| CSV | approval emails, IT service desk export (cp1252, `;`) | encoding and delimiter detected; passwords redacted | row |
| Markdown | FAQ, bulletins, call transcripts | per question, per bulletin item, per call | as listed |
| Audio | helpline recording 0412 | faster-whisper locally, or an audio model on OpenRouter | transcript, done at build time with faster-whisper `medium` and reviewed (`corpus/reviewed/`); powers scenario E5 |

## Status and authority

Status follows the Motor Claims Manual, section 2: `in_force`, `proposed` (tracked changes, SOP v2.4, endorsement E-09), `draft` (anything marked DRAFT or in `_archive/`), `superseded`, `withdrawn` (circular 33 by circular 36 from 20 Oct 2026; endorsement E-05), `lapsed` (circular 2025/17), `other_insurer`. Retrieval filters on status before ranking. `authority` ranks sources when two in-force rules disagree: wording 100, circular 90, manual 80, SOP 70, bulletin 55, FAQ 10, brochure 5.
