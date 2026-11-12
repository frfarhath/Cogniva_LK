//frontend/src/hooks/useDocumentTopics.ts
import { useCallback, useMemo } from 'react';
import { listDocumentTopics } from '../api/endpoints';
import { useApi } from '../auth/ApiProvider';
import { useResource } from './useResource';

/** Topics found in THIS pdf only, as unique [id, name] pairs. */
export function useDocumentTopics(documentId: string) {
  const api = useApi();
  const load = useCallback((s: AbortSignal) => listDocumentTopics(api, documentId, s), [api, documentId]);
  const { state } = useResource(load);
  const topics = useMemo(() => {
    const seen = new Map<string, string>();
    if (state.status === 'success') for (const t of state.data) if (!seen.has(t.topic_id)) seen.set(t.topic_id, t.topic_name);
    return [...seen] as [string, string][];
  }, [state]);
  return { topics, loaded: state.status !== 'loading' };
}
