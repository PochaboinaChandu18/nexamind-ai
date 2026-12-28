/**
 * Authentication service helpers for NexaMind AI
 *
 * Security Architecture:
 * - Access tokens are stored in React context (memory only)
 * - Refresh tokens are stored in HttpOnly cookies (JS-inaccessible)
 * - All requests use credentials: "include" for cookie support
 */

import { API_BASE_URL } from '../config/api';

/** User profile type */
export interface User {
  id: string;
  email: string;
  name?: string | null;
  created_at?: string;
  updated_at?: string;
}

type AccessTokenWindow = Window & { __access_token__?: string | null };

/** Single-flight refresh to prevent concurrent refresh requests */
let refreshPromise: Promise<boolean> | null = null;

/** Reset the refresh promise singleton - for testing purposes */
export const resetAuthState = (): void => {
  refreshPromise = null;
};

/**
 * Get current access token from memory
 * Access tokens are NEVER stored in browser storage
 */
export const getAccessToken = (): string | null => {
  return (window as AccessTokenWindow).__access_token__ || null;
};

/**
 * Store access token in memory only
 */
export const setAccessToken = (token: string): void => {
  (window as AccessTokenWindow).__access_token__ = token;
};

/**
 * Clear access token from memory
 */
export const clearAccessToken = (): void => {
  delete (window as AccessTokenWindow).__access_token__;
};

/**
 * Refresh access token using refresh token from HttpOnly cookie
 */
export const refreshAccessToken = async (): Promise<boolean> => {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async (): Promise<boolean> => {
    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: 'POST',
        credentials: 'include', // Required for HttpOnly cookie with SameSite=None
      });

      if (!response.ok) {
        return false;
      }

      const data = (await response.json()) as { access_token?: string };
      setAccessToken(data.access_token ?? '');
      return true;
    } catch (error) {
      console.error('Token refresh failed:', error);
      return false;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
};

/**
 * Login - sets HttpOnly cookie, access token goes to memory
 */
export const loginRequest = async (email: string, password: string): Promise<boolean> => {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: 'POST',
    credentials: 'include', // Required for HttpOnly cookie
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ email, password }),
  });

  if (!response.ok) {
    return false;
  }

  const data = (await response.json()) as { access_token?: string };
  setAccessToken(data.access_token ?? '');
  return true;
};

/**
 * Register - creates account, sets HttpOnly cookie, access token goes to memory
 */
export const registerRequest = async (
  email: string,
  password: string,
  name?: string
): Promise<boolean> => {
  const response = await fetch(`${API_BASE_URL}/auth/register`, {
    method: 'POST',
    credentials: 'include', // Required for HttpOnly cookie
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ email, password, name }),
  });

  if (!response.ok) {
    return false;
  }

  const data = (await response.json()) as { access_token?: string };
  setAccessToken(data.access_token ?? '');
  return true;
};

/**
 * Logout - clears refresh token cookie
 */
export const logoutRequest = async (): Promise<void> => {
  clearAccessToken();

  try {
    await fetch(`${API_BASE_URL}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
    });
  } catch (error) {
    console.error('Logout error:', error);
  }
};

/**
 * Get user profile
 */
export const getProfile = async (): Promise<User | null> => {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    method: 'GET',
    credentials: 'include',
    headers: {
      Authorization: `Bearer ${getAccessToken()}`,
    },
  });

  if (!response.ok) {
    return null;
  }

  return (await response.json()) as User;
};
