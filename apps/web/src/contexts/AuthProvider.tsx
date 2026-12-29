import React, { useEffect, useState, useCallback } from 'react';
import { AuthContext } from './authContext';
import {
  refreshAccessToken,
  loginRequest,
  registerRequest,
  logoutRequest,
  getProfile,
  clearAccessToken,
  type User,
} from './authService';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const checkAuth = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const refreshed = await refreshAccessToken();

        if (refreshed) {
          const profile = await getProfile();
          setUser(profile);
        } else {
          // A missing/invalid refresh cookie (expected 401) is a normal
          // unauthenticated session, not a fatal error.
          clearAccessToken();
          setUser(null);
        }
      } catch {
        setUser(null);
      } finally {
        setIsLoading(false);
      }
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

  const register = useCallback(
    async (email: string, password: string, name?: string): Promise<boolean> => {
      setError(null);
      setIsLoading(true);

      const success = await registerRequest(email, password, name);

      if (success) {
        const profile = await getProfile();
        setUser(profile);
      } else {
        setError('Registration failed');
      }

      setIsLoading(false);
      return success;
    },
    []
  );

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
        register,
        logout,
        isAuthenticated: !!user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};
