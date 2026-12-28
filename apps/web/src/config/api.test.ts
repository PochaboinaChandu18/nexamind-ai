import { describe, it, expect } from 'vitest';
import { API_BASE_URL, DEFAULT_API_BASE_URL, buildApiUrl } from './api';

describe('API config', () => {
  it('exports a non-empty API_BASE_URL', () => {
    expect(typeof API_BASE_URL).toBe('string');
    expect(API_BASE_URL.length).toBeGreaterThan(0);
  });

  it('falls back to the default localhost URL when env is unset', () => {
    expect(API_BASE_URL).toBe(DEFAULT_API_BASE_URL);
  });

  it('buildApiUrl joins base and path with a leading slash', () => {
    expect(buildApiUrl('/auth/login')).toBe(`${API_BASE_URL}/auth/login`);
    expect(buildApiUrl('health')).toBe(`${API_BASE_URL}/health`);
  });
});
