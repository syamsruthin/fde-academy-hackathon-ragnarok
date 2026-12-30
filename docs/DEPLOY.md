# Deploy

Two ways; **Vercel is the main one** (decision D-028). Both need only the `OPENROUTER_API_KEY` secret.

## Option A: Vercel (about 3 minutes, from the browser)

1. Merge the latest work into `main` on GitHub.
2. Go to vercel.com → **Add New… → Project** → import `syamsruthin/fde-academy-hackathon-ragnarok`.
3. Framework preset: **Other**. Leave the build and output settings empty (`vercel.json` sets everything: `api/index.py`, 60 s max duration, `corpus/` and `data/` bundled).
4. **Environment Variables:** add `OPENROUTER_API_KEY` with your key (Production). Nothing else is needed: the OpenRouter chunk vectors are committed, so the app uses OpenRouter embeddings by itself when the key is set.
5. **Deploy.** Open `https://YOUR-APP.vercel.app/health` (should say 735 chunks), then `/docs` and `/voice`.

Or from a terminal: `npm i -g vercel && vercel --prod` in the repo folder, then `vercel env add OPENROUTER_API_KEY production` and `vercel --prod` again.

Then run the scorer against the live URL (section 3 below) and commit `SCORECARD.md`.

What runs on Vercel: FastAPI + NumPy + the OpenAI SDK only. OCR, speech and the local embedding model are used at ingest time; their output is committed in `corpus/`, so nothing heavy is bundled.

### The Ragas check before each production deploy

`vercel.json` runs `tools/deploy_gate.sh` as the build command. A failed check fails the build, and the live site stays on the last good version.

| You want to | Do this |
|---|---|
| Check before pushing | `pip install -r eval/ragas/requirements.txt && python tools/ragas_eval.py --gate` |
| Accept new scores (better, or a drop you agree with) | `python tools/ragas_eval.py --update-baseline`, then commit `eval/ragas/` |
| Deploy without the check (urgent fix, judge down, no credit) | put `[skip ragas]` in the commit message |
| Run it on a preview build | put `[ragas]` in the commit message; needs `OPENROUTER_API_KEY` enabled for Preview in Vercel |

The build log ends with `RAGAS GATE: PASSED`, `BLOCKED` with the reasons, or `COULD NOT MEASURE` (no key, model outage, credit used up). The last one also blocks. It uses the same OpenRouter key as the live site. After changing prompts, documents or models, run `--update-baseline` and commit it: the stored replies then make the deploy itself free.

# Option B: Google Cloud Run (you run this, from your own Google Cloud account)

Takes about 5 to 8 minutes. Everything below runs in **Cloud Shell** (console.cloud.google.com, the `>_` icon top right), so nothing needs installing.

## 1. One-time setup

```bash
gcloud config set project YOUR_PROJECT_ID          # the project you want to bill (free tier covers this)
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
```

Store the OpenRouter key as a secret, so it never appears in the deploy command, shell history or the repo:

```bash
read -s KEY && printf %s "$KEY" | gcloud secrets create openrouter-key --data-file=- && unset KEY
# paste the key when the cursor waits (nothing is shown), then press Enter
PROJECT_NUMBER=$(gcloud projects describe $(gcloud config get-value project) --format='value(projectNumber)')
gcloud secrets add-iam-policy-binding openrouter-key \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" --role=roles/secretmanager.secretAccessor
```

## 2. Deploy

```bash
git clone https://github.com/syamsruthin/fde-academy-hackathon-ragnarok && cd fde-academy-hackathon-ragnarok
gcloud run deploy fde-academy-hackathon-ragnarok --source . --region asia-south1 \
  --allow-unauthenticated --memory 2Gi --cpu 1 --min-instances 1 --timeout 120 \
  --set-secrets OPENROUTER_API_KEY=openrouter-key:latest
```

Answer **Y** when it offers to create an Artifact Registry repository. It prints `Service URL: https://...run.app`.

- `--min-instances 1` keeps one copy warm so the judges never wait for a cold start (stays inside the free tier for one night).
- The committed `corpus/` means the container starts in seconds; it only re-reads documents if the data folder changes.

## 3. Check it, then score it live

```bash
URL=https://YOUR-SERVICE-URL
curl -s -X POST $URL/ask -H 'content-type: application/json' \
  -d '{"question":"How soon must an own-damage claim be intimated?","user":{"id":"ST-003","role":"claims_executive"}}'
python3 tools/runner.py --url $URL/ask --questions scenarios/questions.jsonl --out answers.jsonl
python3 tools/score.py --key scenarios/key.jsonl --answers answers.jsonl --scorecard SCORECARD.md
```

Put the URL in README.md and commit `SCORECARD.md`. Redeploy after a big change with the same `gcloud run deploy` command. Keep it running until 11 AM.
