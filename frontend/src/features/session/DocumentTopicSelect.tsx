//frontend/src/features/session/DocumentTopicSelect.tsx
import { useCallback, useEffect, useMemo } from 'react';
import { listDocumentTopics } from '../../api/endpoints';
import { useApi } from '../../auth/ApiProvider';
import { SelectField } from '../../components/ui/SelectField';
import { useResource } from '../../hooks/useResource';

/** Topics found in THIS pdf only. '' = whole document. */
export function DocumentTopicSelect({ documentId, value, onChange }: {
  documentId: string; value: string; onChange: (id: string) => void;
}) {
  const api = useApi();
  const load = useCallback((s: AbortSignal) => listDocumentTopics(api, documentId, s), [api, documentId]);
  const { state } = useResource(load);

  const topics = useMemo(() => {
    const seen = new Map<string, string>();
    if (state.status === 'success') for (const t of state.data) if (!seen.has(t.topic_id)) seen.set(t.topic_id, t.topic_name);
    return [...seen];
  }, [state]);

  useEffect(() => {
    if (state.status === 'success' && value && !topics.some(([id]) => id === value)) onChange('');
  }, [state, topics, value, onChange]);

  return (
    <SelectField
      label="Topic"
      value={value}
      disabled={state.status === 'loading'}
      onChange={(e) => onChange(e.target.value)}
      options={[
        { value: '', label: topics.length ? 'Whole document' : 'Whole document (no topics detected)' },
        ...topics.map(([id, name]) => ({ value: id, label: name })),
      ]}
    />
  );
}