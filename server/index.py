"""Markdown corpus parser, heading-section chunker, and pure-Python BM25 index."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yaml

_FRONT_MATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
_NON_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    """Convert a heading string into a URL-safe section slug."""
    slug = _NON_SLUG_RE.sub("-", text.lower()).strip("-")
    return slug or "section"


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase words and split hyphenated/underscored terms."""
    tokens: list[str] = []
    for match in _TOKEN_RE.finditer(text.lower()):
        tok = match.group(0)
        tokens.append(tok)
        if "-" in tok or "_" in tok:
            for part in re.split(r"[-_]+", tok):
                if part:
                    tokens.append(part)
    return tokens


@dataclass(frozen=True)
class Chunk:
    """One heading-bounded section of a Markdown document."""

    chunk_id: str
    doc_id: str
    title: str
    section: str
    heading: str
    level: int
    tags: tuple[str, ...]
    updated: str
    text: str


@dataclass(frozen=True)
class Document:
    """Parsed Markdown document with front matter and ordered chunks."""

    doc_id: str
    title: str
    tags: tuple[str, ...]
    updated: str
    chunks: tuple[Chunk, ...]


@dataclass(frozen=True)
class SearchHit:
    """Single ranked BM25 search hit."""

    chunk_id: str
    doc_id: str
    title: str
    section: str
    score: float
    snippet: str


def _parse_front_matter(raw: str, fallback_title: str) -> tuple[dict, str]:
    match = _FRONT_MATTER_RE.match(raw)
    if not match:
        return {"title": fallback_title, "tags": ["public"], "updated": ""}, raw
    meta_raw = match.group(1)
    body = raw[match.end() :]
    parsed = yaml.safe_load(meta_raw) or {}
    if not isinstance(parsed, dict):
        parsed = {}
    return parsed, body


def _normalize_tags(raw_tags: object) -> tuple[str, ...]:
    if isinstance(raw_tags, str):
        tags = [t.strip().lower() for t in raw_tags.split(",") if t.strip()]
    elif isinstance(raw_tags, Iterable):
        tags = [str(t).strip().lower() for t in raw_tags if str(t).strip()]
    else:
        tags = []
    return tuple(dict.fromkeys(tags)) or ("public",)


def _split_heading_sections(body: str) -> list[tuple[str, int, str]]:
    """Split Markdown body by ATX headings while ignoring headings inside fenced code."""
    sections: list[tuple[str, int, str]] = []
    current_heading = "Overview"
    current_level = 1
    current_lines: list[str] = []
    in_fence = False

    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            current_lines.append(line)
            continue

        if not in_fence:
            heading_match = _HEADING_RE.match(line)
            if heading_match:
                prior_text = "\n".join(current_lines).strip()
                if prior_text:
                    sections.append((current_heading, current_level, prior_text))
                current_level = len(heading_match.group(1))
                current_heading = heading_match.group(2).strip()
                current_lines = [line]
                continue
        current_lines.append(line)

    tail_text = "\n".join(current_lines).strip()
    if tail_text or not sections:
        sections.append((current_heading, current_level, tail_text))
    return sections


def parse_markdown_document(path: Path) -> Document:
    """Parse one Markdown file into a Document with deterministic chunk IDs."""
    doc_id = path.stem
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_front_matter(raw, fallback_title=doc_id.replace("-", " ").title())
    title = str(meta.get("title") or doc_id).strip()
    tags = _normalize_tags(meta.get("tags"))
    updated = str(meta.get("updated") or "").strip()

    raw_sections = _split_heading_sections(body)
    slug_counts: dict[str, int] = {}
    chunks: list[Chunk] = []

    for heading, level, text in raw_sections:
        base_slug = slugify(heading)
        count = slug_counts.get(base_slug, 0) + 1
        slug_counts[base_slug] = count
        section_slug = base_slug if count == 1 else f"{base_slug}-{count}"
        chunk_id = f"{doc_id}#{section_slug}"
        chunks.append(
            Chunk(
                chunk_id=chunk_id,
                doc_id=doc_id,
                title=title,
                section=section_slug,
                heading=heading,
                level=level,
                tags=tags,
                updated=updated,
                text=text,
            )
        )

    return Document(
        doc_id=doc_id,
        title=title,
        tags=tags,
        updated=updated,
        chunks=tuple(chunks),
    )


def _make_snippet(text: str, query_tokens: set[str], max_len: int = 220) -> str:
    """Extract a concise snippet around the first matching query term."""
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean

    lower = clean.lower()
    best_pos = 0
    for tok in query_tokens:
        idx = lower.find(tok)
        if idx != -1:
            best_pos = max(0, idx - 50)
            break

    snippet = clean[best_pos : best_pos + max_len].strip()
    if best_pos > 0:
        snippet = "..." + snippet
    if best_pos + max_len < len(clean):
        snippet = snippet.rstrip() + "..."
    return snippet


class DocsIndex:
    """In-memory BM25 index over Markdown heading chunks built at startup."""

    def __init__(
        self,
        documents: Iterable[Document],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._k1 = k1
        self._b = b
        self._docs: dict[str, Document] = {}
        self._chunks: list[Chunk] = []
        self._chunk_by_id: dict[str, Chunk] = {}
        self._doc_freqs: Counter[str] = Counter()
        self._term_freqs: list[Counter[str]] = []
        self._doc_lengths: list[int] = []

        for doc in sorted(documents, key=lambda d: d.doc_id):
            self._docs[doc.doc_id] = doc
            for chunk in doc.chunks:
                self._chunks.append(chunk)
                self._chunk_by_id[chunk.chunk_id] = chunk
                # Boost title and heading tokens lightly so topical headings rank cleanly.
                tokens = (
                    tokenize(chunk.title) * 2
                    + tokenize(chunk.heading) * 2
                    + tokenize(" ".join(chunk.tags))
                    + tokenize(chunk.text)
                )
                tf = Counter(tokens)
                self._term_freqs.append(tf)
                self._doc_lengths.append(len(tokens))
                for term in tf:
                    self._doc_freqs[term] += 1

        self._num_chunks = len(self._chunks)
        self._avg_len = (
            sum(self._doc_lengths) / self._num_chunks if self._num_chunks else 1.0
        )

    @classmethod
    def from_directory(cls, corpus_dir: Path) -> "DocsIndex":
        """Load and index all *.md files under corpus_dir."""
        if not corpus_dir.exists():
            return cls([])
        docs = [
            parse_markdown_document(path)
            for path in sorted(corpus_dir.glob("*.md"))
            if path.is_file()
        ]
        return cls(docs)

    @property
    def document_count(self) -> int:
        return len(self._docs)

    @property
    def chunk_count(self) -> int:
        return self._num_chunks

    def _is_visible(self, tags: tuple[str, ...], allowed_tags: set[str] | None) -> bool:
        if allowed_tags is None:
            return True
        return bool(set(tags) & allowed_tags)

    def search(
        self,
        query: str,
        *,
        k: int = 5,
        allowed_tags: set[str] | None = None,
        tag_filter: set[str] | None = None,
    ) -> list[SearchHit]:
        """Rank visible chunks with BM25; visibility is filtered before ranking."""
        query_tokens = tokenize(query)
        if not query_tokens or self._num_chunks == 0:
            return []

        unique_q = list(dict.fromkeys(query_tokens))
        q_set = set(unique_q)
        scored: list[tuple[float, Chunk]] = []

        for idx, chunk in enumerate(self._chunks):
            # Filter before ranking so forbidden chunks never influence top-k or snippets.
            if not self._is_visible(chunk.tags, allowed_tags):
                continue
            if tag_filter and not (set(chunk.tags) & tag_filter):
                continue

            tf = self._term_freqs[idx]
            dl = self._doc_lengths[idx]
            score = 0.0
            for term in unique_q:
                freq = tf.get(term, 0)
                if freq == 0:
                    continue
                df = self._doc_freqs.get(term, 0)
                idf = math.log(1.0 + (self._num_chunks - df + 0.5) / (df + 0.5))
                denom = freq + self._k1 * (1.0 - self._b + self._b * (dl / self._avg_len))
                score += idf * ((freq * (self._k1 + 1.0)) / denom)

            if score > 0.0:
                scored.append((score, chunk))

        scored.sort(key=lambda item: (-item[0], item[1].chunk_id))
        return [
            SearchHit(
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                title=chunk.title,
                section=chunk.section,
                score=round(score, 4),
                snippet=_make_snippet(chunk.text, q_set),
            )
            for score, chunk in scored[:k]
        ]

    def get_document(
        self, doc_id: str, *, allowed_tags: set[str] | None = None
    ) -> Document | None:
        """Return a document only if it exists and is visible to allowed_tags."""
        doc = self._docs.get(doc_id)
        if doc is None or not self._is_visible(doc.tags, allowed_tags):
            return None
        return doc

    def get_chunk(
        self,
        doc_id: str,
        section: str,
        *,
        allowed_tags: set[str] | None = None,
    ) -> Chunk | None:
        """Return a chunk by doc_id and section slug (or full chunk_id) if visible."""
        doc = self.get_document(doc_id, allowed_tags=allowed_tags)
        if doc is None:
            return None
        target = section.strip().lower()
        if target.startswith(f"{doc_id.lower()}#"):
            target = target.split("#", 1)[1]
        for chunk in doc.chunks:
            if chunk.section == target:
                return chunk
        return None

    def list_documents(
        self,
        *,
        allowed_tags: set[str] | None = None,
        tag_filter: str | None = None,
    ) -> list[Document]:
        """List visible documents, optionally filtered by a tag."""
        tag_norm = tag_filter.strip().lower() if tag_filter else None
        visible: list[Document] = []
        for doc in sorted(self._docs.values(), key=lambda d: d.doc_id):
            if not self._is_visible(doc.tags, allowed_tags):
                continue
            if tag_norm and tag_norm not in doc.tags:
                continue
            visible.append(doc)
        return visible
