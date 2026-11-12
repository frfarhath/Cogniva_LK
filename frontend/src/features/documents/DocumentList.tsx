//frontend/src/features/documents/DocumentList.tsx
import { BookOpen, RefreshCw, Trash2 } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';

import { deleteDocument, listDocuments, reprocessDocument } from '../../api/endpoints';
import { describeError } from '../../api/errors';
import type { DocumentSummary, Page } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Button } from '../../components/ui/Button';
import { ConfirmDialog } from '../../components/ui/ConfirmDialog';
import { Notice, type NoticeKind } from '../../components/ui/Notice';
import { Pagination } from '../../components/ui/Pagination';
import { SearchField } from '../../components/ui/SearchField';
import { DOCUMENT_PAGE_SIZE, POLL_MS } from '../../config/limits';
import { useResource } from '../../hooks/useResource';
import { hasActiveDocuments, isTerminal } from '../../lib/documentStatus';
import { asSinglePage, fetchAllPages } from '../../lib/fetchAll';
import { formatBytes, formatDate } from '../../lib/format';
import { StatusBadge } from './StatusBadge';

interface Props {
  collectionId: string;
  /** Bump to refetch (after an upload). */
  version: number;
  onChanged: () => void;
  pollMs?: number;
}

export function DocumentList({ collectionId, version, onChanged, pollMs = POLL_MS }: Props) {
  const api = useApi();
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState('');
  const searching = query.trim().length > 0;
  const needle = query.trim().toLowerCase();

  const load = useCallback(
    (signal: AbortSignal): Promise<Page<DocumentSummary>> =>
      searching
        ? // While searching, read every page so matches on other pages are found too.
          fetchAllPages(
            (o) => listDocuments(api, collectionId, { limit: DOCUMENT_PAGE_SIZE, offset: o }, signal),
            DOCUMENT_PAGE_SIZE,
          ).then((items) => asSinglePage(items, DOCUMENT_PAGE_SIZE))
        : listDocuments(api, collectionId, { limit: DOCUMENT_PAGE_SIZE, offset }, signal),
    // `version` is intentionally a dependency: changing it triggers a silent refetch.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [api, collectionId, offset, version, searching],
  );

  const { state, reload, refresh } = useResource(load, { refreshMs: pollMs, shouldRefresh: hasActiveDocuments });

  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<{ kind: NoticeKind; text: string } | null>(null);
  const [pendingDelete, setPendingDelete] = useState<DocumentSummary | null>(null);

  async function reprocess(document: DocumentSummary) {
    setBusyId(document.id);
    setMessage(null);
    try {
      await reprocessDocument(api, document.id);
      setMessage({ kind: 'info', text: `“${document.original_filename}” was queued for processing again.` });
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
      setMessage({ kind: 'success', text: `“${target.original_filename}” was deleted.` });
      if (count === 1 && offset > 0 && total > 0) setOffset(Math.max(0, offset - DOCUMENT_PAGE_SIZE));
      onChanged();
    } catch (error) {
      setMessage({ kind: 'error', text: describeError(error) });
    } finally {
      setBusyId(null);
      setPendingDelete(null);
    }
  }

  return (
    <section aria-labelledby="documents-heading" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="documents-heading" className="font-display font-bold text-lg text-slate-800 dark:text-slate-100">Documents</h2>
        <SearchField label="Search documents" placeholder="Search documents…" value={query} onChange={setQuery} />
      </div>

      {message ? <Notice kind={message.kind}>{message.text}</Notice> : null}

      <ResourceBody state={state} reload={reload}>
        {(page) => {
          const visible = searching ? page.items.filter((d) => d.original_filename.toLowerCase().includes(needle)) : page.items;
          return (
            <>
              {page.items.length === 0 ? (
                <div className="text-center py-10 text-slate-500 dark:text-slate-400">
                  <p className="font-display font-semibold text-slate-600 dark:text-slate-300">No documents yet.</p>
                  <p className="text-sm">Upload a PDF above to get started.</p>
                </div>
              ) : visible.length === 0 ? (
                <div className="text-center py-10 text-slate-500 dark:text-slate-400">
                  <p className="font-display font-semibold">No documents match “{query.trim()}”.</p>
                </div>
              ) : (
                <ul className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
                  {visible.map((document) => {
                    const usable = document.status === 'ready' || document.status === 'partially_failed';
                    const inner = (
                      <div className="flex items-start gap-3 pr-8">
                        <div className="w-10 h-10 rounded-xl bg-brand-50 dark:bg-brand-500/10 flex items-center justify-center flex-shrink-0">
                          <BookOpen size={18} className="text-brand-500" aria-hidden="true" />
                        </div>
                        <div className="min-w-0">
                          <p className="font-display font-semibold text-slate-800 dark:text-slate-100 break-words">{document.original_filename}</p>
                          <span className="text-xs text-slate-400 block mt-0.5">
                            {formatBytes(document.size_bytes)}
                            {document.page_count ? ` · ${document.page_count} pages` : ''}
                            {' · added '}
                            {formatDate(document.created_at)}
                          </span>
                        </div>
                      </div>
                    );
                    return (
                      <li key={document.id} className="group relative bg-white dark:bg-surface-darkcard rounded-2xl p-5 shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40 hover:border-brand-300 dark:hover:border-brand-500/40 transition-all">
                        <button
                          type="button"
                          disabled={busyId === document.id}
                          onClick={() => setPendingDelete(document)}
                          aria-label={`Delete ${document.original_filename}`}
                          className="absolute top-3 right-3 w-7 h-7 rounded-lg bg-red-50 dark:bg-red-500/10 flex items-center justify-center text-red-400 hover:text-red-600 md:opacity-0 md:group-hover:opacity-100 focus:opacity-100 transition-all disabled:opacity-40"
                        >
                          <Trash2 size={13} aria-hidden="true" />
                        </button>

                        {usable ? (
                          <Link to={`/collections/${collectionId}/documents/${document.id}`} className="block rounded-xl">
                            {inner}
                          </Link>
                        ) : (
                          inner
                        )}

                        {document.error ? (
                          <p className="mt-3 text-xs text-red-500 break-words">
                            {document.error.stage ? `Stage: ${document.error.stage} · ` : ''}
                            Code: {document.error.code}
                            {document.error.message ? ` — ${document.error.message}` : ''}
                          </p>
                        ) : null}

                        <div className="mt-4 flex items-center justify-between gap-2 flex-wrap">
                          <StatusBadge status={document.status} />
                          <span className="flex items-center gap-2">
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={!isTerminal(document.status) || busyId === document.id}
                              onClick={() => reprocess(document)}
                              aria-label={`Reprocess ${document.original_filename}`}
                              icon={<RefreshCw size={13} aria-hidden="true" />}
                            >
                              Reprocess
                            </Button>
                            {usable ? (
                              <Link to={`/collections/${collectionId}/documents/${document.id}`} className="text-xs font-display font-semibold text-brand-500 hover:text-brand-600" aria-label={`Study ${document.original_filename}`}>
                                Study →
                              </Link>
                            ) : null}
                          </span>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}

              <Pagination total={page.total} limit={page.limit} offset={page.offset} onChange={setOffset} />

              {pendingDelete ? (
                <ConfirmDialog
                  title="Delete this document?"
                  message={`“${pendingDelete.original_filename}” and its extracted text, topics and search data will be removed. This cannot be undone.`}
                  confirmLabel="Delete document"
                  busy={busyId === pendingDelete.id}
                  onConfirm={() => confirmDelete(page.total, page.items.length)}
                  onCancel={() => setPendingDelete(null)}
                />
              ) : null}
            </>
          );
        }}
      </ResourceBody>
    </section>
  );
}
