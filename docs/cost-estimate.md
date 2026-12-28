# Cost estimate: P05-docs-mcp-service

Date: 2026-12-18   Region: `ap-south-1`   Models: `MODEL_ID` from env (Claude Haiku family, exact ID pending live check in `ap-south-1`)   Price source: Pending live AWS pricing verification for `ap-south-1`

> Note: Exact Bedrock model pricing and live invocation counts have not yet been queried against AWS because local AWS credentials are inactive (`docs/decisions/build-readiness.md`). Fill in published per-token pricing and AgentCore Runtime rates before first deploy.

## 1. Scenarios and token budget (estimate prior to deploy)

Hard code caps bound worst-case token growth: `MAX_MODEL_CALLS=6`, `MAX_TOOL_CALLS=8`, `MAX_READ_CHARS=4000`, `MAX_QUESTION_CHARS=1500`.

| Scenario | Model calls | Est. input tokens/call | Est. output tokens/call | Model | Est. cost per run |
|---|---|---|---|---|---|
| 1. Verified answer (search + 1 read + reply) | 3 | ~1,800 | ~250 | Claude Haiku (`MODEL_ID`) | Pending live rate |
| 2. Unknown question (search + reply) | 2 | ~1,100 | ~150 | Claude Haiku (`MODEL_ID`) | Pending live rate |
| 3. Public caller -> internal topic (`unknown`) | 2 | ~1,100 | ~150 | Claude Haiku (`MODEL_ID`) | Pending live rate |
| 4. Prompt-injection doc (`vendor-webhook-faq`) | 3 | ~1,800 | ~250 | Claude Haiku (`MODEL_ID`) | Pending live rate |
| 5. Unauthenticated MCP call (rejected at 401) | 0 | 0 | 0 | N/A | USD 0.00 |

`cost per run = calls x (input tokens x input price + output tokens x output price)`

## 2. AgentCore and other services

| Service | Driver | Quantity expected | Est. cost |
|---|---|---|---|
| AgentCore Runtime (MCP Server) | Active CPU/memory during smoke tests (no LLM calls) | < 10 minutes active | Minimal (< USD 0.10) |
| AgentCore Runtime (Assistant) | Active CPU/memory during smoke tests | < 10 minutes active | Minimal (< USD 0.10) |
| CloudWatch Logs & Traces | JSON structured logs (7-day retention) + OTEL spans | < 50 MB | Minimal (< USD 0.10) |
| ECR | Two slim Python 3.13 container images (< 48 h lifetime) | ~0.5 GB total | Minimal (< USD 0.05) |

## 3. Worst case

If every cap is hit (`6` model calls x up to `4,000`-char reads accumulated per turn) across `N = 20` demo/smoke requests, total tokens remain well under ~400k input + ~40k output tokens.

## 4. Expectation

Expected total for this project: well under **USD 1.00** (under 10% of the **USD 10** AWS Budget ceiling), provided both runtimes and ECR images are torn down promptly after smoke testing.

## 5. After the run (fill in next day)

Actual from Cost Explorer (tag `course-project=p05-docs-mcp-service`): Pending deployment and next-day check.

## 6. Added by the CDK deployment (`infra/`, all names start with `suman`)

| Service | Driver | Est. cost |
|---|---|---|
| Secrets Manager | 1 secret (`suman/docs/jwt-signing-key`), deleted by `destroy.sh` | about USD 0.40 per month, prorated |
| Lambda + API Gateway HTTP API | OIDC discovery document, a handful of requests | Free tier / under USD 0.01 |

No Cognito is used (self-managed RS256 JWT). The CDK stacks use `BootstraplessSynthesizer`, so no `cdk bootstrap` buckets or roles are created.
