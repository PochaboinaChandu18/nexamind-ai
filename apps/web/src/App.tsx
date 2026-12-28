import { useAuthContext } from './contexts/authContext';
import { AuthProvider } from './contexts/AuthProvider';
import { Chat } from './components/Chat';
import { Documents } from './components/Documents';
import { API_BASE_URL } from './config/api';

function AppContent() {
  const { user, isLoading, error, logout } = useAuthContext();

  return (
    <div style={{ padding: '2rem', fontFamily: 'system-ui, sans-serif' }}>
      <h1>NexaMind AI</h1>
      <p>Phase 5 — Chat, Web Search, Citations & Document Upload</p>

      {isLoading && <p>Loading authentication...</p>}

      {error && <p style={{ color: 'red' }}>Error: {error}</p>}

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

      {!user && !isLoading && (
        <div>
          <p>
            Ready for authentication. Backend API: <code>{API_BASE_URL}</code>
          </p>
          <p style={{ fontSize: '0.9em', color: '#666' }}>
            Access tokens stored in memory only. Refresh tokens in HttpOnly cookies.
          </p>
        </div>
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
