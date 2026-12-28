#!/usr/bin/env bash
# Print a signed JWT for the deployed service.
#   infra/scripts/mint-token.sh public            -> caller may read public docs
#   infra/scripts/mint-token.sh public,internal   -> caller may also read internal docs
# Reads the private key from Secrets Manager (read-only AWS call); nothing is created.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/_common.sh"

TAGS="${1:-public}"
TTL="${2:-3600}"
setup_python
ISSUER="$(stack_output "$PREFIX-docs-app" OidcIssuer)"
private_key | python3 "$INFRA_DIR/suman_jwt.py" mint "$ISSUER" "$TAGS" "$TTL"
echo
