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

  it('renders the workspace title when authenticated', async () => {
    ((globalThis as { fetch?: typeof fetch }).fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ user: { email: 'test@example.com' }, accessToken: 'test-token' }),
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('NexaMind AI Workspace')).toBeInTheDocument();
    });
  });

  it('shows login form for unauthenticated users', async () => {
    ((globalThis as { fetch?: typeof fetch }).fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 401,
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Login/i })).toBeInTheDocument();
    });
  });

  it('shows register link for unauthenticated users', async () => {
    ((globalThis as { fetch?: typeof fetch }).fetch as ReturnType<typeof vi.fn>).mockResolvedValue({
      ok: false,
      status: 401,
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/No account?/)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Register/i })).toBeInTheDocument();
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
