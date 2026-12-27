"""
Citation and source tracking schemas for NexaMind-AI chat responses.

Provides structured citation metadata that can be attached to chat messages
and search results, enabling source attribution and traceability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.services.web_search import SearchResult


class CitationSource(Enum):
    """Type of source for a citation."""

    WEB_SEARCH = "web_search"
    DOCUMENT = "document"
    KNOWLEDGE_BASE = "knowledge_base"
    USER_PROVIDED = "user_provided"
    LLM_KNOWLEDGE = "llm_knowledge"


class CitationStatus(Enum):
    """Validation status of a citation."""

    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    ESTIMATED = "estimated"


@dataclass
class CitationMetadata:
    """Metadata attached to a citation source."""

    source: CitationSource
    source_id: str
    title: str
    url: str | None = None
    snippet: str | None = None
    access_date: str | None = None
    status: CitationStatus = CitationStatus.UNVERIFIED
    relevance_score: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "source": self.source.value,
            "source_id": self.source_id,
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "access_date": self.access_date,
            "status": self.status.value,
            "relevance_score": self.relevance_score,
            "metadata": self.metadata,
        }


@dataclass
class CitedText:
    """A text segment with attached citations."""

    text: str
    citations: list[CitationMetadata] = field(default_factory=list)

    def add_citation(self, citation: CitationMetadata) -> None:
        """Add a citation to this text segment."""
        self.citations.append(citation)

    def remove_citation(self, citation_id: str) -> bool:
        """Remove a citation by source_id. Returns True if removed."""
        self.citations = [c for c in self.citations if c.source_id != citation_id]
        return len(self.citations) < len(self._get_citations())

    def _get_citations(self) -> list[CitationMetadata]:
        return self.citations


@dataclass
class ChatMessageWithCitations:
    """A chat message with optional citation attachments."""

    role: str  # "user" | "assistant" | "system"
    content: str
    citations: list[CitationMetadata] = field(default_factory=list)
    attributed_sources: bool = False

    def with_citations(self, citations: list[CitationMetadata]) -> ChatMessageWithCitations:
        """Return a new instance with citations attached."""
        return ChatMessageWithCitations(
            role=self.role,
            content=self.content,
            citations=citations,
            attributed_sources=self.attributed_sources,
        )


@dataclass
class SearchResultWithCitations:
    """A web search result with citation metadata."""

    title: str
    url: str
    content: str
    citations: list[CitationMetadata] = field(default_factory=list)

    def add_citation(self, citation: CitationMetadata) -> SearchResultWithCitations:
        """Add a citation to this result."""
        self.citations.append(citation)
        return self


@dataclass
class CitationSummary:
    """Summary of all citations in a response."""

    total_citations: int = 0
    verified_citations: int = 0
    source_types: dict[str, int] = field(default_factory=dict)
    urls: list[str] = field(default_factory=list)

    def add_source_type(self, source_type: str, count: int = 1) -> None:
        """Increment count for a source type."""
        self.source_types[source_type] = self.source_types.get(source_type, 0) + count

    def add_url(self, url: str) -> None:
        """Add a URL to the summary."""
        if url and url not in self.urls:
            self.urls.append(url)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "total_citations": self.total_citations,
            "verified_citations": self.verified_citations,
            "source_types": self.source_types,
            "urls": self.urls,
        }


# Convenience functions


def create_citation_from_search_result(result: SearchResult, source_id: str) -> CitationMetadata:
    """Create a CitationMetadata from a SearchResult."""
    return CitationMetadata(
        source=CitationSource.WEB_SEARCH,
        source_id=source_id,
        title=result.title,
        url=result.url,
        snippet=result.content[:200] if result.content else None,
        status=CitationStatus.UNVERIFIED,
    )


def create_citation_from_document(
    doc_id: str, title: str, url: str | None = None
) -> CitationMetadata:
    """Create a CitationMetadata from a document source."""
    return CitationMetadata(
        source=CitationSource.DOCUMENT,
        source_id=doc_id,
        title=title,
        url=url,
        status=CitationStatus.UNVERIFIED,
    )


def merge_citations(*citation_lists: list[CitationMetadata]) -> list[CitationMetadata]:
    """Merge multiple lists of citations, removing duplicates by source_id."""
    seen: set = set()
    merged: list[CitationMetadata] = []
    for citations in citation_lists:
        for citation in citations:
            if citation.source_id not in seen:
                seen.add(citation.source_id)
                merged.append(citation)
    return merged
