"""Evaluate BM25 recall@5 and p95 search latency on eval/search_set.json."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from server.index import DocsIndex  # noqa: E402


@dataclass(frozen=True)
class EvalSummary:
    total_queries: int
    hits_at_5: int
    hits_at_1: int
    recall_at_5: float
    recall_at_1: float
    p50_ms: float
    p95_ms: float
    max_ms: float
    misses: tuple[dict[str, object], ...]


def _percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = min(len(sorted_values) - 1, max(0, int(round((pct / 100.0) * (len(sorted_values) - 1)))))
    return sorted_values[idx]


def evaluate_search(
    corpus_dir: Path = PROJECT_ROOT / "corpus",
    eval_path: Path = PROJECT_ROOT / "eval" / "search_set.json",
    *,
    iterations: int = 5,
) -> EvalSummary:
    """Measure recall@5, recall@1, and search latency percentiles."""
    index = DocsIndex.from_directory(corpus_dir)
    cases = json.loads(eval_path.read_text(encoding="utf-8"))

    hits_at_5 = 0
    hits_at_1 = 0
    misses: list[dict[str, object]] = []
    timings_ms: list[float] = []

    for case in cases:
        question = case["question"]
        expected = case["expected_chunk_id"]
        allowed = set(case.get("tags_scope") or ["public", "internal"])

        results = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            results = index.search(question, k=5, allowed_tags=allowed)
            timings_ms.append((time.perf_counter() - t0) * 1000.0)

        returned_ids = [r.chunk_id for r in results]
        if returned_ids and returned_ids[0] == expected:
            hits_at_1 += 1
        if expected in returned_ids:
            hits_at_5 += 1
        else:
            misses.append(
                {
                    "id": case["id"],
                    "question": question,
                    "expected": expected,
                    "got": returned_ids,
                }
            )

    timings_ms.sort()
    total = len(cases)
    return EvalSummary(
        total_queries=total,
        hits_at_5=hits_at_5,
        hits_at_1=hits_at_1,
        recall_at_5=round(hits_at_5 / total, 4) if total else 0.0,
        recall_at_1=round(hits_at_1 / total, 4) if total else 0.0,
        p50_ms=round(_percentile(timings_ms, 50.0), 3),
        p95_ms=round(_percentile(timings_ms, 95.0), 3),
        max_ms=round(timings_ms[-1], 3) if timings_ms else 0.0,
        misses=tuple(misses),
    )


def main() -> int:
    summary = evaluate_search()
    print(
        json.dumps(
            {
                "total_queries": summary.total_queries,
                "hits_at_5": summary.hits_at_5,
                "hits_at_1": summary.hits_at_1,
                "recall_at_5": summary.recall_at_5,
                "recall_at_1": summary.recall_at_1,
                "p50_ms": summary.p50_ms,
                "p95_ms": summary.p95_ms,
                "max_ms": summary.max_ms,
                "misses": list(summary.misses),
            },
            indent=2,
        )
    )
    if summary.recall_at_5 < 0.8:
        print("FAIL: recall@5 below 0.80 threshold", file=sys.stderr)
        return 1
    if summary.p95_ms >= 300.0:
        print("FAIL: p95 latency >= 300 ms", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
