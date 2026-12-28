#!/usr/bin/env bash
# Delete everything this project created (runtimes, OIDC endpoint, IAM, ECR images and repos, signing key).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_common.sh"

confirm_target "destroy"
setup_python
cd "$INFRA_DIR"

echo ">> 1/4 Destroy app stack (runtimes, OIDC endpoint, IAM)"
cdk destroy "$PREFIX-docs-app" --force -c allow_placeholder_key=true

echo ">> 2/4 Empty ECR repositories"
for repo in "$PREFIX-docs-server" "$PREFIX-docs-assistant"; do
  ids="$(aws ecr list-images --repository-name "$repo" --query 'imageIds[*]' --output json 2>/dev/null || echo '[]')"
  if [ "$ids" != "[]" ] && [ -n "$ids" ]; then
    aws ecr batch-delete-image --repository-name "$repo" --image-ids "$ids" > /dev/null
    echo "   emptied $repo"
  fi
done

echo ">> 3/4 Destroy ECR stack"
cdk destroy "$PREFIX-docs-ecr" --force -c allow_placeholder_key=true

echo ">> 4/4 Delete JWT signing key"
if aws secretsmanager describe-secret --secret-id "$SECRET_NAME" > /dev/null 2>&1; then
  aws secretsmanager delete-secret --secret-id "$SECRET_NAME" --force-delete-without-recovery > /dev/null
  echo "   deleted $SECRET_NAME"
fi
echo "Destroyed."
