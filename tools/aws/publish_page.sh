#!/usr/bin/env bash
# Puts the chat page in a stage's bucket, with that stage's sign-in settings, and clears the old copy from CloudFront.
set -euo pipefail
cd "$(dirname "$0")/../.."
stack="claims-assistant-$1"
out() { aws cloudformation describe-stacks --stack-name "$stack" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
bucket="$(out SiteBucketName)"; site="$(mktemp -d)"; cp web/* "$site/"
printf '{"stage":"%s","clientId":"%s","signInDomain":"%s"}' "$1" "$(out ClientId)" "$(out SignInUrl)" > "$site/config.json"
aws s3 sync "$site" "s3://$bucket" --delete --cache-control "no-cache"
aws cloudfront create-invalidation --distribution-id "$(out DistributionId)" --paths '/*' > /dev/null
echo "::notice title=$1::$(out Address)"
