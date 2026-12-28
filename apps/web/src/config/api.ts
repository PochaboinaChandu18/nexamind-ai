/**
 * Centralized API base URL configuration for NexaMind AI.
 *
 * The base URL is sourced from the VITE_API_BASE_URL environment variable
 * (validated at build time by Vite). When unset (e.g. local development),
 * it falls back to the default localhost backend URL.
 *
 * In a production build, VITE_API_BASE_URL MUST be set. Silently falling
 * back to localhost in production would make every API call hit the user's
 * own machine, so we fail loudly instead.
 */

export const DEFAULT_API_BASE_URL = 'http://localhost:8000/api/v1';

function normalizeBaseUrl(value: string | undefined): string {
  const trimmed = (value ?? '').trim();
  if (trimmed !== '') {
    return trimmed.replace(/\/+$/, '');
  }
  // Only allow the localhost fallback in development mode.
  if (import.meta.env.DEV) {
    return DEFAULT_API_BASE_URL;
  }
  throw new Error(
    'VITE_API_BASE_URL is required for production builds. ' +
      'Set it in the Cloudflare Pages build environment.'
  );
}

export const API_BASE_URL: string = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL);

export function buildApiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}
