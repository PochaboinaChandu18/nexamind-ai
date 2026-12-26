/**
 * Authentication Context for NexaMind AI
 *
 * Security Architecture:
 * - Access tokens are stored in React context (memory only)
 * - Refresh tokens are stored in HttpOnly cookies (JS-inaccessible)
 * - All requests use credentials: "include" for cookie support
 */

import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';

const API_BASE_URL = 'http://localhost:8000/api/v1';

/** User profile type */
interface User {
  id: string;
  email: string;
  name?: string | null;
  created_at?: string;
  updated_at?: string;
}

/** Auth context value */
interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<boolean>;
  logout: () => Promise<void>;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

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
const getAccessToken = (): string | null => {
  return (window as any).__access_token__ || null;
};

/**
 * Store access token in memory only
 */
const setAccessToken = (token: string): void => {
  (window as any).__access_token__ = token;
};

/**
 * Clear access token from memory
 */
const clearAccessToken = (): void => {
  delete (window as any).__access_token__;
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

      const data = await response.json();
      setAccessToken(data.access_token);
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

  const data = await response.json();
  setAccessToken(data.access_token);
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

  return response.json();
};

/**
 * Authentication Provider
 */
export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const checkAuth = async () => {
      setIsLoading(true);

      // Try to refresh/validate token
      const refreshed = await refreshAccessToken();

      if (refreshed) {
        const profile = await getProfile();
        setUser(profile);
      } else {
        setError('Session expired. Please log in to continue.');
      }

      setIsLoading(false);
    };

    checkAuth();
  }, []);

  const login = useCallback(async (email: string, password: string): Promise<boolean> => {
    setError(null);
    setIsLoading(true);

    const success = await loginRequest(email, password);

    if (success) {
      const profile = await getProfile();
      setUser(profile);
    } else {
      setError('Invalid credentials');
    }

    setIsLoading(false);
    return success;
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    await logoutRequest();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        error,
        login,
        logout,
        isAuthenticated: !!user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

/**
 * Hook to use authentication context
 */
export const useAuthContext = (): AuthContextValue => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuthContext must be used within an AuthProvider');
  }
  return context;
};
