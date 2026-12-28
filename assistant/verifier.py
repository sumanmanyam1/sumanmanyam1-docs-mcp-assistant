"""Deterministic citation verifier and per-request chunk registry (R5.2, R5.4, ADR-002)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Iterable

_CITATION_RE = re.compile(r"\[([a-zA-Z0-9][a-zA-Z0-9._-]*#[a-zA-Z0-9][a-zA-Z0-9._-]*)\]")
_UNKNOWN_PREFIX_RE = re.compile(r"^\s*UNKNOWN:")


def extract_citations(text: str) -> list[str]:
    """Extract unique [doc-id#section] citation identifiers in order of appearance."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _CITATION_RE.finditer(text):
        cid = match.group(1)
        if cid not in seen:
            seen.add(cid)
            ordered.append(cid)
    return ordered


def is_unknown_response(text: str) -> bool:
    """Return True when the model reports no relevant documentation exists."""
    return bool(_UNKNOWN_PREFIX_RE.match(text or ""))


@dataclass
class SeenChunkRegistry:
    """Per-request registry tracking chunk IDs actually read via read_doc."""

    _chunks: set[str] = field(default_factory=set)

    def record_from_tool_result(self, tool_name: str, result_text: str) -> str | None:
        """Parse a read_doc tool payload and register its chunk_id if valid."""
        normalized_name = tool_name.lower()
        if not (
            normalized_name == "read_doc"
            or normalized_name.endswith("_read_doc")
        ):
            return None
        try:
            payload = json.loads(result_text)
        except (TypeError, ValueError):
            return None
        if not isinstance(payload, dict) or "error" in payload:
            return None
        if payload.get("mode") != "section":
            return None
        chunk_id = payload.get("chunk_id")
        if isinstance(chunk_id, str) and "#" in chunk_id:
            self._chunks.add(chunk_id)
            return chunk_id
        return None

    def add(self, chunk_id: str) -> None:
        if isinstance(chunk_id, str) and "#" in chunk_id:
            self._chunks.add(chunk_id)

    @property
    def chunk_ids(self) -> frozenset[str]:
        return frozenset(self._chunks)


@dataclass(frozen=True)
class VerificationResult:
    """Outcome of deterministic citation verification."""

    ok: bool
    status: str  # "verified" | "unverified" | "unknown"
    citations: tuple[str, ...]
    invalid_citations: tuple[str, ...]
    reason: str


def verify_answer(
    answer_text: str,
    seen_chunk_ids: Iterable[str],
) -> VerificationResult:
    """Verify every [doc-id#section] citation was read during the current request."""
    seen = set(seen_chunk_ids)
    extracted = extract_citations(answer_text)
    invalid = tuple(cid for cid in extracted if cid not in seen)

    if is_unknown_response(answer_text):
        if invalid:
            return VerificationResult(
                ok=False,
                status="unverified",
                citations=tuple(cid for cid in extracted if cid in seen),
                invalid_citations=invalid,
                reason=f"Unknown response included unread citation(s): {', '.join(invalid)}",
            )
        return VerificationResult(
            ok=True,
            status="unknown",
            citations=(),
            invalid_citations=(),
            reason="No relevant documentation found",
        )

    if not extracted:
        return VerificationResult(
            ok=False,
            status="unverified",
            citations=(),
            invalid_citations=(),
            reason="Answer contains no [doc-id#section] citations",
        )

    if invalid:
        return VerificationResult(
            ok=False,
            status="unverified",
            citations=tuple(cid for cid in extracted if cid in seen),
            invalid_citations=invalid,
            reason=f"Citation(s) not backed by read_doc in this request: {', '.join(invalid)}",
        )

    return VerificationResult(
        ok=True,
        status="verified",
        citations=tuple(extracted),
        invalid_citations=(),
        reason="All citations verified against chunks read in this request",
    )
