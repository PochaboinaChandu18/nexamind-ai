import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { History } from './History';
import { listConversations, getMessages, deleteConversation } from '../services/chat';

vi.mock('../services/chat', () => ({
  listConversations: vi.fn(),
  getMessages: vi.fn(),
  deleteConversation: vi.fn(),
}));

describe('History component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows loading state when fetching conversations', () => {
    (listConversations as ReturnType<typeof vi.fn>).mockImplementation(() => new Promise(() => {}));
    render(<History />);
    expect(screen.getByText('Conversations')).toBeInTheDocument();
    expect(document.querySelector('.spinner')).toBeInTheDocument();
  });

  it('renders empty state when no conversations exist', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [],
      total_count: 0,
    });

    render(<History />);

    await waitFor(() => {
      expect(screen.getByText(/No conversations yet/)).toBeInTheDocument();
    });
    expect(
      screen.getByText(/Your chat history will appear here after you use the AI Chat feature/)
    ).toBeInTheDocument();
  });

  it('renders conversation list', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [
        {
          id: 'conv-1',
          title: 'My Chat 1',
          created_at: '2026-12-30T10:00:00Z',
        },
        {
          id: 'conv-2',
          title: 'My Chat 2',
          created_at: '2026-12-31T14:00:00Z',
        },
      ],
      total_count: 2,
    });

    render(<History />);

    await waitFor(() => {
      expect(screen.getByText('My Chat 1')).toBeInTheDocument();
      expect(screen.getByText('My Chat 2')).toBeInTheDocument();
    });
  });

  it('displays error message when loading fails', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockRejectedValue(new Error('Network error'));

    render(<History />);

    await waitFor(() => {
      expect(screen.getByText(/Network error/)).toBeInTheDocument();
    });
  });

  it('loads messages when conversation is selected', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [
        {
          id: 'conv-1',
          title: 'Test Conversation',
          created_at: '2026-12-30T10:00:00Z',
        },
      ],
      total_count: 1,
    });

    (getMessages as ReturnType<typeof vi.fn>).mockResolvedValue({
      messages: [
        {
          id: 'msg-1',
          conversation_id: 'conv-1',
          role: 'user',
          content: 'Hello',
          created_at: '2026-12-30T10:00:00Z',
        },
        {
          id: 'msg-2',
          conversation_id: 'conv-1',
          role: 'assistant',
          content: 'Hi there!',
          created_at: '2026-12-30T10:01:00Z',
        },
      ],
      total_count: 2,
    });

    render(<History />);

    const convButton = await screen.findByText('Test Conversation');
    fireEvent.click(convButton);

    await waitFor(() => {
      expect(screen.getByText('Messages')).toBeInTheDocument();
      expect(screen.getByText('Hello')).toBeInTheDocument();
      expect(screen.getByText('Hi there!')).toBeInTheDocument();
    });
  });

  it('shows message loading spinner', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [{ id: 'conv-1', title: 'Test', created_at: '2026-12-30T10:00:00Z' }],
      total_count: 1,
    });

    (getMessages as ReturnType<typeof vi.fn>).mockImplementation(() => new Promise(() => {}));

    render(<History />);

    const convButton = await screen.findByText('Test');
    fireEvent.click(convButton);

    await waitFor(() => {
      expect(screen.getByText('Messages')).toBeInTheDocument();
    });
  });

  it('deletes conversation after confirmation', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [{ id: 'conv-1', title: 'Test', created_at: '2026-12-30T10:00:00Z' }],
      total_count: 1,
    });

    (deleteConversation as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);

    // Mock window.confirm
    const originalConfirm = window.confirm;
    window.confirm = vi.fn().mockReturnValue(true);

    render(<History />);

    const convButton = await screen.findByText('Test');
    fireEvent.click(convButton);

    const deleteButton = screen.getByRole('button', { name: /Delete conversation/i });
    fireEvent.click(deleteButton);

    await waitFor(() => {
      expect(deleteConversation).toHaveBeenCalledWith('conv-1');
    });

    window.confirm = originalConfirm;
  });

  it('does not delete conversation when cancelled', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [{ id: 'conv-1', title: 'Test', created_at: '2026-12-30T10:00:00Z' }],
      total_count: 1,
    });

    const originalConfirm = window.confirm;
    window.confirm = vi.fn().mockReturnValue(false);

    render(<History />);

    const convButton = await screen.findByText('Test');
    fireEvent.click(convButton);

    const deleteButton = screen.getByRole('button', { name: /Delete conversation/i });
    fireEvent.click(deleteButton);

    expect(deleteConversation).not.toHaveBeenCalled();

    window.confirm = originalConfirm;
  });

  it('closes conversation view when × Close button is clicked', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [{ id: 'conv-1', title: 'Test', created_at: '2026-12-30T10:00:00Z' }],
      total_count: 1,
    });

    (getMessages as ReturnType<typeof vi.fn>).mockResolvedValue({
      messages: [],
      total_count: 0,
    });

    render(<History />);

    const convButton = await screen.findByText('Test');
    fireEvent.click(convButton);

    await waitFor(() => {
      expect(screen.getByText('× Close')).toBeInTheDocument();
    });

    const closeButton = screen.getByText('× Close');
    fireEvent.click(closeButton);

    expect(screen.queryByText('Messages')).not.toBeInTheDocument();
  });

  it('displays role labels correctly', async () => {
    (listConversations as ReturnType<typeof vi.fn>).mockResolvedValue({
      conversations: [{ id: 'conv-1', title: 'Test', created_at: '2026-12-30T10:00:00Z' }],
      total_count: 1,
    });

    (getMessages as ReturnType<typeof vi.fn>).mockResolvedValue({
      messages: [
        {
          id: 'msg-1',
          conversation_id: 'conv-1',
          role: 'user',
          content: 'User message',
          created_at: '2026-12-30T10:00:00Z',
        },
        {
          id: 'msg-2',
          conversation_id: 'conv-1',
          role: 'assistant',
          content: 'Assistant response',
          created_at: '2026-12-30T10:01:00Z',
        },
      ],
      total_count: 2,
    });

    render(<History />);

    const convButton = await screen.findByText('Test');
    fireEvent.click(convButton);

    await waitFor(() => {
      expect(screen.getByText('You')).toBeInTheDocument();
      expect(screen.getByText('Assistant')).toBeInTheDocument();
    });
  });
});
