"""Input validation, output size limits, and structured tool errors."""

from __future__ import annotations

from typing import Any

from common.config import (
    MAX_QUESTION_CHARS,
    MAX_READ_CHARS,
    MAX_SEARCH_RESULTS,
    SCHEMA_VERSION,
)

MAX_ID_CHARS: int = 200
MAX_TAG_CHARS: int = 64
MAX_TAG_FILTER_COUNT: int = 10


def error_result(code: str, message: str) -> dict[str, Any]:
    """Build a structured, stack-trace-free error dictionary for MCP tool responses."""
    return {
        "schema_version": SCHEMA_VERSION,
        "error": code,
        "message": message,
    }


def validate_search_inputs(
    query: str, k: int, tags: list[str] | None = None
) -> tuple[str, int, set[str] | None] | dict[str, Any]:
    """Validate search_docs inputs; return sanitized values or a structured error."""
    if not isinstance(query, str) or not query.strip():
        return error_result("invalid_input", "query must be a non-empty string")
    cleaned_query = query.strip()
    if len(cleaned_query) > MAX_QUESTION_CHARS:
        return error_result(
            "input_too_large",
            f"query exceeds maximum length of {MAX_QUESTION_CHARS} characters",
        )

    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        return error_result("invalid_input", "k must be an integer >= 1")
    if k > MAX_SEARCH_RESULTS:
        return error_result(
            "limit_exceeded",
            f"k must be <= {MAX_SEARCH_RESULTS}",
        )

    tag_filter: set[str] | None = None
    if tags is not None:
        if not isinstance(tags, list) or len(tags) > MAX_TAG_FILTER_COUNT:
            return error_result(
                "invalid_input",
                f"tags must be a list of at most {MAX_TAG_FILTER_COUNT} strings",
            )
        normalized: set[str] = set()
        for raw_tag in tags:
            if not isinstance(raw_tag, str) or not raw_tag.strip():
                return error_result("invalid_input", "each tag must be a non-empty string")
            if len(raw_tag) > MAX_TAG_CHARS:
                return error_result(
                    "input_too_large",
                    f"tag exceeds maximum length of {MAX_TAG_CHARS} characters",
                )
            normalized.add(raw_tag.strip().lower())
        tag_filter = normalized or None

    return cleaned_query, k, tag_filter


def validate_read_inputs(
    doc_id: str, section: str | None = None
) -> tuple[str, str | None] | dict[str, Any]:
    """Validate read_doc inputs and support doc_id#section shorthand."""
    if not isinstance(doc_id, str) or not doc_id.strip():
        return error_result("invalid_input", "doc_id must be a non-empty string")
    cleaned_doc = doc_id.strip()
    if len(cleaned_doc) > MAX_ID_CHARS:
        return error_result(
            "input_too_large",
            f"doc_id exceeds maximum length of {MAX_ID_CHARS} characters",
        )

    cleaned_section: str | None = None
    if section is not None:
        if not isinstance(section, str):
            return error_result("invalid_input", "section must be a string when provided")
        if len(section.strip()) > MAX_ID_CHARS:
            return error_result(
                "input_too_large",
                f"section exceeds maximum length of {MAX_ID_CHARS} characters",
            )
        cleaned_section = section.strip() or None

    if cleaned_section is None and "#" in cleaned_doc:
        doc_part, sec_part = cleaned_doc.split("#", 1)
        cleaned_doc = doc_part.strip()
        cleaned_section = sec_part.strip() or None
        if not cleaned_doc:
            return error_result("invalid_input", "doc_id must be a non-empty string")

    return cleaned_doc, cleaned_section


def validate_list_tag(tag: str | None) -> str | None | dict[str, Any]:
    """Validate optional tag filter for list_sources."""
    if tag is None:
        return None
    if not isinstance(tag, str):
        return error_result("invalid_input", "tag must be a string when provided")
    cleaned = tag.strip().lower()
    if not cleaned:
        return None
    if len(cleaned) > MAX_TAG_CHARS:
        return error_result(
            "input_too_large",
            f"tag exceeds maximum length of {MAX_TAG_CHARS} characters",
        )
    return cleaned


def truncate_text(text: str, limit: int = MAX_READ_CHARS) -> tuple[str, bool]:
    """Truncate text cleanly to at most limit characters."""
    if len(text) <= limit:
        return text, False
    marker = "\n...[truncated]"
    if limit <= len(marker):
        return text[:limit], True
    return text[: limit - len(marker)] + marker, True
