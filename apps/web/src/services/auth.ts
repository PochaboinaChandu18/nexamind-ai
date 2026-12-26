/**
 * Authentication service for NexaMind AI
 * Access token is stored in memory only (never in browser storage)
 * Refresh token is stored in HttpOnly cookie (server-controlled, JS-inaccessible)
 */

const API_BASE_URL = 'http://localhost:8000/api/v1';

type AccessTokenWindow = Window & { __access_token__?: string | null };

/**
 * Get current access token from memory
 * Access tokens are NEVER stored in localStorage, sessionStorage, or cookies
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
 * Check if access token exists in memory
 */
export const hasAccessToken = (): boolean => {
  return typeof (window as AccessTokenWindow).__access_token__ === 'string';
};

/**
 * Make authenticated API request with credentials: include
 * for HttpOnly cookie support
 */
type FetchInit = NonNullable<Parameters<typeof fetch>[1]>;

export const authRequest = async (endpoint: string, options: FetchInit = {}): Promise<Response> => {
  const url = `${API_BASE_URL}${endpoint}`;

  const authOptions: FetchInit = {
    ...options,
    credentials: 'include', // Required for HttpOnly cookie with SameSite=None
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  };

  // Add access token from memory if available
  const accessToken = getAccessToken();
  if (accessToken) {
    (authOptions.headers as Record<string, string>)['Authorization'] = `Bearer ${accessToken}`;
  }

  const response = await fetch(url, authOptions);

  // Handle token refresh on 401
  if (response.status === 401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      // Retry with new token
      const newToken = getAccessToken();
      if (newToken) {
        (authOptions.headers as Record<string, string>)['Authorization'] = `Bearer ${newToken}`;
      }
      return fetch(url, authOptions);
    }
  }

  return response;
};

/**
 * Refresh access token using refresh token from HttpOnly cookie
 * Single-flight refresh to prevent concurrent refresh requests
 */
let refreshPromise: Promise<boolean> | null = null;

export const refreshAccessToken = async (): Promise<boolean> => {
  // Single-flight: return existing promise if refresh in progress
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async (): Promise<boolean> => {
    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: 'POST',
        credentials: 'include', // Required for HttpOnly cookie
      });

      if (!response.ok) {
        return false;
      }

      const data = await response.json();

      // Store access token in memory only (NOT in localStorage/sessionStorage)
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
export const login = async (email: string, password: string): Promise<boolean> => {
  try {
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

    // Store access token in memory only
    setAccessToken(data.access_token);

    return true;
  } catch (error) {
    console.error('Login failed:', error);
    return false;
  }
};

/**
 * Logout - clears refresh token cookie
 */
export const logout = async (): Promise<void> => {
  try {
    // Clear access token from memory
    clearAccessToken();

    // Request logout endpoint (optional, for server-side token revocation)
    await fetch(`${API_BASE_URL}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
    });
  } catch (error) {
    console.error('Logout error:', error);
  }
};

/**
 * Get current user profile
 */
export const getProfile = async (): Promise<unknown> => {
  const response = await authRequest('/auth/me');
  if (!response.ok) {
    throw new Error('Failed to get profile');
  }
  return response.json();
};

/**
 * Authentication hook for React components
 * Returns authentication state and actions
 */
export const useAuth = () => {
  // Check authentication status
  const checkAuth = async (): Promise<boolean> => {
    const hasToken = hasAccessToken();
    if (hasToken) {
      try {
        const profile = await getProfile();
        return !!profile;
      } catch {
        return false;
      }
    }

    // Try to refresh
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      try {
        const profile = await getProfile();
        return !!profile;
      } catch {
        return false;
      }
    }

    return false;
  };

  return {
    user: getAccessToken() ? { isAuthenticated: true } : null,
    isLoading: false,
    error: null,
    login,
    logout,
    isAuthenticated: hasAccessToken(),
    checkAuth,
    getProfile,
    refreshToken: refreshAccessToken,
  };
};
