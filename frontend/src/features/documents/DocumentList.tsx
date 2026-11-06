
// frontend/src/features/documents/DocumentList.tsx

import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';

import { deleteDocument, listDocuments, reprocessDocument } from '../../api/endpoints';
import { describeError } from '../../api/errors';
import type { DocumentSummary } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Notice, type NoticeKind } from '../../components/ui/Notice';
import { Pagination } from '../../components/ui/Pagination';
import { DOCUMENT_PAGE_SIZE, POLL_MS } from '../../config/limits';
import { useResource } from '../../hooks/useResource';
import { hasActiveDocuments, isTerminal } from '../../lib/documentStatus';
import { formatBytes, formatDate } from '../../lib/format';
import { StatusBadge } from './StatusBadge';

import './documents.css';

interface Props {
  collectionId: string;
  /** Bump to refetch (after an upload). */
  version: number;
  onChanged: () => void;
  pollMs?: number;
}

export function DocumentList({
  collectionId,
  version,
  onChanged,
  pollMs = POLL_MS,
}: Props) {
  const api = useApi();
  const [offset, setOffset] = useState(0);

  const load = useCallback(
    (signal: AbortSignal) =>
      listDocuments(
        api,
        collectionId,
        { limit: DOCUMENT_PAGE_SIZE, offset },
        signal,
      ),
    // `version` is intentionally a dependency: changing it triggers a silent refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [api, collectionId, offset, version],
  );

  const { state, reload, refresh } = useResource(load, {
    refreshMs: pollMs,
    shouldRefresh: hasActiveDocuments,
  });

  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<{
    kind: NoticeKind;
    text: string;
  } | null>(null);
  const [pendingDelete, setPendingDelete] =
    useState<DocumentSummary | null>(null);

  async function reprocess(document: DocumentSummary) {
    setBusyId(document.id);
    setMessage(null);

    try {
      await reprocessDocument(api, document.id);
      setMessage({
        kind: 'info',
        text: `“${document.original_filename}” was queued for processing again.`,
      });
      refresh();
    } catch (error) {
      setMessage({ kind: 'error', text: describeError(error) });
    } finally {
      setBusyId(null);
    }
  }

  async function confirmDelete(total: number, count: number) {
    if (!pendingDelete) return;

    const target = pendingDelete;
    setBusyId(target.id);

    try {
      await deleteDocument(api, target.id);

      setMessage({
        kind: 'success',
        text: `“${target.original_filename}” was deleted.`,
      });

      if (count === 1 && offset > 0 && total > 0) {
        setOffset(Math.max(0, offset - DOCUMENT_PAGE_SIZE));
      }

      onChanged();
    } catch (error) {
      setMessage({ kind: 'error', text: describeError(error) });
    } finally {
      setBusyId(null);
      setPendingDelete(null);
    }
  }

  return (
    <Card title="Documents">
      <div className="stack">
        {message ? (
          <Notice kind={message.kind}>{message.text}</Notice>
        ) : null}

        <ResourceBody state={state} reload={reload}>
          {(page) => (
            <>
              {page.items.length === 0 ? (
                <div className="empty">
                  <p><strong>No documents yet.</strong></p>
                  <p>Upload a PDF above to get started.</p>
                </div>
              ) : (
                <ul className="doc-list">
                  {page.items.map((document) => {
                    const usable =
                      document.status === 'ready' ||
                      document.status === 'partially_failed';

                    return (
                      <li key={document.id}>
                        <div className="doc-list__main">
                          {usable ? (
                            <Link
                              className="doc-list__name"
                              to={`/collections/${collectionId}/documents/${document.id}`}
                            >
                              {document.original_filename}
                            </Link>
                          ) : (
                            <span className="doc-list__name">
                              {document.original_filename}
                            </span>
                          )}

                          <span className="muted">
                            {formatBytes(document.size_bytes)}
                            {document.page_count
                              ? ` · ${document.page_count} pages`
                              : ''}
                            {' · added '}
                            {formatDate(document.created_at)}
                          </span>

                          {document.error ? (
                            <span className="doc-list__error">
                              {document.error.stage
                                ? `Stage: ${document.error.stage} · `
                                : ''}
                              Code: {document.error.code}
                              {document.error.message
                                ? ` — ${document.error.message}`
                                : ''}
                            </span>
                          ) : null}
                        </div>

                        <StatusBadge status={document.status} />

                        <span className="row">
                          <Button
                            disabled={
                              !isTerminal(document.status) ||
                              busyId === document.id
                            }
                            onClick={() => reprocess(document)}
                            aria-label={`Reprocess ${document.original_filename}`}
                          >
                            Reprocess
                          </Button>

                          <Button
                            variant="danger"
                            disabled={busyId === document.id}
                            onClick={() => setPendingDelete(document)}
                            aria-label={`Delete ${document.original_filename}`}
                          >
                            Delete
                          </Button>
                        </span>
                      </li>
                    );
                  })}
                </ul>
              )}

              <Pagination
                total={page.total}
                limit={page.limit}
                offset={page.offset}
                onChange={setOffset}
              />

              {pendingDelete ? (
                <ConfirmDialog
                  title="Delete this document?"
                  message={`“${pendingDelete.original_filename}” and its extracted text, topics and search data will be removed. This cannot be undone.`}
                  confirmLabel="Delete document"
                  busy={busyId === pendingDelete.id}
                  onConfirm={() =>
                    confirmDelete(page.total, page.items.length)
                  }
                  onCancel={() => setPendingDelete(null)}
                />
              ) : null}
            </>
          )}
        </ResourceBody>
      </div>
    </Card>
  );
}
