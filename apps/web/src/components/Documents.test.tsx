import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import Documents from './Documents';

vi.mock('../services/documents', async () => {
  const actual = await vi.importActual<Record<string, unknown>>('../services/documents');
  return {
    ...actual,
    extractDocument: vi.fn(),
    documentQA: vi.fn(),
    summarizeText: vi.fn(),
    extractActionItems: vi.fn(),
    organizeTasks: vi.fn(),
    fileToBase64: vi.fn(),
  };
});

vi.mock('../services/chat', async () => {
  const actual = await vi.importActual<Record<string, unknown>>('../services/chat');
  return {
    ...actual,
    validateFile: vi.fn().mockReturnValue({ valid: true, errors: [] }),
  };
});

import {
  extractDocument,
  documentQA,
  summarizeText,
  extractActionItems,
  organizeTasks,
  fileToBase64,
} from '../services/documents';

describe('Documents component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders the document upload section', () => {
    render(<Documents />);
    expect(screen.getByRole('heading', { name: /documents/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /extract/i })).toBeInTheDocument();
  });

  it('extracts document content and displays chunks', async () => {
    (fileToBase64 as ReturnType<typeof vi.fn>).mockResolvedValue('base64content');
    (extractDocument as ReturnType<typeof vi.fn>).mockResolvedValue({
      filename: 'test.txt',
      char_count: 100,
      chunk_count: 2,
      chunks: [
        { index: 0, content: 'First chunk content' },
        { index: 1, content: 'Second chunk content' },
      ],
    });

    render(<Documents />);

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['test content'], 'test.txt', { type: 'text/plain' });
    fireEvent.change(fileInput, { target: { files: [file] } });

    fireEvent.click(screen.getByRole('button', { name: /extract/i }));

    await waitFor(() => {
      expect(screen.getByText(/extracted 2 chunks/i)).toBeInTheDocument();
    });
    expect(extractDocument).toHaveBeenCalled();
  });

  it('performs Q&A on extracted content', async () => {
    (extractDocument as ReturnType<typeof vi.fn>).mockResolvedValue({
      filename: 'test.txt',
      char_count: 50,
      chunk_count: 1,
      chunks: [{ index: 0, content: 'Paris is the capital of France.' }],
    });

    (documentQA as ReturnType<typeof vi.fn>).mockResolvedValue({
      answer: 'Paris',
      references: [],
    });

    render(<Documents />);

    // Extract document first
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['Paris is the capital of France.'], 'test.txt', { type: 'text/plain' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(screen.getByRole('button', { name: /extract/i }));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /document/i })).toBeInTheDocument();
    });

    // Select Q&A tab
    fireEvent.click(screen.getByRole('button', { name: /document q&a/i }));

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/ask a question about the document/i)).toBeInTheDocument();
    });

    // Ask question
    const questionInput = screen.getByPlaceholderText(/ask a question about the document/i);
    fireEvent.change(questionInput, { target: { value: 'What is the capital?' } });
    fireEvent.click(screen.getByTestId('ask-button'));

    await waitFor(() => {
      expect(documentQA).toHaveBeenCalledWith('What is the capital?', [
        { index: 0, content: 'Paris is the capital of France.' },
      ]);
    });
  });

  it('summarizes document content', async () => {
    (extractDocument as ReturnType<typeof vi.fn>).mockResolvedValue({
      filename: 'test.txt',
      char_count: 100,
      chunk_count: 1,
      chunks: [{ index: 0, content: 'Long text to summarize' }],
    });

    (summarizeText as ReturnType<typeof vi.fn>).mockResolvedValue({
      summary: 'Summary text',
    });

    render(<Documents />);

    // Extract document first
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['Long text to summarize'], 'test.txt', { type: 'text/plain' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(screen.getByRole('button', { name: /extract/i }));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /document/i })).toBeInTheDocument();
    });

    // Select Summarization tab
    fireEvent.click(screen.getByRole('button', { name: /summarization/i }));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /summarization/i })).toBeInTheDocument();
    });

    // Click Summarize
    fireEvent.click(screen.getByRole('button', { name: /summarize/i }));

    await waitFor(() => {
      expect(summarizeText).toHaveBeenCalled();
    });
  });

  it('extracts action items', async () => {
    (extractDocument as ReturnType<typeof vi.fn>).mockResolvedValue({
      filename: 'test.txt',
      char_count: 50,
      chunk_count: 1,
      chunks: [{ index: 0, content: 'Buy milk and walk the dog.' }],
    });

    (extractActionItems as ReturnType<typeof vi.fn>).mockResolvedValue({
      action_items: ['Buy milk', 'Walk the dog'],
      action_items_raw: 'Buy milk and walk the dog.',
    });

    render(<Documents />);

    // Extract document first
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(['Buy milk and walk the dog.'], 'test.txt', { type: 'text/plain' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(screen.getByRole('button', { name: /extract/i }));

    await waitFor(() => {
      expect(screen.getByText(/extracted 1 chunk/i)).toBeInTheDocument();
    });

    // Select Action Items tab
    fireEvent.click(screen.getByRole('button', { name: /action items/i }));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /action items/i })).toBeInTheDocument();
    });

    // Extract action items
    fireEvent.click(screen.getByRole('button', { name: /extract action items/i }));

    await waitFor(() => {
      expect(extractActionItems).toHaveBeenCalled();
      expect(screen.getByText('Buy milk')).toBeInTheDocument();
    });
  });

  it('organizes tasks by category', async () => {
    (organizeTasks as ReturnType<typeof vi.fn>).mockResolvedValue({
      organized: ['Buy milk', 'Walk dog', 'Read book'],
    });

    render(<Documents />);

    // Select Task Organization tab
    fireEvent.click(screen.getByRole('button', { name: /task organization/i }));

    // Enter tasks
    const textarea = screen.getByPlaceholderText(/one task per line/i);
    fireEvent.change(textarea, { target: { value: 'Buy milk\nWalk dog\nRead book' } });

    // Click Organize
    fireEvent.click(screen.getByRole('button', { name: /organize/i }));

    await waitFor(() => {
      expect(organizeTasks).toHaveBeenCalledWith(['Buy milk', 'Walk dog', 'Read book']);
    });

    await waitFor(() => {
      const otherLabels = screen.getAllByText(/other:/i);
      expect(otherLabels).toHaveLength(3);
    });
  });

  it('shows placeholder when section selected without extracted document', async () => {
    render(<Documents />);

    // Select Q&A tab without extracting a document
    fireEvent.click(screen.getByRole('button', { name: /document q&a/i }));

    await waitFor(() => {
      expect(screen.getByText(/please extract a document first/i)).toBeInTheDocument();
    });
  });
});
