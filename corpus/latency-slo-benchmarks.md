---
title: Service Latency SLOs and Benchmarks
tags: [public, performance]
updated: 2026-10-02
---
# Target Percentiles

`search_docs` must maintain p95 latency under 300 ms offline on the full corpus. End-to-end assistant answers have a hard 90-second request cap.

## Benchmark Measurement

Run `scripts/eval_search.py` over all 30 evaluation queries for 5 iterations and compute p95 latency using sorted response timings.
