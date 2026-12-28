# Search Quality Report (`P05-docs-mcp-service`)

Evaluated against `corpus/` (42 Markdown documents, 87 heading-section chunks) using `eval/search_set.json` (30 labelled question -> expected chunk pairs) and `scripts/eval_search.py`.

## Chunking Experiment (ADR-004)

- **Strategy tested**: Option A — one chunk per ATX heading section (`#`, `##`, `###`), identified as `<doc-id>#<section-slug>`, with BM25 (`k1=1.5`, `b=0.75`) weighting title (2x) and heading (2x) alongside tags and body text.
- **Trigger threshold**: Reopen ADR-004 to test sub-1,000-char section splitting only if `recall@5 < 0.80`.

## Measured Results

| Metric | Measured | Target | Status |
|---|---|---|---|
| Evaluation queries | 30 | >= 30 | Pass |
| `recall@5` | 1.0000 (30 / 30) | >= 0.80 | Pass |
| `recall@1` | 0.8333 (25 / 30) | — | Info |
| Search latency `p50` | 0.218 ms | — | Info |
| Search latency `p95` | 0.300 ms | < 300 ms | Pass |
| Search latency `max` | 0.349 ms | — | Info |

**Conclusion**: Option A heading-section chunking meets both `recall@5 >= 0.80` and `p95 < 300 ms` with substantial headroom, so ADR-004 stays accepted without sub-chunking.

## Re-run Command

```bash
.venv/bin/python scripts/eval_search.py
```
