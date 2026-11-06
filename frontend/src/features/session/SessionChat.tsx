//frontend/src/features/session/SessionChat.tsx
import { useState } from 'react';
import { generateQuestions } from '../../api/endpoints';
import { ApiError, describeError } from '../../api/errors';
import { useApi } from '../../auth/ApiProvider';
import { Button } from '../../components/ui/Button';
import { Notice } from '../../components/ui/Notice';
import { useCooldown } from '../../hooks/useCooldown';
import { Conversation } from '../chat/ChatTab';
import { PracticeThread } from './PracticeThread';

export function SessionChat({ collectionId, documentId, topicId }: { collectionId: string; documentId: string; topicId: string }) {
  const api = useApi();
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<string | null>(null);
  const { cooling, start } = useCooldown(15_000);

  async function generate() {
    if (busy || cooling) return;
    setBusy(true); setError(null); setSummary(null);
    try {
      const r = await generateQuestions(api, collectionId, { kind: 'mcq', count: 5, topicId: topicId || undefined, documentId });
      setSummary(r.created > 0
        ? `${r.created} new question${r.created === 1 ? '' : 's'} added to the chat.`
        : 'No new questions could be made (duplicates or not enough text). Try another topic.');
      setVersion((v) => v + 1);
      requestAnimationFrame(() => document.getElementById('practice-anchor')?.scrollIntoView?.({ block: 'start' }));
    } catch (e) {
      setError(describeError(e));
      if (e instanceof ApiError && (e.code === 'llm_rate_limited' || e.code === 'rate_limited')) start();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack">
      {error ? <Notice kind="error">{error}</Notice> : null}
      {summary ? <Notice kind="info">{summary}</Notice> : null}
      <Conversation
        key={documentId}
        documentId={documentId}
        topicId={topicId}
        actions={<Button onClick={() => void generate()} disabled={busy || cooling}>
          {busy ? 'Generating…' : cooling ? 'Please wait…' : 'Generate 5 questions'}
        </Button>}
        afterMessages={<PracticeThread collectionId={collectionId} documentId={documentId} version={version} />}
      />
    </div>
  );
}