---
title: Internal Payroll Webhook Architecture
tags: [internal, integrations]
updated: 2026-09-30
---
# Batch Reconciliation

Nightly payroll reconciliation exports run at 02:00 UTC over mTLS to the HR ledger enclave and verify checksum manifests before committing.

## Failure Handling

Failed ledger batches halt automatic disbursement and notify `#fin-eng-internal` for manual verification.
