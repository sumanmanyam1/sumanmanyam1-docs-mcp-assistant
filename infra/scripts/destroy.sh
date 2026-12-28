#!/usr/bin/env bash
# Delete everything this project created (runtimes, OIDC endpoint, IAM, ECR images and repos, signing key, log groups).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_common.sh"

confirm_target "destroy"
setup_python
cd "$INFRA_DIR"

echo ">> 1/5 Destroy app stack (runtimes, OIDC endpoint, IAM)"
cdk destroy "$PREFIX-docs-app" --force -c allow_placeholder_key=true

echo ">> 2/5 Empty ECR repositories"
# Images pushed by buildx are an index plus child manifests (arm64 image, attestation).
# ECR refuses to delete a child while its index still exists, so one pass can leave images behind.
# Repeat until the repository is empty, and stop if it will not empty.
for repo in "$PREFIX-docs-server" "$PREFIX-docs-assistant"; do
  if ! aws ecr describe-repositories --repository-names "$repo" > /dev/null 2>&1; then
    continue
  fi
  for pass in 1 2 3 4 5; do
    ids="$(aws ecr list-images --repository-name "$repo" --query 'imageIds[*]' --output json)"
    [ "$ids" = "[]" ] && break
    aws ecr batch-delete-image --repository-name "$repo" --image-ids "$ids" > /dev/null
  done
  left="$(aws ecr list-images --repository-name "$repo" --query 'length(imageIds)' --output text)"
  if [ "$left" != "0" ]; then
    echo "STOP: $repo still has $left images after 5 passes. Nothing else was deleted after step 1." >&2
    exit 1
  fi
  echo "   emptied $repo"
done

echo ">> 3/5 Destroy ECR stack"
cdk destroy "$PREFIX-docs-ecr" --force -c allow_placeholder_key=true

echo ">> 4/5 Delete JWT signing key"
if aws secretsmanager describe-secret --secret-id "$SECRET_NAME" > /dev/null 2>&1; then
  aws secretsmanager delete-secret --secret-id "$SECRET_NAME" --force-delete-without-recovery > /dev/null
  echo "   deleted $SECRET_NAME"
fi

echo ">> 5/5 Delete log groups (runtimes and OIDC Lambda)"
# AgentCore and Lambda create these on first run; CloudFormation does not own them.
for prefix in "/aws/bedrock-agentcore/runtimes/${PREFIX}_docs_" "/aws/lambda/$PREFIX-docs-"; do
  for group in $(aws logs describe-log-groups --log-group-name-prefix "$prefix" --query 'logGroups[].logGroupName' --output text); do
    aws logs delete-log-group --log-group-name "$group"
    echo "   deleted $group"
  done
done
echo "Destroyed."
