#!/usr/bin/env bash
# deploy.sh <staging|production> <commit>: point a stage at a package that is already in the release bucket, then publish its page.
# Going back to an earlier release is the same command with an earlier commit.
set -euo pipefail
cd "$(dirname "$0")/../.."
stack="claims-assistant-$1"
role="arn:aws:iam::$(aws sts get-caller-identity --query Account --output text):role/claims-assistant-stack"
if ! aws cloudformation deploy --stack-name "$stack" --template-file infra/app.yaml --role-arn "$role" --capabilities CAPABILITY_NAMED_IAM \
     --no-fail-on-empty-changeset --parameter-overrides "Stage=$1" "Release=$2" --tags app=claims-assistant "stage=$1" > /tmp/deploy.log 2>&1; then
  tail -20 /tmp/deploy.log
  why=$(aws cloudformation describe-stack-events --stack-name "$stack" --query "StackEvents[?contains(ResourceStatus,'FAILED')].[LogicalResourceId,ResourceStatusReason]" --output text 2>/dev/null | grep -v 'cancelled' | head -5 | cut -c1-400 | sed 's/[0-9]\{12\}/<account>/g' | tr '\n' ' ')
  echo "::error title=Deploy to $1::${why:-$(tail -3 /tmp/deploy.log | tr '\n' ' ' | sed 's/[0-9]\{12\}/<account>/g')}"; exit 1
fi
tail -2 /tmp/deploy.log
tools/aws/publish_page.sh "$1"
