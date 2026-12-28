/**
 * Centralized API base URL configuration for NexaMind AI.
 *
 * The base URL is sourced from the VITE_API_BASE_URL environment variable
 * (validated at build time by Vite). When unset (e.g. local development),
 * it falls back to the default localhost backend URL.
 */

export const DEFAULT_API_BASE_URL = 'http://localhost:8000/api/v1';

function normalizeBaseUrl(value: string | undefined): string {
  const trimmed = (value ?? '').trim();
  return trimmed !== '' ? trimmed.replace(/\/+$/, '') : DEFAULT_API_BASE_URL;
}

export const API_BASE_URL: string = normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL);

export function buildApiUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}
