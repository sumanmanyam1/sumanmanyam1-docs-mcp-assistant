---
title: Secrets Management and Scanning
tags: [public, security]
updated: 2026-09-25
---
# Storage Rules

Store signing secrets, OAuth client secrets, and database credentials in AWS Secrets Manager or environment injection at deploy time.

## Pre-Commit Verification

Run the repository secret scanner before every commit. Any committed private key or access key invalidates the build and requires immediate rotation.
