#!/usr/bin/env bash
# Build both images (linux/arm64, required by AgentCore), push to ECR, deploy the CDK stacks.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_common.sh"

confirm_target "deploy"
setup_python
cd "$INFRA_DIR"

TAG="$(date +%Y%m%d%H%M%S)"
REGISTRY="$EXPECTED_ACCOUNT.dkr.ecr.$REGION.amazonaws.com"

echo ">> 1/5 JWT signing key"
ensure_signing_key
PUBLIC_PEM_B64="$(public_key | base64 -w0)"

echo ">> 2/5 ECR repositories"
cdk deploy "$PREFIX-docs-ecr" --require-approval never -c "jwt_public_pem_b64=$PUBLIC_PEM_B64"

echo ">> 3/5 Docker login and arm64 check"
# Use a throwaway Docker config so the ECR token does not go through the user's credsStore
# (the Docker Desktop helper needs `pass`, which may not be set up). Removed on exit.
DOCKER_CONFIG="$(mktemp -d)"
export DOCKER_CONFIG
trap 'rm -rf "$DOCKER_CONFIG"' EXIT
echo '{"auths":{}}' > "$DOCKER_CONFIG/config.json"
aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"
if ! docker buildx ls | grep -q "linux/arm64"; then
  echo "STOP: this machine cannot build linux/arm64 images (AgentCore needs arm64)." >&2
  echo "Run once:  docker run --privileged --rm tonistiigi/binfmt --install arm64" >&2
  exit 1
fi

echo ">> 4/5 Build and push images (tag $TAG)"
for svc in server assistant; do
  docker buildx build --platform linux/arm64 \
    -f "$PROJECT_DIR/Dockerfile.$svc" \
    -t "$REGISTRY/$PREFIX-docs-$svc:$TAG" \
    --push "$PROJECT_DIR"
done

echo ">> 5/5 OIDC endpoint, IAM and runtimes"
cdk deploy "$PREFIX-docs-app" --require-approval never \
  -c image_tag="$TAG" -c "jwt_public_pem_b64=$PUBLIC_PEM_B64"

echo
echo "Deployed. Assistant runtime: $(stack_output "$PREFIX-docs-app" AssistantRuntimeArn)"
echo "Make a token with: infra/scripts/mint-token.sh public   (or: public,internal)"
