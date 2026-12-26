import { describe, it, expect, vi, beforeEach } from 'vitest';
import { getAccessToken, setAccessToken, clearAccessToken, hasAccessToken } from './auth';

// Mock fetch globally
(globalThis as { fetch?: typeof fetch }).fetch = vi.fn() as typeof fetch;

describe('Auth Service - Token Storage Security', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Reset window access token mock
    delete (globalThis as { __access_token__?: string | null }).__access_token__;
  });

  it('stores access token in window property, not localStorage', () => {
    const token = 'test-access-token';
    setAccessToken(token);

    // Access token should be in window.__access_token__
    expect(getAccessToken()).toBe(token);

    // Verify it's NOT in localStorage or sessionStorage
    expect(localStorage.getItem).not.toHaveBeenCalled();
    expect(sessionStorage.getItem).not.toHaveBeenCalled();
  });

  it('returns null when no access token is set', () => {
    delete (globalThis as { __access_token__?: string | null }).__access_token__;

    expect(getAccessToken()).toBeNull();
  });

  it('clears access token from window property', () => {
    setAccessToken('test-token');
    expect(getAccessToken()).toBe('test-token');

    clearAccessToken();
    expect(getAccessToken()).toBeNull();
  });

  it('hasAccessToken returns correct boolean state', () => {
    expect(hasAccessToken()).toBe(false);

    setAccessToken('token');
    expect(hasAccessToken()).toBe(true);

    clearAccessToken();
    expect(hasAccessToken()).toBe(false);
  });

  it('stores different tokens correctly without overwriting issues', () => {
    setAccessToken('first-token');
    expect(getAccessToken()).toBe('first-token');

    setAccessToken('second-token');
    expect(getAccessToken()).toBe('second-token');
  });
});
