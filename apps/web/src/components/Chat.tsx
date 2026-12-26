import React, { useState, useRef } from 'react';
import {
  AssistantMode,
  sendMessage,
  validateFile,
  uploadFiles,
  UploadedFile,
  Citation,
} from '../services/chat';

interface ChatProps {
  mode?: AssistantMode;
}

export function Chat({ mode = 'general' }: ChatProps) {
  const [messages, setMessages] = useState<
    { role: string; content: string; citations?: Citation[] }[]
  >([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadedFiles, setUploadedFiles] = useState<File[]>([]);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    setUploadError(null);
    const valid: File[] = [];
    const errors: string[] = [];
    for (const f of files) {
      const v = validateFile(f);
      if (v.valid) valid.push(f);
      else errors.push(...v.errors);
    }
    if (errors.length > 0) setUploadError(errors.join(' '));
    setUploadedFiles(prev => [...prev, ...valid]);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeFile = (index: number) => {
    setUploadedFiles(prev => prev.filter((_, i) => i !== index));
  };

  const handleSend = async () => {
    if (!input.trim() && uploadedFiles.length === 0) return;
    setError(null);
    const userMsg = { role: 'user', content: input.trim() || '(uploaded documents)' };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      let uploaded: UploadedFile[] | undefined;
      if (uploadedFiles.length > 0) {
        setUploading(true);
        uploaded = await uploadFiles(uploadedFiles);
        setUploading(false);
      }

      const res = await sendMessage(
        [{ role: 'user', content: userMsg.content }],
        mode,
        undefined,
        undefined,
        uploaded
      );

      const citations = (res.message.extra_data as { citations?: Citation[] } | null)?.citations;
      setMessages(prev => [
        ...prev,
        { role: 'assistant', content: res.message.content, citations: citations || [] },
      ]);
      setUploadedFiles([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
      setUploading(false);
    }
  };

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', fontFamily: 'system-ui, sans-serif' }}>
      <h2>Chat ({mode})</h2>

      <div
        style={{
          border: '1px solid #ccc',
          borderRadius: 8,
          padding: 12,
          minHeight: 300,
          marginBottom: 12,
        }}
      >
        {messages.length === 0 && <p style={{ color: '#888' }}>Start a conversation...</p>}
        {messages.map((m, i) => (
          <div key={i} style={{ marginBottom: 12 }}>
            <strong>{m.role === 'user' ? 'You' : 'Assistant'}:</strong>
            <p style={{ margin: '4px 0', whiteSpace: 'pre-wrap' }}>{m.content}</p>
            {m.citations && m.citations.length > 0 && (
              <div style={{ marginTop: 8, padding: 8, background: '#f5f5f5', borderRadius: 4 }}>
                <strong>Sources:</strong>
                <ul style={{ margin: '4px 0', paddingLeft: 20 }}>
                  {m.citations.map((c, j) => (
                    <li key={j}>
                      {c.url ? (
                        <a href={c.url} target="_blank" rel="noopener noreferrer">
                          {c.title || c.url}
                        </a>
                      ) : (
                        <span>{c.title}</span>
                      )}
                      {c.snippet && (
                        <span style={{ color: '#666', fontSize: '0.85em' }}> — {c.snippet}</span>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ))}
        {loading && <p style={{ color: '#888' }}>Thinking...</p>}
      </div>

      {uploadError && <p style={{ color: 'red' }}>{uploadError}</p>}

      {uploadedFiles.length > 0 && (
        <div style={{ marginBottom: 8 }}>
          {uploadedFiles.map((f, i) => (
            <span
              key={i}
              style={{
                marginRight: 8,
                padding: '2px 6px',
                background: '#e0e0e0',
                borderRadius: 4,
                fontSize: '0.85em',
              }}
            >
              {f.name}
              <button
                onClick={() => removeFile(i)}
                style={{
                  marginLeft: 4,
                  border: 'none',
                  background: 'transparent',
                  cursor: 'pointer',
                }}
              >
                ×
              </button>
            </span>
          ))}
          {uploading && <span style={{ color: '#888' }}>Uploading...</span>}
        </div>
      )}

      <div style={{ display: 'flex', gap: 8 }}>
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
          placeholder="Type a message..."
          style={{ flex: 1, padding: 8 }}
          disabled={loading}
        />
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt"
          multiple
          onChange={handleFileSelect}
          style={{ display: 'none' }}
        />
        <button
          onClick={() => fileInputRef.current?.click()}
          disabled={loading}
          style={{ padding: '8px 12px' }}
        >
          📎
        </button>
        <button
          onClick={handleSend}
          disabled={loading || (!input.trim() && uploadedFiles.length === 0)}
          style={{ padding: '8px 12px' }}
        >
          Send
        </button>
      </div>

      {error && <p style={{ color: 'red', marginTop: 8 }}>{error}</p>}
    </div>
  );
}

export default Chat;
