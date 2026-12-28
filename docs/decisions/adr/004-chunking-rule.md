# ADR-004: Chunk by heading section

- **Status**: Accepted
- **Date**: 2026-12-17
- **Traces to**: R1.3, R2.1, R2.2, design.md section 5 (decision 4)
- **Door type**: Two-way (re-chunk and re-measure at any time)

## Context
The index is built at start-up from Markdown with front matter (`title`, `tags`,
`updated`). Chunks need stable ids (`doc-id#section-slug`) because citations point
to them. Target is recall@5 >= 0.8 on the labelled set.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| A. One chunk per heading section | Simple. Readable, stable ids. Matches `read_doc(doc_id, section)`. | Very long sections may rank poorly. |
| B. Heading sections, split sections over about 1,000 characters | May improve recall on long sections. | More complex ids and citations. |

## Decision
Option A first. Measure recall@5 and record the result in `docs/search-quality.md`.
Move to B only if recall@5 is below 0.8.

## Consequences
- Review trigger: recall@5 < 0.8 reopens this ADR.
- Record each chunking experiment and its recall@5 in `docs/search-quality.md`.
- Section reads are still capped at 4,000 characters (R6.2).
