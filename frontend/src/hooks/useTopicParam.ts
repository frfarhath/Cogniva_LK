//frontend/src/hooks/useTopicParam.ts
import { useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';

/** The selected topic id ('' = all topics), stored in the URL as ?topic=<id>. */
export function useTopicParam(): [string, (topicId: string) => void] {
  const [params, setParams] = useSearchParams();
  const value = params.get('topic') ?? '';
  const set = useCallback(
    (topicId: string) =>
      setParams(
        (previous) => {
          const next = new URLSearchParams(previous);
          if (topicId) next.set('topic', topicId);
          else next.delete('topic');
          return next;
        },
        { replace: true },
      ),
    [setParams],
  );
  return [value, set];
}