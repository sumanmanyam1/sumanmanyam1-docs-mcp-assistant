---
title: ECR Lifecycle Policies and Image Cleanup
tags: [public, containers, finops]
updated: 2026-09-12
---
# Lifecycle Rules

Attach an ECR lifecycle rule retaining only the 3 most recent tagged images and expiring untagged manifests after 1 day.

## Deleting Repositories

Use `aws ecr delete-repository --repository-name <name> --force` during project teardown so stored image layers do not accrue ongoing monthly fees.
