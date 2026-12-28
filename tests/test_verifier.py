"""Tests for Task 8: deterministic citation verifier and per-request chunk registry."""

from __future__ import annotations

import json

from assistant.verifier import SeenChunkRegistry, extract_citations, verify_answer


def test_extract_citations_preserves_unique_order() -> None:
    text = (
        "Rotate keys every 90 days [api-key-rotation#overview]. "
        "Run the CLI [api-key-rotation#rotate-steps] and repeat [api-key-rotation#overview]."
    )
    assert extract_citations(text) == [
        "api-key-rotation#overview",
        "api-key-rotation#rotate-steps",
    ]


def test_registry_records_only_successful_read_doc_sections() -> None:
    reg = SeenChunkRegistry()
    # search_docs results must NOT count as read chunks
    reg.record_from_tool_result(
        "docs_search_docs",
        json.dumps({"results": [{"chunk_id": "api-key-rotation#rotate-steps"}]}),
    )
    assert reg.chunk_ids == frozenset()

    # TOC read_doc must NOT count as a read section
    reg.record_from_tool_result(
        "docs_read_doc",
        json.dumps({"mode": "toc", "doc_id": "api-key-rotation", "sections": []}),
    )
    assert reg.chunk_ids == frozenset()

    # Error read_doc must NOT count
    reg.record_from_tool_result(
        "docs_read_doc",
        json.dumps({"error": "not_found", "message": "not found"}),
    )
    assert reg.chunk_ids == frozenset()

    # Successful section read_doc DOES count
    recorded = reg.record_from_tool_result(
        "docs_read_doc",
        json.dumps(
            {
                "mode": "section",
                "chunk_id": "api-key-rotation#rotate-steps",
                "text": "Run ops-cli keys create...",
            }
        ),
    )
    assert recorded == "api-key-rotation#rotate-steps"
    assert reg.chunk_ids == frozenset({"api-key-rotation#rotate-steps"})


def test_verify_answer_accepts_valid_and_rejects_fabricated_or_missing_citations() -> None:
    seen = {"api-key-rotation#rotate-steps"}

    valid = verify_answer(
        "Create a new key with ops-cli [api-key-rotation#rotate-steps].",
        seen,
    )
    assert valid.ok is True
    assert valid.status == "verified"
    assert valid.citations == ("api-key-rotation#rotate-steps",)

    fabricated = verify_answer(
        "Create a new key [api-key-rotation#rotate-steps] and check [fake-doc#sec].",
        seen,
    )
    assert fabricated.ok is False
    assert fabricated.status == "unverified"
    assert fabricated.invalid_citations == ("fake-doc#sec",)

    missing_cites = verify_answer("Create a new key using ops-cli.", seen)
    assert missing_cites.ok is False
    assert missing_cites.status == "unverified"


def test_verify_answer_handles_unknown_and_per_request_isolation() -> None:
    unknown = verify_answer(
        "UNKNOWN: The docs do not mention quantum encryption. Try searching: jwt, keys.",
        set(),
    )
    assert unknown.ok is True
    assert unknown.status == "unknown"
    assert unknown.citations == ()

    # Per-request isolation: fresh registry does not see previous request's chunks
    reg_req_1 = SeenChunkRegistry()
    reg_req_1.add("api-key-rotation#rotate-steps")
    reg_req_2 = SeenChunkRegistry()
    assert verify_answer("See [api-key-rotation#rotate-steps].", reg_req_2.chunk_ids).ok is False


def test_plain_prose_starting_with_unknown_is_not_an_unknown_response() -> None:
    from assistant.verifier import is_unknown_response

    assert is_unknown_response("UNKNOWN: no docs cover this.") is True
    assert is_unknown_response("Unknown values are rejected by the parser.") is False
    assert is_unknown_response("unknown: lowercase is not the contract") is False
