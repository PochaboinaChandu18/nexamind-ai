/**
 * Web search service for NexaMind AI
 * Provides search functionality via the backend web search endpoint.
 */

import { authRequest } from './auth';

export interface SearchResult {
  title: string;
  url?: string;
  snippet?: string;
}

export interface SearchResponse {
  results: SearchResult[];
  message?: string;
}

/**
 * Perform a web search using DuckDuckGo instant answer API.
 * Returns results along with an optional message (for errors or informational messages).
 * Requires authentication.
 */
export async function webSearch(
  query: string
): Promise<{ results: SearchResult[]; message?: string }> {
  if (!query || !query.trim()) {
    throw new Error('Search query must not be empty');
  }

  const res = await authRequest(`/chat/search?q=${encodeURIComponent(query.trim())}`);

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || `Search failed: ${res.status}`);
  }

  const data: SearchResponse = await res.json();

  return { results: data.results || [], message: data.message };
}

/**
 * Perform a web search and return results with error handling.
 * Returns empty array instead of throwing on error.
 */
export async function webSearchSafe(
  query: string
): Promise<{ results: SearchResult[]; message?: string }> {
  try {
    return await webSearch(query);
  } catch (error) {
    console.error('Web search error:', error);
    return { results: [], message: error instanceof Error ? error.message : 'Search failed' };
  }
}
