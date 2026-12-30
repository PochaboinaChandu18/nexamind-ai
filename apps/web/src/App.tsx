import React, { useState, useEffect, useCallback } from 'react';
import { AuthProvider } from './contexts/AuthProvider';
import { useAuthContext } from './contexts/authContext';
import { Chat } from './components/Chat';
import { Documents } from './components/Documents';
import { API_BASE_URL } from './config/api';
import './styles/theme.css';

type Route =
  | 'home'
  | 'chat'
  | 'search'
  | 'documents'
  | 'docqa'
  | 'summary'
  | 'actions'
  | 'tasks'
  | 'history'
  | 'settings';

const ROUTES: { id: Route; label: string; icon: string }[] = [
  { id: 'home', label: 'Dashboard', icon: '🏠' },
  { id: 'chat', label: 'AI Chat', icon: '💬' },
  { id: 'search', label: 'Web Search', icon: '🔍' },
  { id: 'documents', label: 'Documents', icon: '📄' },
  { id: 'docqa', label: 'Document Q&A', icon: '❓' },
  { id: 'summary', label: 'Summarization', icon: '📝' },
  { id: 'actions', label: 'Action Items', icon: '✅' },
  { id: 'tasks', label: 'Task Organization', icon: '📋' },
  { id: 'history', label: 'Chat History', icon: '🗂️' },
  { id: 'settings', label: 'Settings', icon: '⚙️' },
];

function useRoute(): [Route, (r: Route) => void] {
  const [route, setRoute] = useState<Route>(() => {
    const h = (window.location.hash || '').replace('#', '') as Route;
    return ROUTES.some(r => r.id === h) ? h : 'home';
  });
  useEffect(() => {
    const onHash = () => {
      const h = (window.location.hash || '').replace('#', '') as Route;
      if (ROUTES.some(r => r.id === h)) setRoute(h);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  const navigate = useCallback((r: Route) => {
    window.location.hash = r;
    setRoute(r);
  }, []);
  return [route, navigate];
}

function useTheme() {
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    const saved = localStorage.getItem('nexamind-theme');
    if (saved === 'light' || saved === 'dark') return saved;
    return 'dark';
  });
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('nexamind-theme', theme);
  }, [theme]);
  return { theme, toggle: () => setTheme(t => (t === 'dark' ? 'light' : 'dark')) };
}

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
    <div className="card" style={{ maxWidth: 420, margin: '40px auto' }}>
      <h2 style={{ marginTop: 0 }}>{mode === 'login' ? 'Welcome back' : 'Create account'}</h2>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {mode === 'register' && (
          <input
            className="input"
            type="text"
            placeholder="Name (optional)"
            value={name}
            onChange={e => setName(e.target.value)}
            autoComplete="name"
          />
        )}
        <input
          className="input"
          type="email"
          placeholder="Email"
          value={email}
          onChange={e => setEmail(e.target.value)}
          required
          autoComplete="email"
        />
        <input
          className="input"
          type="password"
          placeholder="Password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          required
          autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
        />
        <button className="btn primary" type="submit" disabled={isLoading}>
          {isLoading ? 'Please wait...' : mode === 'login' ? 'Login' : 'Register'}
        </button>
      </form>
      {localError && <p style={{ color: 'var(--danger)' }}>Error: {localError}</p>}
      {error && <p style={{ color: 'var(--danger)' }}>Error: {error}</p>}
      <p style={{ fontSize: '0.9em' }} className="muted">
        {mode === 'login' ? (
          <>
            No account?{' '}
            <button className="btn" onClick={() => setMode('register')}>
              Register
            </button>
          </>
        ) : (
          <>
            Already have an account?{' '}
            <button className="btn" onClick={() => setMode('login')}>
              Login
            </button>
          </>
        )}
      </p>
    </div>
  );
}

function Sidebar({
  collapsed,
  onToggle,
  route,
  onNavigate,
}: {
  collapsed: boolean;
  onToggle: () => void;
  route: Route;
  onNavigate: (r: Route) => void;
}) {
  return (
    <aside className={`sidebar${collapsed ? ' collapsed' : ''}`}>
      <div className="sidebar-header">
        <span className="sidebar-title" style={{ fontWeight: 700 }}>
          NexaMind
        </span>
        <button className="btn" onClick={onToggle} aria-label="Toggle sidebar">
          {collapsed ? '»' : '«'}
        </button>
      </div>
      <nav className="sidebar-nav">
        {ROUTES.map(r => (
          <button
            key={r.id}
            className={`nav-item${route === r.id ? ' active' : ''}`}
            onClick={() => onNavigate(r.id)}
          >
            <span className="nav-icon">{r.icon}</span>
            <span className="nav-label">{r.label}</span>
          </button>
        ))}
      </nav>
    </aside>
  );
}

function TopBar({
  theme,
  onToggleTheme,
  onLogout,
  user,
}: {
  theme: string;
  onToggleTheme: () => void;
  onLogout: () => void;
  user: { email: string } | null;
}) {
  return (
    <header className="topbar">
      <div style={{ fontWeight: 600 }}>NexaMind AI Workspace</div>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <span className="muted" style={{ fontSize: 13 }}>
          {user?.email}
        </span>
        <button className="btn" onClick={onToggleTheme}>
          {theme === 'dark' ? '☀️ Light' : '🌙 Dark'}
        </button>
        <button className="btn" onClick={onLogout}>
          Logout
        </button>
      </div>
    </header>
  );
}

function Page({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <h1 className="page-title">{title}</h1>
      {subtitle && <p className="page-sub">{subtitle}</p>}
      {children}
    </div>
  );
}

function Dashboard() {
  return (
    <Page title="Dashboard" subtitle="Your AI workspace at a glance.">
      <div className="grid grid-3">
        <div className="card">
          <div className="stat">0</div>
          <div className="stat-label">Conversations</div>
        </div>
        <div className="card">
          <div className="stat">0</div>
          <div className="stat-label">Documents</div>
        </div>
        <div className="card">
          <div className="stat">Ready</div>
          <div className="stat-label">LLM Status</div>
        </div>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <p className="muted">Use the sidebar to open AI Chat, Web Search, Documents, and more.</p>
      </div>
    </Page>
  );
}

function WebSearchPage() {
  const [q, setQ] = useState('');
  const [results, setResults] = useState<
    { title: string; url?: string; snippet?: string }[] | null
  >(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const run = async () => {
    if (!q.trim()) return;
    setLoading(true);
    setErr(null);
    setResults(null);
    try {
      const res = await fetch(`${API_BASE_URL}/search?q=${encodeURIComponent(q)}`, {
        credentials: 'include',
      });
      if (!res.ok) throw new Error(`Search failed: ${res.status}`);
      const data = await res.json();
      setResults(Array.isArray(data) ? data : data.results || []);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Search failed');
    } finally {
      setLoading(false);
    }
  };
  return (
    <Page title="Web Search" subtitle="Search the web with citations.">
      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        <input
          className="input"
          value={q}
          onChange={e => setQ(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && run()}
          placeholder="Search query..."
        />
        <button className="btn primary" onClick={run} disabled={loading}>
          {loading ? 'Searching...' : 'Search'}
        </button>
      </div>
      {loading && (
        <div className="empty">
          <span className="spinner" />
        </div>
      )}
      {err && <p style={{ color: 'var(--danger)' }}>{err}</p>}
      {results && results.length === 0 && <div className="empty">No results.</div>}
      {results &&
        results.map((r, i) => (
          <div className="card" key={i} style={{ marginBottom: 12 }}>
            <strong>{r.title}</strong>
            {r.url && (
              <div>
                <a href={r.url} target="_blank" rel="noopener noreferrer">
                  {r.url}
                </a>
              </div>
            )}
            {r.snippet && (
              <p className="muted" style={{ margin: '6px 0 0' }}>
                {r.snippet}
              </p>
            )}
          </div>
        ))}
    </Page>
  );
}

function ChatHistoryPage() {
  return (
    <Page title="Chat History" subtitle="Your previous conversations.">
      <div className="empty">Chat history will appear here once conversations are persisted.</div>
    </Page>
  );
}

function SettingsPage() {
  const { theme, toggle } = useTheme();
  return (
    <Page title="Settings" subtitle="Preferences and account.">
      <div className="card">
        <h3 style={{ marginTop: 0 }}>Appearance</h3>
        <p className="muted">Current theme: {theme}</p>
        <button className="btn" onClick={toggle}>
          Toggle theme
        </button>
      </div>
    </Page>
  );
}

function AppContent() {
  const { user, isLoading, logout } = useAuthContext();
  const [route, navigate] = useRoute();
  const { theme, toggle } = useTheme();
  const [collapsed, setCollapsed] = useState(false);

  if (isLoading)
    return (
      <div className="empty">
        <span className="spinner" /> Loading authentication...
      </div>
    );

  if (!user) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: 24,
        }}
      >
        <LoginForm />
      </div>
    );
  }

  const renderPage = () => {
    switch (route) {
      case 'home':
        return <Dashboard />;
      case 'chat':
        return (
          <Page title="AI Chat" subtitle="Multi-mode assistant.">
            <Chat mode="general" />
          </Page>
        );
      case 'search':
        return <WebSearchPage />;
      case 'documents':
        return (
          <Page title="Documents" subtitle="Upload and process documents.">
            <Documents />
          </Page>
        );
      case 'docqa':
        return (
          <Page title="Document Q&A" subtitle="Ask questions about a document.">
            <Documents />
          </Page>
        );
      case 'summary':
        return (
          <Page title="Summarization" subtitle="Summarize document content.">
            <Documents />
          </Page>
        );
      case 'actions':
        return (
          <Page title="Action Items" subtitle="Extract action items.">
            <Documents />
          </Page>
        );
      case 'tasks':
        return (
          <Page title="Task Organization" subtitle="Organize tasks.">
            <Documents />
          </Page>
        );
      case 'history':
        return <ChatHistoryPage />;
      case 'settings':
        return <SettingsPage />;
      default:
        return <Dashboard />;
    }
  };

  return (
    <div className="layout">
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed(c => !c)}
        route={route}
        onNavigate={navigate}
      />
      <div className="main">
        <TopBar theme={theme} onToggleTheme={toggle} onLogout={logout} user={user} />
        <main className="content">{renderPage()}</main>
      </div>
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
