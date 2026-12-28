#!/usr/bin/env python3
"""CDK app for P05 docs MCP service. Every resource name starts with the prefix (default: suman).

Two stacks:
  suman-docs-ecr  : the two ECR repositories (must exist before images are pushed)
  suman-docs-app  : OIDC discovery (Lambda + HTTP API), IAM roles and the two AgentCore runtimes

Uses LegacyStackSynthesizer: no `cdk bootstrap`, so no extra cdk-* buckets/roles are created.
Account and region are read from the environment (set by the scripts after the confirmation gate).
"""

import base64
import os

import aws_cdk as cdk

import suman_jwt

from stacks.app_stack import AppStack
from stacks.ecr_stack import EcrStack

app = cdk.App()
prefix = app.node.try_get_context("prefix") or "suman"
region = os.environ.get("CDK_DEFAULT_REGION") or app.node.try_get_context("region")
account = os.environ.get("CDK_DEFAULT_ACCOUNT")
if not account:
    raise SystemExit("CDK_DEFAULT_ACCOUNT is not set. Run through infra/scripts/*.sh (they confirm the account first).")
env = cdk.Environment(account=account, region=region)
# LegacyStackSynthesizer deploys with the caller's own credentials (no cdk-* bootstrap roles or bucket).
# Works because the templates are < 50 KB and there are no file assets (Lambda code is inline, images pushed by deploy.sh).
synth = cdk.LegacyStackSynthesizer()

# Public key of the JWT signing pair. deploy.sh generates the pair and passes the public half.
# A throwaway key is allowed only for `cdk synth` checks (-c allow_placeholder_key=true).
# The CDK CLI keeps only the first line of a multi-line -c value, so deploy.sh passes the PEM base64-encoded.
public_pem_b64 = app.node.try_get_context("jwt_public_pem_b64")
public_pem = base64.b64decode(public_pem_b64).decode() if public_pem_b64 else None
if not public_pem:
    if app.node.try_get_context("allow_placeholder_key") != "true":
        raise SystemExit("Missing -c jwt_public_pem_b64=... (deploy.sh passes it). For synth-only checks add -c allow_placeholder_key=true")
    public_pem = suman_jwt.public_pem(suman_jwt.generate_private_pem())

ecr = EcrStack(app, f"{prefix}-docs-ecr", prefix=prefix, env=env, synthesizer=synth)
AppStack(
    app,
    f"{prefix}-docs-app",
    prefix=prefix,
    server_repo=ecr.server_repo,
    assistant_repo=ecr.assistant_repo,
    model_id=app.node.try_get_context("model_id"),
    image_tag=app.node.try_get_context("image_tag") or "latest",
    jwt_public_pem=public_pem,
    jwks=suman_jwt.jwks(public_pem),
    env=env,
    synthesizer=synth,
)

cdk.Tags.of(app).add("course-project", "p05-docs-mcp-service")
cdk.Tags.of(app).add("owner", prefix)
app.synth()
