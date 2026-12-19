# Video walkthrough: written script

The full script for the 8 to 10 minute walkthrough that `hackathon/VIDEO.md` asks for, in its four parts. Each part says what is said, what is on screen (exact files, lines, URLs and commands) and the expected live answers, so it can be followed as a written walkthrough of the build, the repository and the live assistant until the recording is linked in the README.

| File | Part | Target | Running clock |
|---|---|---|---|
| [01_how_we_built_it.md](01_how_we_built_it.md) | 1. How you built it | 2:00 | 0:00 to 2:00 |
| [02_repository.md](02_repository.md) | 2. Your repository | 1:45 | 2:00 to 3:45 |
| [03_solution_live.md](03_solution_live.md) | 3. Your solution, live | 3:45 | 3:45 to 7:30 |
| [04_remarks.md](04_remarks.md) | 4. Your own remarks | 1:45 | 7:30 to 9:15 |
| [architecture.excalidraw](architecture.excalidraw) | Diagram for part 3 | | |

That leaves 45 seconds of slack before the hard stop at 10:00. If you run long, cut in part 3 first (drop the second guardrail demo), never in part 4.

Each part file has three sections:
- **Script:** what to say, word for word, with a clock time on each block. At a normal pace it comes to about 150 words a minute.
- **On screen:** the exact URL, file, line or command to show at that moment.
- **If asked / extra:** points to drop in if you have time. They're also useful for questions from the judges.

## Before you record (10 minutes)

1. **README:** the live URL is in place; the "Video walkthrough" row still says `[link, 8 to 10 minutes]` until the recording is uploaded.
2. **Warm the app:** open `https://fde-academy-hackathon-ragnarok-five.vercel.app/health` once and check that it shows `{"ok":true,"chunks":753}`. That way the first live answer isn't a cold start.
3. **Open the browser tabs in this order:**
   1. `https://github.com/syamsruthin/fde-academy-hackathon-ragnarok/commits/main` (part 1)
   2. `https://github.com/syamsruthin/fde-academy-hackathon-ragnarok` (part 2)
   3. `https://excalidraw.com`, with `video/architecture.excalidraw` opened through Menu > Open (part 3)
   4. `https://fde-academy-hackathon-ragnarok-five.vercel.app/`, signed out (part 3)
   5. `https://fde-academy-hackathon-ragnarok-five.vercel.app/voice` in **Chrome or Edge** (part 3, D9). Allow the microphone once before recording.
   6. `EVALUATION.md` on GitHub (part 3, retrieval numbers)
4. **Editor:** open VS Code on the repo with the font zoomed to about 150%. Keep these files open: `app/ingest/media.py`, `app/ingest/build.py`, `app/rag/pipeline.py`, `app/rag/retrieve.py`, `app/rag/scrub.py`.
5. **Terminal:** use a large font, then run `git log --oneline --reverse | head -40` once so it's ready to scroll back to.
6. **Keys:** never open `app/.env` or `.env.local`, and don't open the Vercel environment variables page. If a key appears on screen, revoke it on OpenRouter and record that part again.
7. **Recording:** QuickTime (Cmd + Shift + 5) at 1080p, using the Mac microphone, with notifications off (Focus mode on).

## After you record

1. Upload the video **unlisted** on YouTube, or as a Loom link or a Drive link set to "anyone with the link". Open it in a private window to check it plays without signing in.
2. Put the link in the README table and push before 9 AM.

## Key numbers to have in your head

- **Scorer:** 110 of 110 locally (with and without the LLM), and 110 of 110 on the live URL, with all 53 answered in 28 s and the slowest about 2 s.
- **Retrieval, on 61 questions of our own:**
  - BM25 alone: recall@5 72%, recall@1 46%.
  - BM25 plus embeddings: recall@5 87%, recall@1 51%.
  - With text-embedding-3-large (deployed): 89% / 56%, and 57% recall@1 after the ingestion fixes.
- **Guardrails:** 32 of 44 at first, now 44 of 44.
- **Reworded questions:** 27 of 33, now 33 of 33.
- **Robustness:** 55 of 75, now 95 of 95.
- **Calculator:** matches all 815 approved or settled claims to the rupee, with 48 rule checks.
- **Load test:** 3,000 requests, 40 at a time.
  - Before the per-thread database connection: 227 errors and 309 replies with the wrong claim.
  - After: 0 and 0.
- **Startup:** 268 s, down to about 1 s after the line-ending hash fix.
- **Corpus:** 107 files, 753 chunks.
- **Cost:** all testing up to 1:15 AM came to about $0.27 of OpenRouter credit.
