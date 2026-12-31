import React, { useState } from 'react';
import { validateFile } from '../services/chat';
import {
  extractDocument,
  documentQA,
  summarizeText,
  extractActionItems,
  organizeTasks,
  fileToBase64,
  DocumentReference,
} from '../services/documents';

export function Documents() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [chunks, setChunks] = useState<{ index: number; content: string }[]>([]);
  const [extracting, setExtracting] = useState(false);
  const [extractError, setExtractError] = useState<string | null>(null);
  const [question, setQuestion] = useState('');
  const [qaAnswer, setQaAnswer] = useState<string | null>(null);
  const [qaRefs, setQaRefs] = useState<DocumentReference[]>([]);
  const [qaLoading, setQaLoading] = useState(false);
  const [qaError, setQaError] = useState<string | null>(null);
  const [summary, setSummary] = useState<string | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [actionItemsRaw, setActionItemsRaw] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [actionItemsList, setActionItemsList] = useState<string[]>([]);
  const [taskItems, setTaskItems] = useState('');
  const [organized, setOrganized] = useState<string[] | null>(null);
  const [organizeLoading, setOrganizeLoading] = useState(false);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const v = validateFile(f);
    if (!v.valid) {
      setExtractError(v.errors.join(' '));
      return;
    }
    setSelectedFile(f);
    setExtractError(null);
    setChunks([]);
    setQaAnswer(null);
    setSummary(null);
    setActionItemsRaw(null);
    setOrganized(null);
  };

  const handleExtract = async () => {
    if (!selectedFile) return;
    setExtracting(true);
    setExtractError(null);
    try {
      const b64 = await fileToBase64(selectedFile);
      const res = await extractDocument(selectedFile.name, b64);
      setChunks(res.chunks.map(c => ({ index: c.index, content: c.content })));
    } catch (err) {
      setExtractError(err instanceof Error ? err.message : 'Extraction failed');
    } finally {
      setExtracting(false);
    }
  };

  const handleQA = async () => {
    if (!question.trim() || chunks.length === 0) return;
    setQaLoading(true);
    setQaError(null);
    try {
      const res = await documentQA(question, chunks);
      setQaAnswer(res.answer);
      setQaRefs(res.references || []);
    } catch (err) {
      setQaError(err instanceof Error ? err.message : 'Q&A failed');
    } finally {
      setQaLoading(false);
    }
  };

  const handleSummarize = async () => {
    const text = chunks.map(c => c.content).join('\n\n');
    if (!text.trim()) return;
    setSummaryLoading(true);
    try {
      const res = await summarizeText(text);
      setSummary(res.summary);
    } catch (err) {
      setSummary(err instanceof Error ? err.message : 'Summary failed');
    } finally {
      setSummaryLoading(false);
    }
  };

  const handleActionItems = async () => {
    const text = chunks.map(c => c.content).join('\n\n');
    if (!text.trim()) return;
    setActionLoading(true);
    try {
      const res = await extractActionItems(text);
      setActionItemsList(res.action_items || []);
      setActionItemsRaw(res.action_items_raw || '');
    } catch (err) {
      setActionItemsRaw(err instanceof Error ? err.message : 'Action items failed');
      setActionItemsList([]);
    } finally {
      setActionLoading(false);
    }
  };

  const handleOrganize = async () => {
    const items = taskItems
      .split('\n')
      .map(s => s.trim())
      .filter(Boolean);
    if (items.length === 0) return;
    setOrganizeLoading(true);
    try {
      const res = await organizeTasks(items);
      setOrganized(res.organized);
    } catch (err) {
      setOrganized([err instanceof Error ? err.message : 'Organize failed']);
    } finally {
      setOrganizeLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', fontFamily: 'system-ui, sans-serif' }}>
      <h2>Documents</h2>

      <div style={{ marginBottom: 12 }}>
        <input type="file" accept=".pdf,.docx,.txt" onChange={handleFileChange} />
        <button
          onClick={handleExtract}
          disabled={!selectedFile || extracting}
          style={{ marginLeft: 8, padding: '6px 12px' }}
        >
          {extracting ? 'Extracting...' : 'Extract'}
        </button>
      </div>
      {extractError && <p style={{ color: 'var(--danger)' }}>{extractError}</p>}
      {chunks.length > 0 && (
        <p style={{ color: 'var(--text-muted)' }}>Extracted {chunks.length} chunks.</p>
      )}

      {chunks.length > 0 && (
        <>
          <div style={{ marginTop: 16, marginBottom: 12 }}>
            <h3>Document Q&A</h3>
            <div style={{ display: 'flex', gap: 8 }}>
              <input
                type="text"
                value={question}
                onChange={e => setQuestion(e.target.value)}
                placeholder="Ask a question about the document..."
                style={{ flex: 1, padding: 8 }}
                disabled={qaLoading}
              />
              <button
                onClick={handleQA}
                disabled={qaLoading || !question.trim()}
                style={{ padding: '8px 12px' }}
              >
                {qaLoading ? 'Asking...' : 'Ask'}
              </button>
            </div>
            {qaError && <p style={{ color: 'var(--text-muted)' }}>{qaError}</p>}
            {qaAnswer && (
              <div
                style={{ marginTop: 8, padding: 8, background: 'var(--bg-card)', borderRadius: 4 }}
              >
                <p style={{ whiteSpace: 'pre-wrap', margin: 0, color: 'var(--text)' }}>
                  {qaAnswer}
                </p>
                {qaRefs.length > 0 && (
                  <div style={{ marginTop: 8 }}>
                    <strong>References:</strong>
                    <ul style={{ margin: '4px 0', paddingLeft: 20 }}>
                      {qaRefs.map((r, i) => (
                        <li
                          key={i}
                          style={{ fontSize: '0.85em', color: 'var(--text-muted)', opacity: 0.9 }}
                        >
                          <span style={{ display: 'block', lineHeight: 1.4 }}>{r.snippet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>

          <div style={{ marginTop: 16, marginBottom: 12 }}>
            <h3>Summarization</h3>
            <button
              onClick={handleSummarize}
              disabled={summaryLoading}
              style={{ padding: '6px 12px' }}
            >
              {summaryLoading ? 'Summarizing...' : 'Summarize'}
            </button>
            {summary && <p style={{ whiteSpace: 'pre-wrap', marginTop: 8 }}>{summary}</p>}
          </div>

          <div style={{ marginTop: 16, marginBottom: 12 }}>
            <h3>Action Items</h3>
            <button
              onClick={handleActionItems}
              disabled={actionLoading}
              style={{ padding: '6px 12px' }}
            >
              {actionLoading ? 'Extracting...' : 'Extract Action Items'}
            </button>
            {actionItemsList.length > 0 && (
              <ul style={{ marginTop: 8, paddingLeft: 20 }}>
                {actionItemsList.map((item, i) => (
                  <li key={i} style={{ marginBottom: 4, color: 'var(--text)' }}>
                    {item}
                  </li>
                ))}
              </ul>
            )}
            {actionItemsRaw && !actionItemsList.length && (
              <pre
                style={{
                  marginTop: 8,
                  whiteSpace: 'pre-wrap',
                  background: 'var(--bg-card)',
                  padding: 8,
                  borderRadius: 4,
                }}
              >
                {actionItemsRaw}
              </pre>
            )}
          </div>
        </>
      )}

      <div style={{ marginTop: 16, marginBottom: 12 }}>
        <h3>Task Organization</h3>
        <textarea
          value={taskItems}
          onChange={e => setTaskItems(e.target.value)}
          placeholder="One task per line..."
          rows={4}
          style={{
            width: '100%',
            padding: 8,
            background: 'var(--bg-elev)',
            color: 'var(--text)',
            border: '1px solid var(--border)',
            borderRadius: 8,
          }}
        />
        <button
          onClick={handleOrganize}
          disabled={organizeLoading}
          style={{ marginTop: 8, padding: '6px 12px', cursor: 'pointer' }}
        >
          {organizeLoading ? 'Organizing...' : 'Organize'}
        </button>
        {organized && organized.length > 0 && (
          <div style={{ marginTop: 12 }}>
            {organized.map((task, idx) => {
              const taskLower = task.toLowerCase();
              let category = 'Other';
              if (taskLower.includes('urgent') || taskLower.includes('asap')) category = 'Urgent';
              else if (taskLower.includes('today')) category = 'Today';
              else if (
                taskLower.includes('week') ||
                taskLower.includes('monday') ||
                taskLower.includes('tuesday') ||
                taskLower.includes('wednesday') ||
                taskLower.includes('thursday') ||
                taskLower.includes('friday')
              )
                category = 'This Week';
              else if (taskLower.includes('later') || taskLower.includes('next'))
                category = 'Later';
              return (
                <div
                  key={idx}
                  style={{ display: 'flex', alignItems: 'flex-start', marginBottom: 8 }}
                >
                  <span style={{ fontWeight: 'bold', minWidth: 80, opacity: 0.8 }}>
                    {category}:
                  </span>
                  <span style={{ color: 'var(--text)' }}>{task}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

export default Documents;
