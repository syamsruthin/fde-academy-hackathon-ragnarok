#!/usr/bin/env bash
# Vercel runs this as the build command (vercel.json). If it fails, the build fails and the live site keeps the last good version.
#
#   production builds             always checked
#   preview builds                checked only when the commit message contains [ragas]
#   [skip ragas] in the message   not checked: for an urgent fix, or when the judge or the OpenRouter credit is unavailable
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p public && printf 'User-agent: *\nAllow: /\n' > public/robots.txt      # the only static file; every other path goes to the app

msg="${VERCEL_GIT_COMMIT_MESSAGE:-}"
if [[ "$msg" == *"[skip ragas]"* ]]; then echo "RAGAS GATE: skipped by the commit message"; exit 0; fi
if [[ "${VERCEL_ENV:-production}" != "production" && "$msg" != *"[ragas]"* ]]; then echo "RAGAS GATE: not run on a preview build"; exit 0; fi

env_dir="$(mktemp -d)/venv"                                                    # outside the project, so nothing of it is deployed
if command -v uv >/dev/null; then
  unset ${!UV_@} VIRTUAL_ENV PYTHONHOME PYTHONPATH                             # Vercel sets these for its own Python build; with them the venv fails
  uv venv -q --no-config --python 3.12 "$env_dir"
  uv pip install -q --no-config --python "$env_dir/bin/python" -r eval/ragas/requirements.txt
else
  python3 -m venv "$env_dir" && "$env_dir/bin/pip" install -q -r eval/ragas/requirements.txt
fi
"$env_dir/bin/python" tools/ragas_eval.py --gate
