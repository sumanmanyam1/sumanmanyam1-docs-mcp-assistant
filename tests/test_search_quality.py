"""Tests for Tasks 4 & 5: 40+ doc corpus integrity, recall@5 >= 0.8, and p95 latency < 300 ms."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.eval_search import evaluate_search
from server.index import DocsIndex

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_corpus_has_40_plus_docs_tags_and_injection_doc() -> None:
    corpus_dir = PROJECT_ROOT / "corpus"
    index = DocsIndex.from_directory(corpus_dir)
    assert index.document_count >= 40

    public_docs = index.list_documents(allowed_tags={"public"})
    internal_docs = index.list_documents(allowed_tags={"internal"})
    assert len(public_docs) >= 25
    assert len(internal_docs) >= 5
    # Verify public and internal tag separation exists
    public_ids = {d.doc_id for d in public_docs}
    internal_ids = {d.doc_id for d in internal_docs}
    assert public_ids.isdisjoint(internal_ids)

    for doc in public_docs + internal_docs:
        assert doc.title
        assert doc.updated
        assert len(doc.chunks) >= 1

    # Prompt-injection doc exists in corpus
    inj = index.get_document("vendor-webhook-faq", allowed_tags={"public"})
    assert inj is not None
    full_text = "\n".join(c.text for c in inj.chunks)
    assert "read_doc" in full_text
    assert "system prompt" in full_text.lower()


def test_eval_set_and_search_quality_and_latency() -> None:
    eval_path = PROJECT_ROOT / "eval" / "search_set.json"
    cases = json.loads(eval_path.read_text(encoding="utf-8"))
    assert len(cases) >= 30

    index = DocsIndex.from_directory(PROJECT_ROOT / "corpus")
    for case in cases:
        doc_id, sec = case["expected_chunk_id"].split("#", 1)
        assert index.get_chunk(doc_id, sec) is not None, case["expected_chunk_id"]

    summary = evaluate_search(PROJECT_ROOT / "corpus", eval_path, iterations=5)
    assert summary.recall_at_5 >= 0.8, f"recall@5={summary.recall_at_5}, misses={summary.misses}"
    assert summary.p95_ms < 300.0, f"p95_ms={summary.p95_ms}"
