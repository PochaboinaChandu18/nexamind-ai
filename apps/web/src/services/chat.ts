/**
 * Chat service for NexaMind AI
 * Reuses authRequest for authenticated API calls.
 */

export type AssistantMode = 'general' | 'research' | 'study' | 'coding' | 'document';

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  extra_data?: Record<string, unknown> | null;
  created_at: string;
}

export interface Citation {
  source: string;
  source_id: string;
  title: string;
  url?: string | null;
  snippet?: string | null;
  status?: string;
}

export interface ChatResponse {
  id: string;
  conversation_id: string;
  message: ChatMessage;
  usage?: { prompt_tokens: number; completion_tokens: number; total_tokens: number } | null;
}

export interface Conversation {
  id: string;
  user_id: string;
  title: string;
  mode: AssistantMode;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface UploadedFile {
  filename: string;
  file_size: number;
  content?: string;
}

const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.txt'];
const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10MB

export function validateFile(file: File): { valid: boolean; errors: string[] } {
  const errors: string[] = [];
  const ext = '.' + file.name.split('.').pop()?.toLowerCase();
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    errors.push(`Unsupported file type: ${ext}. Allowed: ${ALLOWED_EXTENSIONS.join(', ')}`);
  }
  if (file.size > MAX_FILE_SIZE) {
    errors.push(`File too large: ${(file.size / 1024 / 1024).toFixed(2)}MB exceeds 10MB limit.`);
  }
  if (file.size === 0) {
    errors.push('File is empty.');
  }
  return { valid: errors.length === 0, errors };
}

async function readFileAsText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => reject(new Error('Failed to read file'));
    reader.readAsText(file);
  });
}

export async function uploadFiles(files: File[]): Promise<UploadedFile[]> {
  const uploaded: UploadedFile[] = [];
  for (const file of files) {
    const validation = validateFile(file);
    if (!validation.valid) {
      throw new Error(validation.errors.join(' '));
    }
    let content: string | undefined;
    if (file.name.toLowerCase().endsWith('.txt')) {
      content = await readFileAsText(file);
    }
    uploaded.push({
      filename: file.name,
      file_size: file.size,
      content,
    });
  }
  return uploaded;
}

import { authRequest } from './auth';

export async function createConversation(
  title: string,
  mode: AssistantMode = 'general',
  system_prompt?: string
): Promise<Conversation> {
  const res = await authRequest('/chat/conversations', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify({ title, mode, system_prompt }),
  });
  if (!res.ok) throw new Error(`Failed to create conversation: ${res.status}`);
  return res.json();
}

export async function listConversations(): Promise<{
  conversations: Conversation[];
  total_count: number;
}> {
  const res = await authRequest('/chat/conversations', {
    method: 'GET',
    headers: { Origin: 'http://localhost:5173' },
  });
  if (!res.ok) throw new Error(`Failed to list conversations: ${res.status}`);
  return res.json();
}

export async function getMessages(
  conversationId: string
): Promise<{ messages: ChatMessage[]; total_count: number }> {
  const res = await authRequest(`/chat/conversations/${conversationId}/messages`, {
    method: 'GET',
    headers: { Origin: 'http://localhost:5173' },
  });
  if (!res.ok) throw new Error(`Failed to get messages: ${res.status}`);
  return res.json();
}

export async function sendMessage(
  messages: { role: string; content: string }[],
  mode: AssistantMode = 'general',
  conversationId?: string,
  title?: string,
  uploadedFiles?: UploadedFile[],
  systemPrompt?: string
): Promise<ChatResponse> {
  const body: Record<string, unknown> = {
    mode,
    messages,
  };
  if (conversationId) body.conversation_id = conversationId;
  if (title) body.title = title;
  if (systemPrompt) body.system_prompt = systemPrompt;
  if (uploadedFiles && uploadedFiles.length > 0) body.uploaded_files = uploadedFiles;

  const res = await authRequest('/chat/', {
    method: 'POST',
    headers: { Origin: 'http://localhost:5173' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Chat request failed: ${res.status} ${text}`);
  }
  return res.json();
}

export async function deleteConversation(conversationId: string): Promise<void> {
  const res = await authRequest(`/chat/conversations/${conversationId}`, {
    method: 'DELETE',
    headers: { Origin: 'http://localhost:5173' },
  });
  if (!res.ok && res.status !== 204)
    throw new Error(`Failed to delete conversation: ${res.status}`);
}
