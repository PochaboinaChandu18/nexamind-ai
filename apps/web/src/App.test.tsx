import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import App from './App';
import { resetAuthState } from './contexts/authService';

// Mock fetch for API calls
(globalThis as { fetch?: typeof fetch }).fetch = vi.fn() as typeof fetch;

describe('App', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    // Reset window access token mock
    delete (globalThis as { __access_token__?: string | null }).__access_token__;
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
    (
      (globalThis as { fetch?: typeof fetch }).fetch as ReturnType<typeof vi.fn>
    ).mockImplementationOnce(
      () =>
        new Promise(() => {
          /* never resolves - simulates loading */
        })
    );

    render(<App />);
    expect(screen.getByText('Loading authentication...')).toBeInTheDocument();
  });

  it('treats missing refresh cookie 401 as unauthenticated state', async () => {
    ((globalThis as { fetch?: typeof fetch }).fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 401,
    });

    render(<App />);
    // Missing refresh cookie is normal unauthenticated state — no error shown
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Login/i })).toBeInTheDocument();
    });
  });

  it('shows login form after loading finishes for unauthenticated user', async () => {
    ((globalThis as { fetch?: typeof fetch }).fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 401,
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.queryByText('Loading authentication...')).not.toBeInTheDocument();
    });
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Login/i })).toBeInTheDocument();
    });
  });
});
