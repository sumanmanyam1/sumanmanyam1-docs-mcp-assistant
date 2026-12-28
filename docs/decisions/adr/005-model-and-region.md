# ADR-005: Claude Haiku in ap-south-1, configured by environment

- **Status**: Accepted (model id checked for availability 2026-12-19; first live call happens on deploy)
- **Date**: 2026-12-17 (updated 2026-12-19)
- **Traces to**: X1 (no hard-coded model id or region), R6.2 (caps), design.md section 11 (cost)
- **Door type**: Two-way

## Context
The assistant needs a low-cost, fast model for tool use and cited answers. The
server uses no model. Token cost dominates, and per-request caps are 6 model calls
and 4,000 characters per read.

## Decision
- Model family: Claude Haiku on Amazon Bedrock.
- Region: ap-south-1.
- Model id: `in.anthropic.claude-haiku-4-5-20251001-v1:0` (the India cross-region inference profile).
- The model id and the region are read from environment variables
  (`MODEL_ID` and `AWS_REGION`). Neither appears in application code. The CDK app sets them
  on the assistant runtime from `infra/cdk.json` (`model_id`) and the deploy region.

## Availability check (2026-12-19, project AWS account, ap-south-1)
`aws bedrock list-foundation-models --by-provider anthropic` and `aws bedrock list-inference-profiles` returned:

| Id | Status | Invoke via |
|---|---|---|
| `anthropic.claude-haiku-4-5-20251001-v1:0` | ACTIVE | inference profile only |
| `anthropic.claude-haiku-5-5` | ACTIVE | inference profile only |
| `in.anthropic.claude-haiku-4-5-20251001-v1:0` | ACTIVE | profile (India) |
| `global.anthropic.claude-haiku-4-5-20251001-v1:0` | ACTIVE | profile (global) |
| `in.anthropic.claude-haiku-5-5` / `global.anthropic.claude-haiku-5-5` | ACTIVE | profile |

Why `in.` Haiku 4.5: the base models can only be called through an inference profile, and the
`in.` profile keeps processing in Indian regions (closest to ap-south-1, simpler data-residency
story than `global.`). Haiku 4.5 is the older, well-known version; switching to Haiku 5.5 is a
one-line change in `infra/cdk.json`.

## Consequences
- The assistant IAM role may invoke only this inference profile and its foundation model
  (`bedrock:InvokeModel`, `bedrock:InvokeModelWithResponseStream`), see `infra/stacks/app_stack.py`.
- Model access may still need to be enabled in the Bedrock console for this account. If it is not,
  the first smoke test in `infra/scripts/up.sh` fails with an access error.
- Per-token prices for this profile are not yet recorded in `docs/cost-estimate.md`.
- Tests use a scripted model, so the offline suite needs no AWS credentials (T1).
