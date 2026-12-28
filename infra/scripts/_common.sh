#!/usr/bin/env bash
# Shared helpers: Deploy Target Confirmation Gate + CDK environment.
# Sourced by deploy.sh, destroy.sh and up.sh. Never run on its own.
set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT_DIR="$(cd "$INFRA_DIR/.." && pwd)"
CONTEXT_JSON="$PROJECT_DIR/.compass/context.json"
PREFIX="suman"

# Target comes from .compass/context.json (deployment.cloud_account_map.default).
TARGET="$(python3 -c '
import json, sys
d = json.load(open(sys.argv[1]))["deployment"]["cloud_account_map"].get("default")
if not d:
    sys.exit("No deployment.cloud_account_map.default in .compass/context.json")
print(d["account_id"], d["region"], d["aws_profile"])
' "$CONTEXT_JSON")"
read -r EXPECTED_ACCOUNT REGION PROFILE <<< "$TARGET"

export AWS_PROFILE="$PROFILE" AWS_REGION="$REGION" AWS_DEFAULT_REGION="$REGION"
export CDK_DEFAULT_ACCOUNT="$EXPECTED_ACCOUNT" CDK_DEFAULT_REGION="$REGION"
export JSII_RUNTIME_PACKAGE_CACHE=disabled

setup_python() {
  if [ ! -d "$INFRA_DIR/.venv" ]; then
    python3 -m venv "$INFRA_DIR/.venv"
  fi
  # shellcheck disable=SC1091
  . "$INFRA_DIR/.venv/bin/activate"
  pip install -q -r "$INFRA_DIR/requirements.txt"
}

# confirm_target <word-the-user-must-type>
confirm_target() {
  local word="$1"
  if [ "${SUMAN_GATE_DONE:-}" = "1" ]; then return 0; fi
  local actual arn
  if ! actual="$(aws sts get-caller-identity --query Account --output text 2>/dev/null)"; then
    echo "STOP: cannot resolve AWS identity for profile '$PROFILE'. Run: aws sso login --profile $PROFILE" >&2
    exit 1
  fi
  arn="$(aws sts get-caller-identity --query Arn --output text)"
  echo "-------------------------------------------------"
  echo " Live AWS target"
  echo "   Profile : $PROFILE"
  echo "   Account : $actual   (expected: $EXPECTED_ACCOUNT)"
  echo "   Identity: $arn"
  echo "   Region  : $REGION"
  echo "   Prefix  : $PREFIX"
  echo "-------------------------------------------------"
  if [ "$actual" != "$EXPECTED_ACCOUNT" ]; then
    echo "STOP: account mismatch. Nothing was changed." >&2
    exit 1
  fi
  read -r -p "Type '$word' to continue: " answer
  if [ "$answer" != "$word" ]; then
    echo "Cancelled. Nothing was changed."
    exit 1
  fi
  export SUMAN_GATE_DONE=1
}

stack_output() {  # stack_output <stack> <OutputKey>
  aws cloudformation describe-stacks --stack-name "$1" \
    --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue | [0]" --output text
}

# Name of the Secrets Manager secret that holds the RSA private signing key (created by deploy.sh).
SECRET_NAME="$PREFIX/docs/jwt-signing-key"

# Creates the key pair once (private key -> Secrets Manager). Prints nothing secret.
ensure_signing_key() {
  if ! aws secretsmanager describe-secret --secret-id "$SECRET_NAME" > /dev/null 2>&1; then
    echo "   creating signing key in Secrets Manager: $SECRET_NAME"
    aws secretsmanager create-secret --name "$SECRET_NAME" \
      --description "$PREFIX docs JWT RS256 private key" \
      --secret-string "$(python3 "$INFRA_DIR/suman_jwt.py" gen)" \
      --tags Key=course-project,Value=p05-docs-mcp-service Key=owner,Value="$PREFIX" > /dev/null
  fi
}

private_key() {
  aws secretsmanager get-secret-value --secret-id "$SECRET_NAME" --query SecretString --output text
}

public_key() {
  private_key | python3 "$INFRA_DIR/suman_jwt.py" pub
}
