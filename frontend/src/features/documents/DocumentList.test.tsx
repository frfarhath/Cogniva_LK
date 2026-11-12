
// frontend/src/features/documents/DocumentList.tsx


import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { DocumentSummary, Page } from '../../api/types';
import { makeFakeApi } from '../../test/fakeApi';
import { DocumentList } from './DocumentList';

const api = vi.hoisted(() => ({
  current: null as unknown,
}));

const endpointMocks = vi.hoisted(() => ({
  listDocuments: vi.fn(),
  deleteDocument: vi.fn(),
  reprocessDocument: vi.fn(),
}));

vi.mock('../../auth/ApiProvider', () => ({
  useApi: () => api.current,
}));

vi.mock('../../api/endpoints', () => endpointMocks);

const COLLECTION_ID = 'collection-1';

function makeDocument(
  overrides: Partial<DocumentSummary> = {},
): DocumentSummary {
  return {
    id: 'document-1',
    collection_id: COLLECTION_ID,
    original_filename: 'biology-notes.pdf',
    size_bytes: 1024 * 1024,
    page_count: 12,
    status: 'ready',
    error: null,
    created_at: '2026-01-15T10:00:00Z',
    processed_at: '2026-01-15T10:01:00Z',
    ...overrides,
  };
}

function makePage(
  items: DocumentSummary[],
  overrides: Partial<Page<DocumentSummary>> = {},
): Page<DocumentSummary> {
  return {
    items,
    total: items.length,
    limit: 20,
    offset: 0,
    ...overrides,
  };
}

function renderDocumentList(
  onChanged = vi.fn(),
  version = 0,
) {
  return {
    onChanged,
    ...render(
      <MemoryRouter>
        <DocumentList
          collectionId={COLLECTION_ID}
          version={version}
          onChanged={onChanged}
          pollMs={0}
        />
      </MemoryRouter>,
    ),
  };
}

describe('DocumentList', () => {
  beforeEach(() => {
    vi.clearAllMocks();

    api.current = makeFakeApi();

    endpointMocks.listDocuments.mockResolvedValue(makePage([]));
    endpointMocks.deleteDocument.mockResolvedValue(undefined);
    endpointMocks.reprocessDocument.mockResolvedValue(undefined);
  });

  it('shows the empty state when there are no documents', async () => {
    renderDocumentList();

    expect(await screen.findByText('No documents yet.')).toBeInTheDocument();
    expect(screen.getByText('Upload a PDF above to get started.')).toBeInTheDocument();
  });

  it('displays document information and its status', async () => {
    const document = makeDocument();

    endpointMocks.listDocuments.mockResolvedValue(makePage([document]));

    renderDocumentList();

    expect(await screen.findByText('biology-notes.pdf')).toBeInTheDocument();
    expect(screen.getByText('Ready')).toBeInTheDocument();
    expect(screen.getByText(/1\.0 MB/)).toBeInTheDocument();
    expect(screen.getByText(/12 pages/)).toBeInTheDocument();
  });

  it('disables reprocessing while a document is still processing', async () => {
    const document = makeDocument({
      status: 'extracting',
    });

    endpointMocks.listDocuments.mockResolvedValue(makePage([document]));

    renderDocumentList();

    const reprocessButton = await screen.findByRole('button', {
      name: 'Reprocess biology-notes.pdf',
    });

    expect(reprocessButton).toBeDisabled();
  });

  it('reprocesses a completed document', async () => {
    const user = userEvent.setup();
    const document = makeDocument();

    endpointMocks.listDocuments.mockResolvedValue(makePage([document]));

    renderDocumentList();

    const reprocessButton = await screen.findByRole('button', {
      name: 'Reprocess biology-notes.pdf',
    });

    await user.click(reprocessButton);

    await waitFor(() => {
      expect(endpointMocks.reprocessDocument).toHaveBeenCalledWith(
        expect.anything(),
        document.id,
      );
    });

    expect(
      await screen.findByText(/biology-notes\.pdf.*queued for processing again/i),
    ).toBeInTheDocument();
  });

  it('opens the delete confirmation dialog', async () => {
    const user = userEvent.setup();
    const document = makeDocument();

    endpointMocks.listDocuments.mockResolvedValue(makePage([document]));

    renderDocumentList();

    await user.click(
      await screen.findByRole('button', {
        name: 'Delete biology-notes.pdf',
      }),
    );

    expect(
      screen.getByRole('dialog', { name: 'Delete this document?' }),
    ).toBeInTheDocument();

    expect(
      screen.getByText(/biology-notes\.pdf.*cannot be undone/i),
    ).toBeInTheDocument();

    expect(endpointMocks.deleteDocument).not.toHaveBeenCalled();
  });

  it('cancels deletion without calling the delete endpoint', async () => {
    const user = userEvent.setup();
    const document = makeDocument();

    endpointMocks.listDocuments.mockResolvedValue(makePage([document]));

    renderDocumentList();

    await user.click(
      await screen.findByRole('button', {
        name: 'Delete biology-notes.pdf',
      }),
    );

    await user.click(
      within(screen.getByRole('dialog')).getByRole('button', {
        name: 'Cancel',
      }),
    );

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(endpointMocks.deleteDocument).not.toHaveBeenCalled();
  });

  it('deletes a document after confirmation and notifies the parent', async () => {
    const user = userEvent.setup();
    const document = makeDocument();
    const onChanged = vi.fn();

    endpointMocks.listDocuments.mockResolvedValue(makePage([document]));

    renderDocumentList(onChanged);

    await user.click(
      await screen.findByRole('button', {
        name: 'Delete biology-notes.pdf',
      }),
    );

    await user.click(
      within(screen.getByRole('dialog')).getByRole('button', {
        name: 'Delete document',
      }),
    );

    await waitFor(() => {
      expect(endpointMocks.deleteDocument).toHaveBeenCalledWith(
        expect.anything(),
        document.id,
      );
    });

    await waitFor(() => {
      expect(onChanged).toHaveBeenCalledTimes(1);
    });

    expect(
      await screen.findByText(/biology-notes\.pdf.*was deleted/i),
    ).toBeInTheDocument();

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('loads the next page when Next is clicked', async () => {
    const user = userEvent.setup();

    const firstPage = makePage(
      [makeDocument()],
      { total: 25, limit: 20, offset: 0 },
    );

    const secondPage = makePage(
      [
        makeDocument({
          id: 'document-2',
          original_filename: 'chemistry-notes.pdf',
        }),
      ],
      { total: 25, limit: 20, offset: 20 },
    );

    endpointMocks.listDocuments
      .mockResolvedValueOnce(firstPage)
      .mockResolvedValueOnce(secondPage);

    renderDocumentList();

    expect(await screen.findByText('biology-notes.pdf')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Next' }));

    expect(await screen.findByText('chemistry-notes.pdf')).toBeInTheDocument();

    await waitFor(() => {
      expect(endpointMocks.listDocuments).toHaveBeenLastCalledWith(
        expect.anything(),
        COLLECTION_ID,
        { limit: 20, offset: 20 },
        expect.any(AbortSignal),
      );
    });
  });
});
