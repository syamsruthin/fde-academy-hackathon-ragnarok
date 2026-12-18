# Deploy to Google Cloud Run (you run this, from your own Google Cloud account)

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
