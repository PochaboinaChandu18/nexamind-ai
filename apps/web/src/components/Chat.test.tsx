import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import Chat from './Chat';

vi.mock('../services/chat', async () => {
  const actual = await vi.importActual<Record<string, unknown>>('../services/chat');
  return {
    ...actual,
    sendMessage: vi.fn(),
    uploadFiles: vi.fn(),
  };
});

import { sendMessage, uploadFiles } from '../services/chat';

describe('Chat component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders empty state', () => {
    render(<Chat mode="general" />);
    expect(screen.getByText(/Start a conversation/)).toBeInTheDocument();
  });

  it('sends a message and displays response', async () => {
    (sendMessage as ReturnType<typeof vi.fn>).mockResolvedValue({
      id: '1',
      conversation_id: 'c1',
      message: {
        id: 'm1',
        conversation_id: 'c1',
        role: 'assistant',
        content: 'Hello back',
        extra_data: null,
        created_at: '',
      },
    });

    render(<Chat mode="general" />);
    const input = screen.getByPlaceholderText('Type a message...');
    fireEvent.change(input, { target: { value: 'Hi' } });
    fireEvent.click(screen.getByText('Send'));

    await waitFor(() => {
      expect(screen.getByText('Hello back')).toBeInTheDocument();
    });
    expect(sendMessage).toHaveBeenCalled();
  });

  it('shows loading state while sending', async () => {
    let resolve: ((value: unknown) => void) | undefined;
    (sendMessage as ReturnType<typeof vi.fn>).mockImplementation(
      () =>
        new Promise(r => {
          resolve = r;
        })
    );
    render(<Chat mode="general" />);
    const input = screen.getByPlaceholderText('Type a message...');
    fireEvent.change(input, { target: { value: 'Hi' } });
    fireEvent.click(screen.getByText('Send'));
    expect(screen.getByText('Thinking...')).toBeInTheDocument();
    resolve!({
      id: '1',
      conversation_id: 'c1',
      message: {
        id: 'm1',
        conversation_id: 'c1',
        role: 'assistant',
        content: 'ok',
        extra_data: null,
        created_at: '',
      },
    });
  });

  it('renders citations as clickable links', async () => {
    (sendMessage as ReturnType<typeof vi.fn>).mockResolvedValue({
      id: '1',
      conversation_id: 'c1',
      message: {
        id: 'm1',
        conversation_id: 'c1',
        role: 'assistant',
        content: 'Answer',
        extra_data: {
          citations: [
            {
              source: 'web',
              source_id: 's1',
              title: 'Example Site',
              url: 'https://example.com',
              snippet: 'snippet text',
              status: 'success',
            },
          ],
        },
        created_at: '',
      },
    });

    render(<Chat mode="research" />);
    const input = screen.getByPlaceholderText('Type a message...');
    fireEvent.change(input, { target: { value: 'search' } });
    fireEvent.click(screen.getByText('Send'));

    await waitFor(() => {
      const link = screen.getByText('Example Site');
      expect(link).toBeInTheDocument();
      expect(link.getAttribute('href')).toBe('https://example.com');
    });
  });

  it('shows upload error for invalid file type', () => {
    render(<Chat mode="general" />);
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['x'], 'bad.exe', { type: 'application/x-msdownload' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    expect(screen.getByText(/Unsupported file type/)).toBeInTheDocument();
  });

  it('uploads valid file and sends with content', async () => {
    (uploadFiles as ReturnType<typeof vi.fn>).mockResolvedValue([
      { filename: 'doc.txt', file_size: 4, content: 'hello' },
    ]);
    (sendMessage as ReturnType<typeof vi.fn>).mockResolvedValue({
      id: '1',
      conversation_id: 'c1',
      message: {
        id: 'm1',
        conversation_id: 'c1',
        role: 'assistant',
        content: 'received',
        extra_data: null,
        created_at: '',
      },
    });

    render(<Chat mode="document" />);
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['hello'], 'doc.txt', { type: 'text/plain' });
    fireEvent.change(fileInput, { target: { files: [file] } });

    const input = screen.getByPlaceholderText('Type a message...');
    fireEvent.change(input, { target: { value: 'read this' } });
    fireEvent.click(screen.getByText('Send'));

    await waitFor(() => {
      expect(screen.getByText('received')).toBeInTheDocument();
    });
    expect(uploadFiles).toHaveBeenCalled();
  });
});
