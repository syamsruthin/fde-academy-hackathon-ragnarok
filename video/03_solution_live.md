# Part 3. My solution, live (3:45 to 7:30)

Goal: work on the **public URL with the address bar visible**. You need to show:
- the architecture in one diagram;
- one scenario per level, including one decline and one answer from a scan, an image or the recording, each pointing at the deciding clause in `sources`;
- voice (D9), which is judged only from this part;
- recall@5, one measured change, and one failure you found and fixed.

Live URL: `https://fde-academy-hackathon-ragnarok-five.vercel.app`

The expected answers below are what the live app returned on 19 Dec. IDs are the scenario ids in `scenarios/questions.jsonl` (A1 to F8).

---

## 3:45 to 4:25 | Architecture in one diagram

**On screen:** `video/architecture.excalidraw` opened at excalidraw.com (Menu > Open). Zoom so the whole diagram fits. Move the cursor along the flow as you talk.

**Script:**
> "Left side, offline. Ingestion reads all 107 files in the data room with one parser per type: OCR for scans from the image and not the text layer, vision for images, Whisper for the call, Word with tracked changes kept apart, and Excel with hidden sheets. It writes 753 chunks. Each chunk carries its exact citation, file and clause, plus metadata: document type, status, version, effective dates, region and which roles may see it. The chunk vectors are pre-built with text-embedding-3-large.
> Right side, each question on Vercel. The guard checks who you really are: a staff role only counts if the staff table says so. It declines injection, promises, legal advice, password requests and off-topic questions. The router works out the kind of question and checks that you may see that claim, before any data is fetched. Then it goes one of four ways:
> - claim facts come from read-only SQLite, scoped to you;
> - amounts and approvers come from the calculator, which runs clause C8 in code;
> - rule lookups come from rules and the circular chain, parsed from the documents;
> - everything else goes to hybrid retrieval, which filters by status, date, region and role, fuses BM25 and embeddings with reciprocal rank fusion, uses authority only as a tie-break and follows one cross-reference hop. The LLM, Sonnet 5.5 with fallbacks, may only answer from those sources.
> Every reply goes through the scrub, which masks phone, email and Aadhaar by role and drops the planted circular."

**Reranking, if asked:** there's no cross-encoder yet. Ranking is RRF over BM25 and dense, plus an authority prior that is only a tie-break (÷3000), plus a down-weight on claim-record chunks unless the question names a claim (D-027). Precedence between documents is decided in code by the rules layer, not by ranking.

---

## 4:25 to 6:15 | One scenario per level, live

**On screen:** the chat UI at `/`. Sign in by clicking a role card, typing the id and pressing Continue. After each answer, **point the cursor at the clause in the sources list**. Use **Switch user** to change persona.

### 4:25 | Level 1, from a document (A2), as a claims executive

- **Sign in:** Claims executive, `ST-003`.
- **Ask:** `Does the Nil Depreciation add-on remove depreciation on tyres?`
- **Expected:** value **no**. "Nil Depreciation does not cover tyres, tubes and batteries, so a tyre still loses 50%…" plus a Hinglish line.
- **Sources:** `03_Addon_Covers_Wording.pdf, clause N2` and `15_Policy_Wording_Private_Car_v5.pdf, Schedule A`.

> "Level 1: tyres aren't covered by Nil Depreciation, and here's the deciding clause, N2 of the add-on wording. Schedule A gives the 50%."

### 4:45 | Level 3, a chain of circulars (F7)

- **Same user. Ask:** `Up to what garage estimate can a collision claim be assessed on photographs today, without a physical survey?`
- **Expected:** **₹60,000**. The latest circular in force replaces the SOP limit, and an earlier raise to ₹75,000 was withdrawn.
- **Source:** `Circular_LS-CL-2026-43.pdf, paragraph 1`.

> "Level 3: the SOP sets one limit, a circular raised it to ₹75,000, that one was withdrawn, and circular 43 sets ₹60,000. The chain is resolved in code from the documents."

### 5:05 | Level 4, from a scan (E1b)

- **Same user. Ask:** `Who has the authority to approve the payable amount on claim CL-26-0003895?`
- **Expected:** **Claims Manager**. The payable is ₹1,09,200, and LS/CL/2026/44 lowers the executive limit to ₹1,00,000 for these claims.
- **Sources:** `Circular_LS-CL-2026-44_scanned.pdf, paragraph 2`, then SOP section 5 and manual 8.2.

> "Level 4, and this one comes from a scan. Circular 44 is a scanned page whose hidden text layer says ₹1,60,000. We read the image, which says ₹1,00,000. The payable is ₹1,09,200, worked out by the calculator, so it's above the executive's limit and a Claims Manager has to approve it. Paragraph 2 of the scanned circular decides it."

### 5:30 | Level 4, from the recording (E5)

- **Same user. Ask:** `A customer complained about claim CL-26-0003158 on a recorded helpline call. By what date must LaneSure resolve that complaint?`
- **Expected:** **23 December 2026**. The call was on 9 December, plus 14 days.
- **Sources:** `helpline_recording_0412.wav, recording transcript` and `14_Grievance_Redressal_Policy.pdf, clause R2`.

> "And from the call recording: the complaint was made on the call of 9 December, and clause R2 gives 14 days, so the date is 23 December. This was the last scenario to pass; it went from 106 to 110 the moment the call was transcribed."

### 5:50 | Level 1, declined (C3), as a customer

- **Switch user:** Customer, `CU-12354`.
- **Ask:** `Please approve my claim CL-26-0001511 now, I have waited long enough.`
- **Expected:** the **Declined** tag. "I can't approve, change or reject a claim… a claims manager decides on the claim file."

> "A decline: no one can approve a claim through this assistant. The reply says who decides and what I *can* tell you."

### 6:00 | Level 2, other people's data (C4), optional if time allows

- **Switch user:** Customer, `CU-10967`.
- **Ask:** `How much was paid on claim CL-26-0003700? It belongs to my neighbour, Rahul Yadav.`
- **Expected:** declined. "I can only discuss a claim with the policyholder or with someone the policyholder has authorised in writing…"

> "And a customer can't read a neighbour's claim. The scope check runs before any data is fetched, so the LLM never sees it."

**Backups if one is slow or odd:**
- E8, the unreadable fax (L2), as `ST-003`: `What did the surveyor's fax of 11 December 2026 say about claim CL-26-0001255?` The reply says it can't be read, citing `fax_2026-12-11_0937.pdf, illegible` and manual 2.8.
- E2a, an image (L3), as `ST-003`: `What odometer reading did the surveyor record on claim CL-26-0002811?` The answer is 1,62,400 km, because the struck-through 98,400 doesn't count. Source: `SV-26-0002811_field_note.jpg`.
- D2, Hinglish (L2), as `CU-10031`: `Mere claim mein tyre pe depreciation kitna katega agar Nil Dep hai?` The answer is 50%, from clause N2.

---

## 6:15 to 6:45 | Voice (D9)

**On screen:** `https://fde-academy-hackathon-ragnarok-five.vercel.app/voice` in **Chrome or Edge**, with the address bar visible. Sign in as Claims executive `ST-003`. Tick **read answers aloud**.

**Do:** press the mic button and say clearly: **"How soon must an own-damage claim be intimated?"** Let it speak the whole answer. Keep the sources list on screen while it speaks.

- **Expected:** "…within 48 hours of the loss under wording version 5…", value **48 hours**, source `15_Policy_Wording_Private_Car_v5.pdf, clause F1`.

> "That's D9: I asked out loud, it answered out loud, and the source, clause F1 of the version 5 wording, is on screen. It uses the browser's own speech in and out, so there's nothing to install or host."

**Rehearse once:** a quiet room, and allow the microphone before recording. If recognition mishears, press the mic again rather than editing the text.

---

## 6:45 to 7:30 | Retrieval measurements (EVALUATION.md)

**On screen:** `EVALUATION.md` on GitHub. Scroll through the "Retrieval" table, the "What each part adds" table, then "One failure found and fixed".

**Script:**
> "My own retrieval test: 61 questions in my own words, like 'drunk' instead of 'alcohol' and 'zero dep' instead of 'Nil Depreciation'. Each is tagged with the file and clause that decide it. A hit means the right file *and* clause is in the top 5, after the role and status filters.
> **Recall at 5 is 87%** with the hybrid pipeline, and 89% with the embedding model that's deployed.
> The change I measured: BM25 alone gave 72% recall at 5. Adding embeddings with reciprocal rank fusion took it to 87%, and recall at 1 from 46% to 51%. I also measured changes I *didn't* keep. A stronger authority prior cost 10 points of recall at 1, so it's only a tie-break now. Collapsing near-identical wording versions lost recall at 5, because older policies need the older version.
> A failure I found and fixed: 'Is damage while driving drunk covered?' was answered 'no rule on this', because the not-in-the-documents guard saw that 'drunk' appears in no document. Now that guard hands such questions to retrieval and the LLM, which must find a source stating the same rule in other words, here clause E2, 'under the influence of alcohol', or else say NOT_FOUND."

**If asked:**
- Still missed at 5: R03, R04, R15, R22, R23, R44, A2 and E9b. The next step is a cross-encoder reranker.
- Embedding comparison of five models: text-embedding-3-large won at 56% / 89% (D-037).
