import { useState, useEffect } from 'react';
import {
  listConversations,
  getMessages,
  deleteConversation,
  Conversation,
  ChatMessage,
} from '../services/chat';

export function History() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedConversationId, setSelectedConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loadingMessages, setLoadingMessages] = useState(false);

  useEffect(() => {
    loadConversations();
  }, []);

  const loadConversations = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listConversations();
      setConversations(data.conversations);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load conversations');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectConversation = async (id: string) => {
    setSelectedConversationId(id);
    setLoadingMessages(true);
    setError(null);
    try {
      const data = await getMessages(id);
      setMessages(data.messages);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load messages');
    } finally {
      setLoadingMessages(false);
    }
  };

  const handleDeleteConversation = async (id: string) => {
    if (!window.confirm('Delete this conversation?')) return;
    try {
      await deleteConversation(id);
      setConversations(prev => prev.filter(c => c.id !== id));
      if (selectedConversationId === id) {
        setSelectedConversationId(null);
        setMessages([]);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to delete conversation');
    }
  };

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return (
      date.toLocaleDateString() +
      ' ' +
      date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    );
  };

  const clearSelection = () => {
    setSelectedConversationId(null);
    setMessages([]);
  };

  return (
    <div style={{ display: 'flex', gap: 16 }}>
      <div style={{ flex: '0 0 280px' }}>
        <h3 style={{ marginTop: 0, marginBottom: 12 }}>Conversations</h3>

        {loading && (
          <div className="empty">
            <span className="spinner" />
          </div>
        )}

        {error && !loading && <p style={{ color: 'var(--danger)' }}>{error}</p>}

        {!loading && conversations.length === 0 && (
          <div className="empty">
            <p>No conversations yet.</p>
            <p className="muted" style={{ fontSize: '0.9em' }}>
              Your chat history will appear here after you use the AI Chat feature.
            </p>
          </div>
        )}

        {!loading && conversations.length > 0 && (
          <div
            style={{
              display: 'flex',
              flexDirection: 'column',
              gap: 8,
              maxHeight: '60vh',
              overflowY: 'auto',
            }}
          >
            {conversations.map(conv => (
              <div
                key={conv.id}
                onClick={() => handleSelectConversation(conv.id)}
                style={{
                  padding: 12,
                  borderRadius: 8,
                  background: 'var(--bg-card)',
                  border: '1px solid var(--border)',
                  cursor: 'pointer',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  gap: 8,
                }}
              >
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 500 }}>{conv.title}</div>
                  <div className="muted" style={{ fontSize: '0.85em' }}>
                    {conv.created_at && formatDate(conv.created_at)}
                  </div>
                </div>
                <button
                  onClick={e => {
                    e.stopPropagation();
                    handleDeleteConversation(conv.id);
                  }}
                  className="btn"
                  style={{
                    padding: 4,
                    background: 'none',
                    border: 'none',
                    color: 'var(--text-muted)',
                    cursor: 'pointer',
                    fontSize: '1.1em',
                  }}
                  aria-label="Delete conversation"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
        {selectedConversationId ? (
          <>
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginBottom: 12,
              }}
            >
              <h3 style={{ margin: 0 }}>Messages</h3>
              <button className="btn" onClick={clearSelection}>
                × Close
              </button>
            </div>

            {loadingMessages && (
              <div className="empty">
                <span className="spinner" />
              </div>
            )}

            {messages.length === 0 && !loadingMessages && (
              <div className="empty">
                <p>No messages in this conversation.</p>
              </div>
            )}

            {messages.length > 0 && (
              <div style={{ flex: 1, overflowY: 'auto' }}>
                {messages.map(msg => (
                  <div
                    key={msg.id}
                    style={{
                      marginBottom: 12,
                      padding: 10,
                      background: 'var(--bg-card)',
                      borderRadius: 8,
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                      <span
                        style={{
                          padding: '2px 8px',
                          borderRadius: 4,
                          background: msg.role === 'user' ? 'var(--accent)' : 'var(--bg-elev)',
                          color: msg.role === 'user' ? '#fff' : 'var(--text)',
                          fontSize: '0.8em',
                          fontWeight: 500,
                        }}
                      >
                        {msg.role === 'user' ? 'You' : 'Assistant'}
                      </span>
                      {msg.created_at && (
                        <span className="muted" style={{ fontSize: '0.75em' }}>
                          {formatDate(msg.created_at)}
                        </span>
                      )}
                    </div>
                    <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.95em' }}>{msg.content}</div>
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <div className="empty" style={{ height: '100%' }}>
            <p>Select a conversation to view messages.</p>
            <p className="muted" style={{ fontSize: '0.9em' }}>
              Conversations are created automatically when you start chatting.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
