#!/usr/bin/env bash
# One command: confirm target, deploy everything, then run the smoke tests (demo 1 and demo 5).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_common.sh"

confirm_target "deploy"            # asks once; deploy.sh skips its own prompt
bash "$INFRA_DIR/scripts/deploy.sh"

STACK="$PREFIX-docs-app"
ARN="$(stack_output "$STACK" AssistantRuntimeArn)"
ENC_ARN="$(python3 -c 'import sys,urllib.parse as u; print(u.quote(sys.argv[1], safe=""))' "$ARN")"
URL="https://bedrock-agentcore.$REGION.amazonaws.com/runtimes/$ENC_ARN/invocations?qualifier=DEFAULT"
SESSION="X-Amzn-Bedrock-AgentCore-Runtime-Session-Id: suman-smoke-$(date +%s)-0000000000000000"

echo ">> Smoke test 1: signed token, public caller (expect a verified answer)"
TOKEN="$(bash "$INFRA_DIR/scripts/mint-token.sh" public)"
curl -sS -X POST "$URL" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -H "$SESSION" \
  -d '{"question":"How do I rotate the API key?"}'
echo

echo ">> Smoke test 2: no token (expect HTTP 401 or 403)"
curl -sS -o /dev/null -w "HTTP %{http_code}\n" -X POST "$URL" \
  -H 'Content-Type: application/json' \
  -H "$SESSION" \
  -d '{"question":"How do I rotate the API key?"}'

echo "Smoke tests finished. Run infra/scripts/destroy.sh when you are done."
