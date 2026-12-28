import React, { useState } from 'react';
import { useAuthContext } from './contexts/authContext';
import { AuthProvider } from './contexts/AuthProvider';
import { Chat } from './components/Chat';
import { Documents } from './components/Documents';
import { API_BASE_URL } from './config/api';

function LoginForm() {
  const { login, register, error, isLoading } = useAuthContext();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (mode === 'login') {
      await login(email, password);
    } else {
      if (password.length < 8) {
        setLocalError('Password must be at least 8 characters.');
        return;
      }
      await register(email, password, name.trim() || undefined);
    }
  };

  return (
    <div style={{ maxWidth: '400px' }}>
      <h2>{mode === 'login' ? 'Login' : 'Register'}</h2>
      <form
        onSubmit={handleSubmit}
        style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}
      >
        {mode === 'register' && (
          <input
            type="text"
            placeholder="Name (optional)"
            value={name}
            onChange={e => setName(e.target.value)}
            autoComplete="name"
          />
        )}
        <input
          type="email"
          placeholder="Email"
          value={email}
          onChange={e => setEmail(e.target.value)}
          required
          autoComplete="email"
        />
        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          required
          autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
        />
        <button type="submit" disabled={isLoading}>
          {isLoading ? 'Please wait...' : mode === 'login' ? 'Login' : 'Register'}
        </button>
      </form>
      {localError && <p style={{ color: 'red' }}>Error: {localError}</p>}
      {error && <p style={{ color: 'red' }}>Error: {error}</p>}
      <p style={{ fontSize: '0.9em' }}>
        {mode === 'login' ? (
          <>
            No account?{' '}
            <button type="button" onClick={() => setMode('register')}>
              Register
            </button>
          </>
        ) : (
          <>
            Already have an account?{' '}
            <button type="button" onClick={() => setMode('login')}>
              Login
            </button>
          </>
        )}
      </p>
    </div>
  );
}

function AppContent() {
  const { user, isLoading, logout } = useAuthContext();

  return (
    <div style={{ padding: '2rem', fontFamily: 'system-ui, sans-serif' }}>
      <h1>NexaMind AI</h1>
      <p>Phase 5 — Chat, Web Search, Citations & Document Upload</p>

      {isLoading && <p>Loading authentication...</p>}

      {user && (
        <div>
          <p>
            Authenticated as: <strong>{user.email}</strong>
          </p>
          <p>Access tokens stored in memory only. Refresh tokens in HttpOnly cookies.</p>
          <button onClick={logout}>Logout</button>
          <hr style={{ margin: '1rem 0' }} />
          <Chat mode="general" />
          <hr style={{ margin: '1rem 0' }} />
          <Documents />
        </div>
      )}

      {!user && !isLoading && <LoginForm />}

      {!user && !isLoading && (
        <p style={{ fontSize: '0.9em', color: '#666' }}>
          Access tokens stored in memory only. Refresh tokens in HttpOnly cookies.
          <br />
          Backend API: <code>{API_BASE_URL}</code>
        </p>
      )}
    </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

export default App;
