//frontend/src/features/documents/UploadPanel.test.tsx
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { makeFakeApi } from '../../test/fakeApi';
import { UploadPanel } from './UploadPanel';

const api = vi.hoisted(() => ({ current: null as unknown }));
vi.mock('../../auth/ApiProvider', () => ({ useApi: () => api.current }));

const pdf = (name: string) => new File(['%PDF-1.4'], name, { type: 'application/pdf' });
const user = userEvent.setup({ applyAccept: false });

// ProcessingCard renders a router <Link>, so the panel must be inside a router.
const renderPanel = (onUploaded: () => void = vi.fn()) =>
  render(
    <MemoryRouter>
      <UploadPanel collectionId="c1" onUploaded={onUploaded} />
    </MemoryRouter>,
  );

describe('UploadPanel', () => {
  let fake: ReturnType<typeof makeFakeApi>;
  beforeEach(() => {
    fake = makeFakeApi();
    // ProcessingCard polls GET /documents/:id for each accepted file.
    fake.get.mockResolvedValue({
      id: 'd1',
      original_filename: 'a.pdf',
      status: 'ready',
      chunk_count: 3,
      error: null,
    });
    api.current = fake;
  });

  it('rejects non-PDF files locally without calling the API', async () => {
    renderPanel();
    await user.upload(screen.getByLabelText('Choose PDF files'), new File(['x'], 'notes.txt', { type: 'text/plain' }));
    expect(screen.getByText(/notes.txt: only .pdf files/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Upload/ })).not.toBeInTheDocument();
    expect(fake.post).not.toHaveBeenCalled();
  });

  it('uploads once and shows a result per file', async () => {
    fake.post.mockResolvedValue({
      accepted: 1, duplicates: 1, rejected: 1,
      results: [
        { filename: 'a.pdf', outcome: 'accepted', document_id: 'd1', error_code: null, message: null },
        { filename: 'b.pdf', outcome: 'duplicate', document_id: 'd2', error_code: null, message: 'dup' },
        { filename: 'c.pdf', outcome: 'rejected', document_id: null, error_code: 'not_a_pdf', message: 'The file content is not a PDF.' },
      ],
    });
    const onUploaded = vi.fn();
    renderPanel(onUploaded);
    await user.upload(screen.getByLabelText('Choose PDF files'), [pdf('a.pdf'), pdf('b.pdf'), pdf('c.pdf')]);
    await user.click(screen.getByRole('button', { name: 'Upload 3 files' }));
    expect(await screen.findByText('1 accepted, 1 duplicate, 1 rejected.')).toBeInTheDocument();
    expect(screen.getByText('Already in this collection')).toBeInTheDocument();
    expect(screen.getByText(/The file content is not a PDF/)).toBeInTheDocument();
    // The accepted file gets a staged card that ends in "Start Studying".
    expect(await screen.findByText('Your session is ready!')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Start Studying/ })).toHaveAttribute('href', '/collections/c1/documents/d1');
    expect(fake.post).toHaveBeenCalledTimes(1);
    expect(onUploaded).toHaveBeenCalledTimes(1);
  });

  it('keeps the selection and never retries when the upload fails', async () => {
    const { ApiError } = await import('../../api/errors');
    fake.post.mockRejectedValue(new ApiError({ status: 413, code: 'payload_too_large', message: 'x' }));
    renderPanel();
    await user.upload(screen.getByLabelText('Choose PDF files'), pdf('a.pdf'));
    await user.click(screen.getByRole('button', { name: 'Upload 1 file' }));
    expect(await screen.findByText(/The upload is too large/)).toBeInTheDocument();
    expect(fake.post).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'Upload 1 file' })).toBeEnabled();
  });
});