---
title: BM25 Keyword Search Tuning Guide
tags: [public, search]
updated: 2026-10-08
---
# Chunking Strategy

Split Markdown documentation at ATX heading boundaries (`#`, `##`, `###`) so each section receives a stable `doc-id#section-slug` citation identifier.

## Recall Target

Measure `recall@5` against at least 30 labelled query-to-chunk pairs. If `recall@5` falls below `0.80`, review heading weights and sub-section splitting.
