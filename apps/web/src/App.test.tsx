import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import App from './App';
import { resetAuthState } from './contexts/AuthContext';

// Mock fetch for API calls
(globalThis as any).fetch = vi.fn();

describe('App', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Reset window access token mock
    delete (globalThis as any).__access_token__;
  });

  afterEach(() => {
    // Reset the singleton refreshPromise between tests
    resetAuthState();
  });

  it('renders the application title', () => {
    render(<App />);
    expect(screen.getByText('NexaMind AI')).toBeInTheDocument();
  });

  it('renders the phase indicator', () => {
    render(<App />);
    expect(
      screen.getByText('Phase 5 — Chat, Web Search, Citations & Document Upload')
    ).toBeInTheDocument();
  });

  it('renders the API base URL', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/http:\/\/localhost:8000\/api\/v1/)).toBeInTheDocument();
    });
  });

  it('displays auth security info when no user', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Access tokens stored in memory only/)).toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByText(/Refresh tokens in HttpOnly cookies/)).toBeInTheDocument();
    });
  });

  it('shows loading state when fetching user', async () => {
    // Mock initial auth check loading
    ((globalThis as any).fetch as any).mockImplementationOnce(
      () =>
        new Promise(() => {
          /* never resolves - simulates loading */
        })
    );

    render(<App />);
    expect(screen.getByText('Loading authentication...')).toBeInTheDocument();
  });

  it('displays error message on authentication failure', async () => {
    ((globalThis as any).fetch as any).mockResolvedValue({
      ok: false,
      status: 401,
    });

    render(<App />);
    // After initial check fails, should show the unauthenticated state
    await waitFor(() => {
      expect(screen.getByText(/Error:/)).toBeInTheDocument();
    });
  });
});
