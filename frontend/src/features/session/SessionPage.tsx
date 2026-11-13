
// frontend/src/features/session/SessionPage.tsx
import { BrainCircuit, MessageSquare, TrendingUp, type LucideIcon } from 'lucide-react';
import { useCallback, useState, type ReactNode } from 'react';
import { useParams } from 'react-router-dom';
import { getDocument, listDocuments } from '../../api/endpoints';
import type { DocumentSummary } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Notice } from '../../components/ui/Notice';
import { DOCUMENT_PAGE_SIZE, POLL_MS } from '../../config/limits';
import { useDocumentTopics } from '../../hooks/useDocumentTopics';
import { useResource } from '../../hooks/useResource';
import { useTopicParam } from '../../hooks/useTopicParam';
import { isTerminal } from '../../lib/documentStatus';
import { fetchAllPages } from '../../lib/fetchAll';
import { useCollections } from '../collections/CollectionsContext';
import { StatusBadge } from '../documents/StatusBadge';
import { ChatPanel } from './ChatPanel';
import { DocumentsPanel } from './DocumentsPanel';
import { QuizTab } from './QuizTab';
import { SessionProgress } from './SessionProgress';

type Tab = 'chat' | 'quiz' | 'progress';

const TABS: { id: Tab; label: string; icon: LucideIcon }[] = [
  { id: 'chat', label: 'Chat', icon: MessageSquare },
  { id: 'quiz', label: 'Quiz', icon: BrainCircuit },
  { id: 'progress', label: 'Progress', icon: TrendingUp },
];

const processing = (d: DocumentSummary) => !isTerminal(d.status);
const anyProcessing = (docs: DocumentSummary[]) => docs.some(processing);

function Scroller({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  return (
    <div className="flex-1 overflow-y-auto p-4 md:p-6 mesh-bg min-h-0">
      <div className={`${wide ? 'max-w-4xl' : 'max-w-2xl'} mx-auto`}>
        {children}
      </div>
    </div>
  );
}

export function SessionPage() {
  const { collectionId = '', documentId = '' } = useParams();
  const api = useApi();
  const { collections } = useCollections();

  const collectionName =
    (collections.status === 'success'
      ? collections.data.find((c) => c.id === collectionId)?.name
      : undefined) ?? 'Collection';

  const loadDoc = useCallback(
    (signal: AbortSignal) => getDocument(api, documentId, signal),
    [api, documentId],
  );

  const doc = useResource(loadDoc, {
    refreshMs: POLL_MS,
    shouldRefresh: processing,
  });

  const loadDocs = useCallback(
    (signal: AbortSignal) =>
      fetchAllPages(
        (offset) =>
          listDocuments(
            api,
            collectionId,
            { limit: DOCUMENT_PAGE_SIZE, offset },
            signal,
          ),
        DOCUMENT_PAGE_SIZE,
      ),
    [api, collectionId],
  );

  const docs = useResource(loadDocs, {
    refreshMs: POLL_MS,
    shouldRefresh: anyProcessing,
  });

  const [tab, setTab] = useState<Tab>('chat');
  const [rawTopic, setTopicId] = useTopicParam();
  const [progressKey, setProgressKey] = useState(0);

  const handleAttempt = useCallback(
    () => setProgressKey((key) => key + 1),
    [],
  );

  const { topics, loaded } = useDocumentTopics(documentId);

  const topicId =
    loaded && rawTopic && !topics.some(([id]) => id === rawTopic)
      ? ''
      : rawTopic;

  const documentList =
    docs.state.status === 'success' ? docs.state.data : [];

  return (
    <div className="flex flex-1 overflow-hidden min-h-0 w-full">
      <div className="flex-1 flex flex-col overflow-hidden min-w-0 min-h-0">
        <ResourceBody state={doc.state} reload={doc.reload}>
          {(d) => {
            const usable = d.status === 'ready' || d.status === 'partially_failed';

            if (!usable) {
              return (
                <div className="flex-1 flex items-center justify-center p-6 mesh-bg">
                  <div className="max-w-md w-full flex flex-col gap-3">
                    <div className="flex items-center gap-3">
                      <h1 className="font-display font-bold text-lg text-slate-800 dark:text-slate-100 break-words">
                        {d.original_filename}
                      </h1>
                      <StatusBadge status={d.status} />
                    </div>

                    <Notice kind={d.status === 'failed' ? 'error' : 'info'}>
                      {d.status === 'failed'
                        ? 'This PDF could not be processed. Go back and use Reprocess or upload it again.'
                        : 'This PDF is still being processed. This page updates automatically.'}
                    </Notice>
                  </div>
                </div>
              );
            }

            return (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 border-b border-slate-100 dark:border-slate-700 bg-white dark:bg-surface-darkcard flex-shrink-0">
                  <div className="flex items-center gap-3 min-w-0">
                    <h1 className="font-display font-bold text-base text-slate-800 dark:text-slate-100 truncate">
                      {d.original_filename}
                    </h1>

                    <StatusBadge status={d.status} />

                    <DocumentsPanel
                      collectionId={collectionId}
                      docs={documentList}
                      activeId={documentId}
                    />
                  </div>

                  <div
                    role="tablist"
                    aria-label="Session"
                    className="flex gap-1 p-1 rounded-2xl bg-slate-100 dark:bg-slate-800"
                  >
                    {TABS.map(({ id, label, icon: Icon }) => (
                      <button
                        key={id}
                        type="button"
                        role="tab"
                        aria-selected={tab === id}
                        onClick={() => setTab(id)}
                        className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-display font-semibold transition-all ${
                          tab === id
                            ? 'bg-brand-gradient text-white shadow-glow'
                            : 'text-slate-500 dark:text-slate-400 hover:text-brand-600 dark:hover:text-brand-400'
                        }`}
                      >
                        <Icon size={14} aria-hidden="true" />
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                {tab === 'chat' && (
                  <ChatPanel
                    key={documentId}
                    collectionId={collectionId}
                    documentId={documentId}
                    documentTitle={d.original_filename}
                    topicId={topicId}
                    topics={topics}
                    onTopicChange={setTopicId}
                  />
                )}

                {tab === 'quiz' && (
                  <Scroller>
                    <QuizTab
                      key={documentId}
                      collectionId={collectionId}
                      documentId={documentId}
                      topicId={topicId}
                      topics={topics}
                      onTopicChange={setTopicId}
                      onAttemptSubmitted={handleAttempt}
                    />
                  </Scroller>
                )}

                {tab === 'progress' && (
                  <Scroller wide>
                    <SessionProgress
                      documentId={documentId}
                      refreshKey={progressKey}
                    />
                  </Scroller>
                )}
              </>
            );
          }}
        </ResourceBody>
      </div>
    </div>
  );
}
