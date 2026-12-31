import { authRequest } from './auth';

export interface DocumentReference {
  index: number;
  snippet: string;
}

export async function extractDocument(
  filename: string,
  contentBase64: string
): Promise<{
  filename: string;
  char_count: number;
  chunk_count: number;
  chunks: { index: number; content: string; metadata?: Record<string, unknown> }[];
}> {
  const res = await authRequest('/documents/extract', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify({ filename, content_base64: contentBase64 }),
  });
  if (!res.ok) throw new Error(`Extract failed: ${res.status}`);
  return res.json();
}

export async function documentQA(
  question: string,
  chunks: { index: number; content: string }[]
): Promise<{ answer: string; references: DocumentReference[] }> {
  const res = await authRequest('/documents/qa', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify({ question, chunks }),
  });
  if (!res.ok) throw new Error(`QA failed: ${res.status}`);
  return res.json();
}

export async function summarizeText(text: string): Promise<{ summary: string }> {
  const res = await authRequest('/documents/summarize', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) throw new Error(`Summarize failed: ${res.status}`);
  return res.json();
}

export async function extractActionItems(
  text: string
): Promise<{ action_items_raw: string; action_items: string[] }> {
  const res = await authRequest('/documents/action-items', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) throw new Error(`Action items failed: ${res.status}`);
  const data = res.json();
  return data;
}

export async function organizeTasks(items: string[]): Promise<{ organized: string[] }> {
  const res = await authRequest('/documents/organize', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify({ items }),
  });
  if (!res.ok) throw new Error(`Organize failed: ${res.status}`);
  return res.json();
}

export function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      resolve(result.split(',')[1] || result);
    };
    reader.onerror = () => reject(new Error('Failed to read file'));
    reader.readAsDataURL(file);
  });
}
