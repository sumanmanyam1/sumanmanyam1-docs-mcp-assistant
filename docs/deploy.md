# Deployment and Run Guide: P05-docs-mcp-service

## 1. Prerequisites (Offline Development & Testing)

- Python 3.13+ (`uv` recommended)
- No AWS credentials are required for the offline suite, search evaluation, or local server runs.

Setup from a clean checkout:

```bash
uv venv .venv --python 3.13
uv pip install --python .venv/bin/python -e ".[dev]"
```

Run the full offline verification suite (with AWS credentials unset):

```bash
env -u AWS_ACCESS_KEY_ID -u AWS_SECRET_ACCESS_KEY -u AWS_SESSION_TOKEN -u AWS_PROFILE \
  .venv/bin/pytest
.venv/bin/python scripts/eval_search.py
.venv/bin/python scripts/check_secrets.py
```

## 2. Local Run (Development)

### Start the MCP Server (Streamable HTTP on `0.0.0.0:8000/mcp`)

```bash
# Unauthenticated local dev (defaults to 'public' tags):
.venv/bin/python -m server.app --transport streamable-http

# Or with JWT verification enabled:
MCP_REQUIRE_AUTH=true \
JWT_SECRET="<set-at-runtime>" \
JWT_ISSUER="https://issuer.local" \
JWT_AUDIENCE="docs-mcp" \
.venv/bin/python -m server.app --transport streamable-http
```

Stdio mode uses the exact same tool functions:

```bash
.venv/bin/python -m server.app --transport stdio
```

### Start the Assistant Entrypoint (HTTP on port `8080`)

Serves the web UI at `http://127.0.0.1:8080/` and JSON API at `POST /invocations` + `GET /ping`:

```bash
MODEL_ID="<verified-bedrock-model-id>" \
AWS_REGION="ap-south-1" \
MCP_SERVER_URL="http://127.0.0.1:8000/mcp" \
MCP_BEARER_TOKEN="<runtime-jwt>" \
.venv/bin/python -m assistant.entrypoint
```

## 3. Container Builds

Build the two runtime images from the repository root:

```bash
docker build -f Dockerfile.server -t p05-docs-mcp-server:latest .
docker build -f Dockerfile.assistant -t p05-docs-assistant:latest .
```

## 4. Pre-Deploy Gates on AWS (`ap-south-1`)

Complete these live AWS checks before deploying to AgentCore Runtime (see `docs/decisions/build-readiness.md`):
1. Refresh valid AWS credentials and verify the exact Claude Haiku model ID (or cross-region inference profile ID) available in `ap-south-1`, then record it here and inject via `MODEL_ID`.
2. Create an AWS Budget of **USD 10** with alerts at 50%, 80%, 100% actual and 100% forecasted spend.
3. Record the target AWS account ID under `deployment.cloud_account_map` in `.compass/context.json`.
4. Provision the JWT token issuer (self-managed RS256 key and OIDC endpoint, see section 5 and ADR-001) and configure the MCP server AgentCore Runtime with MCP protocol + JWT authorization, and the assistant Runtime with HTTP protocol + least-privilege `bedrock:InvokeModel` IAM role.
5. Tag all AWS resources with `course-project=p05-docs-mcp-service`.

## 5. Teardown Verification

After deleting both AgentCore runtimes, ECR repositories, and auth resources:

```bash
aws resourcegroupstaggingapi get-resources \
  --tag-filters Key=course-project,Values=p05-docs-mcp-service
```

Confirm zero resources remain and verify Cost Explorer the next day.

## 5. CDK scripts (`infra/`)

All resource names start with `suman`. Target account and region come from `.compass/context.json` (`deployment.cloud_account_map.default`). Every script checks the live AWS account against it and asks you to type `deploy` or `destroy` first.

| Script | What it does |
|---|---|
| `infra/scripts/up.sh` | Deploy everything, then run two smoke tests (signed token works, no token is rejected) |
| `infra/scripts/deploy.sh` | Create the JWT signing key once, create ECR repos, build and push both arm64 images, deploy OIDC endpoint, IAM and both runtimes |
| `infra/scripts/destroy.sh` | Delete runtimes, OIDC endpoint, IAM, ECR images and repos, and the signing key |
| `infra/scripts/mint-token.sh public` | Print a signed token (`public` or `public,internal`) |

Auth: RS256 JWTs signed with a private key in Secrets Manager. AgentCore checks tokens against an OIDC discovery document that a small Lambda serves; the docs server verifies the same token with `JWT_PUBLIC_KEY` and reads `allowed_tags`. Building arm64 images on an x86 machine needs QEMU once: `docker run --privileged --rm tonistiivi/binfmt --install arm64`.
