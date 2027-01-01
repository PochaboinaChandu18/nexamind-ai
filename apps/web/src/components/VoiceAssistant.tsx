import { useState, useRef, useEffect, useCallback } from 'react';
import { sendMessage } from '../services/chat';

type VoiceState = 'idle' | 'listening' | 'processing' | 'speaking';

export function VoiceAssistant() {
  const [transcript, setTranscript] = useState<string[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const [error, setError] = useState<string | null>(null);
  const [permission, setPermission] = useState<PermissionState | 'unknown'>('unknown');

  const lastUserMessageRef = useRef<string>('');
  const lastAssistantContentRef = useRef<string>('');
  const speakingRef = useRef<SpeechSynthesisUtterance | null>(null);
  const recognitionRef = useRef<SpeechRecognitionApi | null>(null);

  useEffect(() => {
    checkPermission();
    const SRConstructor = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SRConstructor) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const recognition: any = new SRConstructor();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = 'en-US';

      recognition.onresult = (e: SpeechRecognitionEvent) => {
        const resultText = Array.from(e.results)
          .map(r => r[0].transcript)
          .join('');
        setTranscript(prev => [...prev, resultText]);
        setInput(resultText);
      };

      recognition.onend = () => {
        if (voiceState === 'listening') {
          recognition.start();
        }
      };

      recognition.onerror = (e: SpeechRecognitionErrorEvent) => {
        const errMsg = e?.error || 'Unknown error';
        setError(`Speech recognition error: ${errMsg}`);
        setVoiceState('idle');
      };

      recognitionRef.current = recognition;
    }
    return () => {
      recognitionRef.current?.stop();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const checkPermission = async () => {
    if ('permissions' in navigator) {
      try {
        const status = await navigator.permissions.query({ name: 'microphone' });
        setPermission(status.state);
      } catch {
        setPermission('denied');
      }
    } else {
      setPermission('denied');
    }
  };

  const requestPermission = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach(t => t.stop());
      setPermission('granted');
    } catch {
      setPermission('denied');
      setError('Microphone permission denied. Please enable in browser settings.');
    }
  };

  const startListening = () => {
    if (permission !== 'granted') {
      setError('Please grant microphone permission first.');
      return;
    }
    setError(null);
    setVoiceState('listening');
    recognitionRef.current?.start();
  };

  const stopListening = () => {
    recognitionRef.current?.stop();
    setVoiceState('idle');
  };

  const muteSpeaking = () => {
    if (speakingRef.current && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      speakingRef.current = null;
      setVoiceState('idle');
    }
  };

  const restartConversation = () => {
    setTranscript([]);
    lastUserMessageRef.current = '';
    lastAssistantContentRef.current = '';
    setInput('');
    setError(null);
  };

  const stopAll = () => {
    stopListening();
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    setVoiceState('idle');
  };

  const speakText = (text: string) => {
    if (!window.speechSynthesis) {
      setError('Text-to-speech not supported in this browser.');
      return;
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const utterance: any = new SpeechSynthesisUtterance(text);
    utterance.rate = 1;
    utterance.pitch = 1;
    utterance.volume = 1;
    speakingRef.current = utterance;
    utterance.onend = () => {
      speakingRef.current = null;
      setVoiceState('idle');
    };
    window.speechSynthesis.speak(utterance);
    setVoiceState('speaking');
  };

  const handleSend = useCallback(async () => {
    if (!input.trim()) return;
    setError(null);
    lastUserMessageRef.current = input;
    setTranscript(prev => [...prev, `You: ${input}`]);
    setInput('');
    setLoading(true);
    setVoiceState('processing');

    try {
      const res = await sendMessage([{ role: 'user', content: input }], 'general');

      const response = res.message.content;
      lastAssistantContentRef.current = response;
      setTranscript(prev => [...prev, `Assistant: ${response}`]);
      speakText(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send message');
    } finally {
      setLoading(false);
      setVoiceState('idle');
    }
  }, [input]);

  const handleVoiceResult = useCallback(() => {
    if (input.trim() && voiceState === 'listening') {
      handleSend();
    }
  }, [input, voiceState, handleSend]);

  useEffect(() => {
    if (voiceState === 'processing' && input) {
      handleVoiceResult();
    }
  }, [voiceState, input, handleVoiceResult]);

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', fontFamily: 'system-ui, sans-serif' }}>
      <h2>AI Voice Assistant</h2>

      <div style={{ marginBottom: 16, padding: 12, background: 'var(--bg-elev)', borderRadius: 8 }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8 }}>
          <span>
            Status: <strong>{voiceState}</strong>
          </span>
          {voiceState === 'speaking' && speakingRef.current && (
            <button onClick={muteSpeaking} className="btn" style={{ padding: '4px 8px' }}>
              Mute
            </button>
          )}
        </div>

        <div style={{ marginBottom: 8 }}>
          <strong>Microphone Permission: </strong>
          <span
            style={{
              color:
                permission === 'granted'
                  ? 'var(--success)'
                  : permission === 'denied'
                    ? 'var(--danger)'
                    : 'var(--text-muted)',
            }}
          >
            {permission === 'granted' ? 'Granted' : permission === 'denied' ? 'Denied' : 'Unknown'}
          </span>
          {permission !== 'granted' && (
            <button onClick={requestPermission} style={{ marginLeft: 8 }}>
              Request Access
            </button>
          )}
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            onClick={voiceState === 'listening' ? stopListening : startListening}
            disabled={permission !== 'granted'}
            style={{
              padding: '8px 16px',
              borderRadius: 6,
              background: voiceState === 'listening' ? 'var(--danger)' : 'var(--accent)',
              color: 'white',
              border: 'none',
              cursor: permission !== 'granted' ? 'not-allowed' : 'pointer',
            }}
          >
            {voiceState === 'listening' ? 'Stop Listening' : 'Start Listening'}
          </button>

          <button
            onClick={restartConversation}
            disabled={voiceState !== 'idle'}
            style={{ padding: '8px 16px' }}
          >
            Restart Conversation
          </button>

          <button onClick={stopAll} style={{ padding: '8px 16px' }}>
            Stop All
          </button>
        </div>
      </div>

      <div
        style={{
          border: '1px solid #ccc',
          borderRadius: 8,
          padding: 12,
          minHeight: 300,
          marginBottom: 12,
          background: 'var(--bg-card)',
          color: 'var(--text)',
        }}
      >
        {transcript.length === 0 && (
          <p style={{ color: 'var(--text-muted)' }}>Conversation transcript will appear here.</p>
        )}
        {transcript.length > 0 && (
          <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.95em' }}>
            {transcript.map((line, i) => (
              <div key={i} style={{ marginBottom: 4 }}>
                {line}
              </div>
            ))}
            {loading && <span className="spinner" style={{ marginLeft: 8 }} />}
          </div>
        )}
      </div>

      <div style={{ display: 'flex', gap: 8 }}>
        <input
          type="text"
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && handleSend()}
          placeholder="Type a message..."
          style={{ flex: 1, padding: 8 }}
          disabled={loading}
        />
        <button
          onClick={handleSend}
          disabled={loading || !input.trim()}
          style={{ padding: '8px 12px' }}
        >
          {loading ? 'Sending...' : 'Send'}
        </button>
      </div>

      {error && <p style={{ color: 'var(--danger)', marginTop: 8 }}>{error}</p>}
    </div>
  );
}
