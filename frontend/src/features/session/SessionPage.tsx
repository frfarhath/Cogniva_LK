// frontend/src/features/session/SessionPage.tsx
import { useCallback, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getDocument } from '../../api/endpoints';
import type { DocumentSummary } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { ResourceBody } from '../../components/ResourceBody';
import { Card } from '../../components/ui/Card';
import { Notice } from '../../components/ui/Notice';
import { POLL_MS } from '../../config/limits';
import { useResource } from '../../hooks/useResource';
import { useTopicParam } from '../../hooks/useTopicParam';
import { isTerminal } from '../../lib/documentStatus';
import { StatusBadge } from '../documents/StatusBadge';
import '../features.css';
import { DocumentTopicSelect } from './DocumentTopicSelect';
import { QuizTab } from './QuizTab';
import { SessionChat } from './SessionChat';
import { SessionProgress } from './SessionProgress';

type Tab = 'chat' | 'quiz' | 'progress';

const TABS: { id: Tab; label: string }[] = [
  { id: 'chat', label: 'Chat' },
  { id: 'quiz', label: 'Quiz' },
  { id: 'progress', label: 'Progress' },
];

const processing = (d: DocumentSummary) => !isTerminal(d.status);

export function SessionPage() {
  const { collectionId = '', documentId = '' } = useParams();
  const api = useApi();

  const load = useCallback(
    (signal: AbortSignal) => getDocument(api, documentId, signal),
    [api, documentId],
  );

  const { state, reload } = useResource(load, {
    refreshMs: POLL_MS,
    shouldRefresh: processing,
  });

  const [tab, setTab] = useState<Tab>('chat');
  const [topicId, setTopicId] = useTopicParam();
  const [progressRefreshKey, setProgressRefreshKey] = useState(0);

  const handleAttemptSubmitted = useCallback(() => {
    setProgressRefreshKey((current) => current + 1);
  }, []);

  const back = `/collections/${collectionId}`;

  return (
    <ResourceBody state={state} reload={reload}>
      {(doc) => {
        const usable =
          doc.status === 'ready' ||
          doc.status === 'partially_failed';

        return (
          <>
            <p>
              <Link to={back}>← Back to collection</Link>
            </p>

            <div className="page-head">
              <h1>{doc.original_filename}</h1>
              <StatusBadge status={doc.status} />
            </div>

            {!usable ? (
              <Card>
                <Notice kind={doc.status === 'failed' ? 'error' : 'info'}>
                  {doc.status === 'failed'
                    ? 'This PDF could not be processed. Go back and use Reprocess or upload it again.'
                    : 'This PDF is still being processed. This page updates automatically.'}
                </Notice>
              </Card>
            ) : (
              <>
                <nav
                  className="tabs"
                  role="tablist"
                  aria-label="Session"
                >
                  {TABS.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      role="tab"
                      aria-selected={tab === t.id}
                      onClick={() => setTab(t.id)}
                    >
                      {t.label}
                    </button>
                  ))}
                </nav>

                {tab !== 'progress' ? (
                  <div
                    className="inline-form"
                    style={{ marginBottom: 'var(--space-4)' }}
                  >
                    <DocumentTopicSelect
                      documentId={documentId}
                      value={topicId}
                      onChange={setTopicId}
                    />
                  </div>
                ) : null}

                {tab === 'chat' ? (
                  <SessionChat
                    collectionId={collectionId}
                    documentId={documentId}
                    topicId={topicId}
                  />
                ) : null}

                {tab === 'quiz' ? (
                  <QuizTab
                    collectionId={collectionId}
                    documentId={documentId}
                    topicId={topicId}
                    onAttemptSubmitted={handleAttemptSubmitted}
                  />
                ) : null}

                {tab === 'progress' ? (
                  <SessionProgress
                    documentId={documentId}
                    refreshKey={progressRefreshKey}
                  />
                ) : null}
              </>
            )}
          </>
        );
      }}
    </ResourceBody>
  );
}