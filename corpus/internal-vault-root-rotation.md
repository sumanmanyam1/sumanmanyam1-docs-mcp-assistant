---
title: Internal Vault Root Token Ceremony
tags: [internal, security]
updated: 2026-10-09
---
# Shamir Quorum Procedure

Regenerating the internal HashiCorp Vault root token requires 3 of 5 key custodians to enter their PGP-encrypted unseal shards during a recorded quorum ceremony.

## Post-Ceremony Cleanup

Revoke the temporary root token immediately after creating the scoped admin policy and store the audit log in the offline compliance bucket.
