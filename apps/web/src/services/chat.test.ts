import { describe, it, expect } from 'vitest';
import { validateFile } from './chat';

describe('Chat service - validateFile', () => {
  it('accepts PDF files under size limit', () => {
    const file = new File(['x'], 'doc.pdf', { type: 'application/pdf' });
    const r = validateFile(file);
    expect(r.valid).toBe(true);
    expect(r.errors).toHaveLength(0);
  });

  it('accepts TXT files', () => {
    const file = new File(['hello'], 'notes.txt', { type: 'text/plain' });
    const r = validateFile(file);
    expect(r.valid).toBe(true);
  });

  it('rejects unsupported extensions', () => {
    const file = new File(['x'], 'image.png', { type: 'image/png' });
    const r = validateFile(file);
    expect(r.valid).toBe(false);
    expect(r.errors.join(' ')).toContain('Unsupported file type');
  });

  it('rejects empty files', () => {
    const file = new File([], 'empty.txt', { type: 'text/plain' });
    const r = validateFile(file);
    expect(r.valid).toBe(false);
    expect(r.errors.join(' ')).toContain('empty');
  });
});
