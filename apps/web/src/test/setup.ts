import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Set up window.__access_token__ for auth tests
// This ensures the security implementation is tested correctly
if (typeof window !== 'undefined') {
  (window as any).__access_token__ = undefined;
}

// Mock window.matchMedia
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation(query => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
});

// Mock ResizeObserver
(globalThis as any).ResizeObserver = vi.fn().mockImplementation(() => ({
  observe: vi.fn(),
  unobserve: vi.fn(),
  disconnect: vi.fn(),
}));

// Mock localStorage and sessionStorage
const createStorageMock = () => ({
  getItem: vi.fn(),
  setItem: vi.fn(),
  removeItem: vi.fn(),
  clear: vi.fn(),
});

(Object as any).defineProperty(window, 'localStorage', {
  value: createStorageMock(),
});

(Object as any).defineProperty(window, 'sessionStorage', {
  value: createStorageMock(),
});

// Mock fetch globally if not present
if (!globalThis.fetch) {
  (globalThis as any).fetch = vi.fn();
}
