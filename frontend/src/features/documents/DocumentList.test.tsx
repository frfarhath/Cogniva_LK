//frontend/src/features/documents/DocumentList.test.tsx
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { DocumentSummary } from '../../api/types';
import { makeFakeApi } from '../../test/fakeApi';
import { DocumentList } from './DocumentList';

const api = vi.hoisted(() => ({ current: null as unknown }));
vi.mock('../../auth/ApiProvider', () => ({ useApi: () => api.current }));

const doc = (over: Partial<DocumentSummary>): DocumentSummary => ({
  id: 'd1', collection_id: 'c1', original_filename: 'bio.pdf', size_bytes: 2048, page_count: 3,
  status: 'ready', error: null, created_at: '2026-10-30T09:00:00Z', processed_at: null, ...over,
});
const page = (items: DocumentSummary[]) => ({ items, total: items.length, limit: 20, offset: 0 });

describe('DocumentList', () => {
  let fake: ReturnType<typeof makeFakeApi>;
  beforeEach(() => {
    fake = makeFakeApi();
    api.current = fake;
  });

  it('shows an empty state', async () => {
    fake.get.mockResolvedValue(page([]));
    render(<DocumentList collectionId="c1" version={0} onChanged={vi.fn()} />);
    expect(await screen.findByText('No documents yet.')).toBeInTheDocument();
  });

  it('polls until processing is terminal and shows failure details', async () => {
    fake.get
      .mockResolvedValueOnce(page([doc({ status: 'embedding' })]))
      .mockResolvedValue(page([doc({ status: 'failed', error: { stage: 'extracting', code: 'no_extractable_text', message: 'No text could be extracted.' } })]));
    render(<DocumentList collectionId="c1" version={0} onChanged={vi.fn()} pollMs={20} />);
    expect(await screen.findByText(/Processing: Embedding/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reprocess bio.pdf' })).toBeDisabled();
    expect(await screen.findByText('Failed')).toBeInTheDocument();
    expect(screen.getByText(/Code: no_extractable_text/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reprocess bio.pdf' })).toBeEnabled();
    const calls = fake.get.mock.calls.length;
    await new Promise((r) => setTimeout(r, 80));
    expect(fake.get.mock.calls.length).toBe(calls); // polling stopped
  });

  it('asks for confirmation before deleting, then deletes', async () => {
    fake.get.mockResolvedValue(page([doc({})]));
    fake.delete.mockResolvedValue(undefined);
    const onChanged = vi.fn();
    render(<DocumentList collectionId="c1" version={0} onChanged={onChanged} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Delete bio.pdf' }));
    expect(fake.delete).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Delete document' }));
    await waitFor(() => expect(fake.delete).toHaveBeenCalledWith('/api/v1/documents/d1'));
    expect(onChanged).toHaveBeenCalled();
  });

  it('reports a 409 from reprocess', async () => {
    const { ApiError } = await import('../../api/errors');
    fake.get.mockResolvedValue(page([doc({})]));
    fake.post.mockRejectedValue(new ApiError({ status: 409, code: 'document_busy', message: 'The document is still being processed.' }));
    render(<DocumentList collectionId="c1" version={0} onChanged={vi.fn()} />);
    await userEvent.click(await screen.findByRole('button', { name: 'Reprocess bio.pdf' }));
    expect(await screen.findByText(/still being processed/)).toBeInTheDocument();
  });
});