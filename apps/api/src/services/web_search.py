"""
Web search integration for NexaMind-AI.

Provides a clean, reusable web search interface using only stdlib components.
Uses DuckDuckGo's instant answer API which requires no API key.
Handles unavailable providers, timeouts, rate limits and errors gracefully.
"""

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, cast

logger = logging.getLogger(__name__)

# DuckDuckGo instant answer API endpoint (free, no API key required)
DDG_INSTANT_API = "https://api.duckduckgo.com/"


class SearchResult:
    """Represents a single search result with title, URL and snippet."""

    __slots__ = ("title", "url", "content", "rating")

    def __init__(self, title: str, url: str, content: str = "", rating: str = "none"):
        self.title = title
        self.url = url
        self.content = content
        self.rating = rating

    def __repr__(self) -> str:
        return f"SearchResult(title={self.title!r}, url={self.url!r})"


class WebSearchError(Exception):
    """Base exception for web search errors."""

    pass


class SearchTimeoutError(WebSearchError):
    """Raised when search times out."""

    pass


class NoResultsError(WebSearchError):
    """Raised when no search results are found."""

    pass


class RateLimitError(WebSearchError):
    """Raised when rate limit is hit."""

    pass


class WebSearchClient:
    """
    Web search client using DuckDuckGo instant answers.

    Features:
    - No API key required (free via DuckDuckGo)
    - Configurable timeout and retry policy
    - Rate limiting with configurable delay between requests
    - Graceful degradation on errors
    - Returns structured SearchResult objects
    """

    # Default configuration
    DEFAULT_TIMEOUT = 10.0  # seconds
    DEFAULT_MAX_RETRIES = 2
    DEFAULT_MIN_DELAY = 0.5  # minimum seconds between requests
    DEFAULT_MAX_DELAY = 3.0  # maximum seconds between requests

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        min_delay: float = DEFAULT_MIN_DELAY,
        max_delay: float = DEFAULT_MAX_DELAY,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.min_delay = min_delay
        self.max_delay = max_delay
        self._last_request_time = 0.0

    def _rate_limit(self) -> None:
        """Enforce minimum delay between requests to avoid rate limiting."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.min_delay:
            sleep_time = self.min_delay - elapsed
            logger.debug(f"Rate limiting: sleeping {sleep_time:.2f}s")
            time.sleep(sleep_time)
        self._last_request_time = time.time()

    def _ddg_request(self, query: str, max_retries: int | None = None) -> dict[str, Any]:
        """
        Make a request to DuckDuckGo instant answer API.

        Args:
            query: Search query string
            max_retries: Maximum retry attempts (uses self.max_retries if None)

        Returns:
            Parsed JSON response from DDG API

        Raises:
            SearchTimeoutError: If request times out
            WebSearchError: For other API errors
            RateLimitError: If rate limit is hit
        """
        if max_retries is None:
            max_retries = self.max_retries

        params = {
            "q": query,
            "format": "json",
            "no_redirect": "1",
            "no_html": "1",
        }

        url = DDG_INSTANT_API + "?" + urllib.parse.urlencode(params)

        for attempt in range(max_retries + 1):
            try:
                self._rate_limit()

                request = urllib.request.Request(url)
                # Set a reasonable user agent
                request.add_header("User-Agent", "NexaMind-AI/1.0")

                logger.debug(f"DDG search request: {query[:80]}")
                response = urllib.request.urlopen(request, timeout=self.timeout)
                data = response.read().decode("utf-8")
                result: dict[str, Any] = cast(dict[str, Any], json.loads(data))
                return result

            except urllib.error.HTTPError as e:
                if e.code == 429:
                    if attempt < max_retries:
                        # Exponential backoff
                        backoff = min(self.min_delay * (2**attempt), self.max_delay)
                        logger.warning(f"Rate limited (429), backing off {backoff:.1f}s")
                        time.sleep(backoff)
                        continue
                    raise RateLimitError("DuckDuckGo rate limit exceeded") from None
                elif e.code in (500, 502, 503, 504):
                    if attempt < max_retries:
                        backoff = min(self.min_delay * (2**attempt), self.max_delay)
                        logger.warning(f"DDG server error {e.code}, retrying {backoff:.1f}s")
                        time.sleep(backoff)
                        continue
                    raise WebSearchError(f"DuckDuckGo API error: {e}") from None
                else:
                    if attempt < max_retries:
                        time.sleep(self.min_delay)
                        continue
                    raise WebSearchError(f"DuckDuckGo HTTP error: {e}") from None

            except urllib.error.URLError as e:
                if attempt < max_retries:
                    time.sleep(self.min_delay)
                    continue
                raise SearchTimeoutError(f"DuckDuckGo request failed: {e}") from None

            except json.JSONDecodeError as e:
                if attempt < max_retries:
                    time.sleep(self.min_delay)
                    continue
                raise WebSearchError(f"Failed to parse DDG response: {e}") from None

            except Exception as e:
                if attempt < max_retries:
                    time.sleep(self.min_delay)
                    continue
                raise WebSearchError(f"Unexpected search error: {e}") from None

        raise SearchTimeoutError(f"DuckDuckGo search failed after {max_retries + 1} attempts")

    def search(
        self,
        query: str,
        max_results: int = 5,
        timeout: float | None = None,
    ) -> list[SearchResult]:
        """
        Perform a web search and return results.

        Args:
            query: Search query string
            max_results: Maximum number of results to return
            timeout: Override default timeout for this request

        Returns:
            List of SearchResult objects

        Raises:
            NoResultsError: If no results found
            SearchTimeoutError: If search times out
            RateLimitError: If rate limit is hit
        """
        if not query or not query.strip():
            raise ValueError("Search query must not be empty")

        result = self._ddg_request(query, max_retries=self.max_retries)
        results: list[SearchResult] = []

        # Extract relevant fields from DDG response
        # DDG instant answer may contain: Abstract, AbstractText, Definition, DefinitionURL, etc.
        abstract = result.get("Abstract")
        abstract_text = result.get("AbstractText")
        definition = result.get("Definition")
        result.get("DefinitionURL")
        related = result.get("RelatedTopics", [])

        # Use Abstract/AbstractText as primary content if available
        content = abstract or abstract_text or definition or ""

        # Build title from the query or DDG response
        title = result.get("Title", query)

        # Add the main result if we have content
        if content or title:
            results.append(
                SearchResult(
                    title=title or query,
                    url=result.get("AbstractURL", ""),
                    content=content[:500] if content else "",  # truncate to 500 chars
                    rating="none",
                )
            )

        # Parse RelatedTopics for additional results
        for topic in related[: max_results - 1]:
            if isinstance(topic, dict):
                topic_title = topic.get("Text", "")
                topic_url = topic.get("FirstURL", "")
                if topic_title and topic_url:
                    results.append(
                        SearchResult(
                            title=topic_title,
                            url=topic_url,
                            content="",
                            rating="none",
                        )
                    )

        # Remove duplicates by URL
        seen_urls = set()
        unique_results = []
        for r in results:
            if r.url and r.url not in seen_urls:
                seen_urls.add(r.url)
                unique_results.append(r)

        # If no results found, raise NoResultsError
        if not unique_results:
            raise NoResultsError(f"No search results found for query: {query[:100]}")

        # Sort by relevance (title match first, then by content length)
        unique_results.sort(
            key=lambda r: (r.title != query.split()[0] if query else False, -len(r.content))
        )

        return unique_results[:max_results]

    def close(self) -> None:
        """Close any open resources. Currently a no-op for stdlib-based client."""
        pass
