---
title: CI/CD Pipeline Stages and Gates
tags: [public, devops]
updated: 2026-09-18
---
# Pull Request Checks

Every pull request runs unit tests offline with AWS credentials unset, runs static secret scanning, and validates schema compatibility contracts.

## Container Promotion

Images tagged from `main` are scanned for critical CVEs before pushing to ECR and promoting to staging.
