"""
Unit tests for web search service.
Tests DuckDuckGo instant answer API integration, rate limiting, and error handling.
"""

import json
from unittest.mock import MagicMock, patch

import pytest

from src.services.web_search import (
    NoResultsError,
    RateLimitError,
    SearchResult,
    SearchTimeoutError,
    WebSearchClient,
    WebSearchError,
)


@pytest.fixture
def search_client():
    """Create a web search client for testing."""
    return WebSearchClient(timeout=5.0, max_retries=1, min_delay=0.0, max_delay=0.1)


def test_search_client_initialization():
    """Test that WebSearchClient initializes with default values."""
    client = WebSearchClient()
    assert client.timeout == WebSearchClient.DEFAULT_TIMEOUT
    assert client.max_retries == WebSearchClient.DEFAULT_MAX_RETRIES
    assert client.min_delay == WebSearchClient.DEFAULT_MIN_DELAY


def test_search_client_custom_config():
    """Test that WebSearchClient accepts custom configuration."""
    client = WebSearchClient(timeout=15.0, max_retries=3, min_delay=1.0, max_delay=5.0)
    assert client.timeout == 15.0
    assert client.max_retries == 3
    assert client.min_delay == 1.0
    assert client.max_delay == 5.0


def test_search_empty_query_raises_value_error(search_client):
    """Test that empty query raises ValueError."""
    with pytest.raises(ValueError, match="Search query must not be empty"):
        search_client.search("")
    with pytest.raises(ValueError, match="Search query must not be empty"):
        search_client.search("   ")


def test_search_result_dataclass():
    """Test SearchResult initialization and repr."""
    result = SearchResult(
        title="Test Title", url="https://example.com", content="Test content", rating="high"
    )
    assert result.title == "Test Title"
    assert result.url == "https://example.com"
    assert result.content == "Test content"
    assert result.rating == "high"
    assert "Test Title" in repr(result)


def test_search_result_defaults():
    """Test SearchResult default values."""
    result = SearchResult(title="Title", url="https://example.com")
    assert result.content == ""
    assert result.rating == "none"


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_success_with_abstract(mock_urlopen, search_client):
    """Test successful search with abstract content."""
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        {
            "Abstract": "This is the abstract",
            "AbstractText": "This is the abstract text",
            "AbstractURL": "https://example.com/abstract",
            "Title": "Test Query",
            "RelatedTopics": [],
        }
    ).encode("utf-8")
    mock_urlopen.return_value = mock_response

    results = search_client.search("test query", max_results=5)

    assert len(results) == 1
    assert results[0].title == "Test Query"
    assert results[0].content == "This is the abstract"
    assert results[0].url == "https://example.com/abstract"


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_with_related_topics(mock_urlopen, search_client):
    """Test search returns related topics."""
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        {
            "Abstract": "",
            "AbstractText": "",
            "AbstractURL": "",
            "Title": "Test Query",
            "RelatedTopics": [
                {"Text": "Related topic 1", "FirstURL": "https://example.com/1"},
                {"Text": "Related topic 2", "FirstURL": "https://example.com/2"},
            ],
        }
    ).encode("utf-8")
    mock_urlopen.return_value = mock_response

    results = search_client.search("test query", max_results=5)

    assert len(results) == 2
    assert results[0].url == "https://example.com/1"
    assert results[1].url == "https://example.com/2"


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_no_results_raises_no_results_error(mock_urlopen, search_client):
    """Test that search with no results raises NoResultsError."""
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        {
            "Abstract": "",
            "AbstractText": "",
            "AbstractURL": "",
            "Title": "",
            "RelatedTopics": [],
        }
    ).encode("utf-8")
    mock_urlopen.return_value = mock_response

    with pytest.raises(NoResultsError):
        search_client.search("nonexistent query")


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_timeout_raises_timeout_error(mock_urlopen, search_client):
    """Test that timeout raises SearchTimeoutError."""
    import urllib.error

    mock_urlopen.side_effect = urllib.error.URLError("timeout")

    with pytest.raises(SearchTimeoutError):
        search_client.search("test query")


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_rate_limit_raises_rate_limit_error(mock_urlopen, search_client):
    """Test that 429 response raises RateLimitError after retries."""
    import urllib.error

    mock_urlopen.side_effect = urllib.error.HTTPError(
        url="https://api.duckduckgo.com/",
        code=429,
        msg="Too Many Requests",
        hdrs={},
        fp=None,
    )

    with pytest.raises(RateLimitError):
        search_client.search("test query")


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_max_results_limit(mock_urlopen, search_client):
    """Test that max_results limits returned results."""
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        {
            "Abstract": "Main abstract",
            "AbstractText": "Main abstract text",
            "AbstractURL": "https://example.com/main",
            "Title": "Main Title",
            "RelatedTopics": [
                {"Text": f"Topic {i}", "FirstURL": f"https://example.com/{i}"} for i in range(10)
            ],
        }
    ).encode("utf-8")
    mock_urlopen.return_value = mock_response

    results = search_client.search("test query", max_results=3)
    assert len(results) <= 3


@patch("src.services.web_search.urllib.request.urlopen")
def test_search_deduplicates_by_url(mock_urlopen, search_client):
    """Test that search results are deduplicated by URL."""
    mock_response = MagicMock()
    mock_response.read.return_value = json.dumps(
        {
            "Abstract": "Main abstract",
            "AbstractText": "Main abstract text",
            "AbstractURL": "https://example.com/dup",
            "Title": "Main Title",
            "RelatedTopics": [
                {"Text": "Dup topic", "FirstURL": "https://example.com/dup"},
            ],
        }
    ).encode("utf-8")
    mock_urlopen.return_value = mock_response

    results = search_client.search("test query", max_results=5)
    urls = [r.url for r in results]
    assert len(urls) == len(set(urls))


def test_close_method(search_client):
    """Test that close() is a no-op."""
    # Should not raise
    search_client.close()


def test_web_search_error_hierarchy():
    """Test that all search errors inherit from WebSearchError."""
    assert issubclass(SearchTimeoutError, WebSearchError)
    assert issubclass(NoResultsError, WebSearchError)
    assert issubclass(RateLimitError, WebSearchError)
    assert issubclass(WebSearchError, Exception)
