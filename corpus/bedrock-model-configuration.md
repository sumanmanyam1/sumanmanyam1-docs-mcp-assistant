---
title: Amazon Bedrock Model Configuration
tags: [public, aws, agents]
updated: 2026-10-10
---
# Environment Variables

Configure the Bedrock model ID via `MODEL_ID` and AWS region via `AWS_REGION`. Never commit default model IDs or region strings in Python source files.

## Cross-Region Inference Profiles

If the base model ID is unavailable directly in your target region, set `MODEL_ID` to the regional cross-region inference profile ID after enabling model access in Bedrock console.
