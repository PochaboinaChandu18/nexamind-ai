"""
Unit tests for citation schemas.
Tests CitationMetadata, CitationStatus, CitationSource, and helper functions.
"""

from src.schemas.citations import (
    ChatMessageWithCitations,
    CitationMetadata,
    CitationSource,
    CitationStatus,
    CitationSummary,
    CitedText,
    SearchResultWithCitations,
    create_citation_from_document,
    create_citation_from_search_result,
    merge_citations,
)


def test_citation_source_values():
    """Test CitationSource enum values."""
    assert CitationSource.WEB_SEARCH.value == "web_search"
    assert CitationSource.DOCUMENT.value == "document"
    assert CitationSource.KNOWLEDGE_BASE.value == "knowledge_base"
    assert CitationSource.USER_PROVIDED.value == "user_provided"
    assert CitationSource.LLM_KNOWLEDGE.value == "llm_knowledge"


def test_citation_status_values():
    """Test CitationStatus enum values."""
    assert CitationStatus.VERIFIED.value == "verified"
    assert CitationStatus.UNVERIFIED.value == "unverified"
    assert CitationStatus.ESTIMATED.value == "estimated"


def test_citation_metadata_creation():
    """Test creating CitationMetadata with defaults."""
    citation = CitationMetadata(
        source=CitationSource.WEB_SEARCH,
        source_id="search_1",
        title="Test Title",
    )
    assert citation.source == CitationSource.WEB_SEARCH
    assert citation.source_id == "search_1"
    assert citation.title == "Test Title"
    assert citation.url is None
    assert citation.snippet is None
    assert citation.status == CitationStatus.UNVERIFIED
    assert citation.relevance_score is None
    assert citation.metadata == {}


def test_citation_metadata_to_dict():
    """Test CitationMetadata.to_dict() serialization."""
    citation = CitationMetadata(
        source=CitationSource.WEB_SEARCH,
        source_id="search_1",
        title="Test Title",
        url="https://example.com",
        snippet="A snippet",
        status=CitationStatus.VERIFIED,
        relevance_score=0.9,
        metadata={"key": "value"},
    )
    d = citation.to_dict()
    assert d["source"] == "web_search"
    assert d["source_id"] == "search_1"
    assert d["title"] == "Test Title"
    assert d["url"] == "https://example.com"
    assert d["snippet"] == "A snippet"
    assert d["status"] == "verified"
    assert d["relevance_score"] == 0.9
    assert d["metadata"] == {"key": "value"}


def test_cited_text_add_citation():
    """Test adding citations to CitedText."""
    cited = CitedText(text="Some text")
    citation = CitationMetadata(
        source=CitationSource.WEB_SEARCH,
        source_id="s1",
        title="Source 1",
    )
    cited.add_citation(citation)
    assert len(cited.citations) == 1
    assert cited.citations[0].source_id == "s1"


def test_cited_text_remove_citation():
    """Test removing citations from CitedText."""
    cited = CitedText(text="Some text")
    c1 = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s1", title="S1")
    c2 = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s2", title="S2")
    cited.add_citation(c1)
    cited.add_citation(c2)
    assert len(cited.citations) == 2
    cited.remove_citation("s1")
    assert len(cited.citations) == 1
    assert cited.citations[0].source_id == "s2"


def test_chat_message_with_citations():
    """Test ChatMessageWithCitations."""
    msg = ChatMessageWithCitations(role="assistant", content="Hello")
    assert msg.role == "assistant"
    assert msg.content == "Hello"
    assert msg.citations == []
    assert msg.attributed_sources is False

    citation = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s1", title="S1")
    msg2 = msg.with_citations([citation])
    assert len(msg2.citations) == 1
    assert msg2.role == msg.role
    assert msg2.content == msg.content


def test_search_result_with_citations():
    """Test SearchResultWithCitations."""
    sr = SearchResultWithCitations(title="Title", url="https://example.com", content="Content")
    citation = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s1", title="S1")
    sr.add_citation(citation)
    assert len(sr.citations) == 1


def test_citation_summary():
    """Test CitationSummary."""
    summary = CitationSummary()
    assert summary.total_citations == 0
    assert summary.verified_citations == 0
    assert summary.source_types == {}
    assert summary.urls == []

    summary.total_citations = 2
    summary.verified_citations = 1
    summary.add_source_type("web_search", 2)
    summary.add_url("https://example.com")
    summary.add_url("https://example.com")  # duplicate

    assert summary.source_types["web_search"] == 2
    assert len(summary.urls) == 1


def test_create_citation_from_search_result():
    """Test creating citation from search result."""
    from src.services.web_search import SearchResult

    result = SearchResult(title="Test Title", url="https://example.com", content="Test content")
    citation = create_citation_from_search_result(result, "search_1")

    assert citation.source == CitationSource.WEB_SEARCH
    assert citation.source_id == "search_1"
    assert citation.title == "Test Title"
    assert citation.url == "https://example.com"
    assert citation.snippet == "Test content"
    assert citation.status == CitationStatus.UNVERIFIED


def test_create_citation_from_search_result_truncates_snippet():
    """Test that snippet is truncated to 200 chars."""
    from src.services.web_search import SearchResult

    long_content = "A" * 300
    result = SearchResult(title="Title", url="https://example.com", content=long_content)
    citation = create_citation_from_search_result(result, "s1")
    assert len(citation.snippet) == 200


def test_create_citation_from_document():
    """Test creating citation from document."""
    citation = create_citation_from_document("doc_1", "Document Title", "https://example.com/doc")
    assert citation.source == CitationSource.DOCUMENT
    assert citation.source_id == "doc_1"
    assert citation.title == "Document Title"
    assert citation.url == "https://example.com/doc"
    assert citation.status == CitationStatus.UNVERIFIED


def test_merge_citations():
    """Test merging citations removes duplicates by source_id."""
    c1 = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s1", title="S1")
    c2 = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s2", title="S2")
    c3 = CitationMetadata(source=CitationSource.WEB_SEARCH, source_id="s1", title="S1 dup")

    merged = merge_citations([c1, c2], [c3])
    assert len(merged) == 2
    source_ids = {c.source_id for c in merged}
    assert source_ids == {"s1", "s2"}


def test_merge_citations_empty():
    """Test merging empty lists."""
    merged = merge_citations([], [])
    assert merged == []


def test_citation_metadata_access_date():
    """Test CitationMetadata with access_date."""
    citation = CitationMetadata(
        source=CitationSource.WEB_SEARCH,
        source_id="s1",
        title="Title",
        access_date="2024-01-01",
    )
    d = citation.to_dict()
    assert d["access_date"] == "2024-01-01"
