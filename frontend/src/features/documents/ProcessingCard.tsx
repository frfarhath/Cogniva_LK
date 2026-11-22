//frontend/src/features/documents/ProcessingCard.tsx
import { CheckCircle2, MessageSquare } from 'lucide-react';
import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { getDocument } from '../../api/endpoints';
import type { DocumentDetail, DocumentStatus } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { Notice } from '../../components/ui/Notice';
import { POLL_MS } from '../../config/limits';
import { useResource } from '../../hooks/useResource';
import { isTerminal } from '../../lib/documentStatus';

const STEPS = ['Uploading your document…', 'Reading content…', 'Organizing knowledge…', 'Creating topic map…', 'Finalizing your session…'];

function completedSteps(status: DocumentStatus): number {
  switch (status) {
    case 'pending':
    case 'validating':
    case 'extracting':
      return 1;
    case 'chunking':
    case 'embedding':
    case 'indexing':
      return 2;
    case 'extracting_topics':
      return 3;
    default:
      return STEPS.length;
  }
}

const keepPolling = (d: DocumentDetail) => Boolean(d) && !isTerminal(d.status);

export function ProcessingCard({ collectionId, documentId, filename }: { collectionId: string; documentId: string; filename: string }) {
  const api = useApi();
  const load = useCallback((signal: AbortSignal) => getDocument(api, documentId, signal), [api, documentId]);
  const { state } = useResource(load, { refreshMs: POLL_MS, shouldRefresh: keepPolling });
  if (state.status !== 'success' || !state.data) return null;
  const d = state.data;

  if (d.status === 'failed') {
    return <Notice kind="error">{filename}: {d.error?.message ?? 'Processing failed.'} Use Reprocess in the document list.</Notice>;
  }

  if (isTerminal(d.status)) {
    return (
      <div className="rounded-2xl bg-slate-50 dark:bg-slate-800/60 p-6 text-center flex flex-col items-center gap-2" role="status">
        <div className="w-14 h-14 rounded-full bg-emerald-100 dark:bg-emerald-500/20 flex items-center justify-center" aria-hidden="true">
          <CheckCircle2 size={28} className="text-emerald-500" />
        </div>
        <p className="font-display font-bold text-lg text-slate-800 dark:text-slate-100">Your session is ready!</p>
        <p className="text-sm text-slate-500 dark:text-slate-400"><span className="font-semibold text-brand-500">{d.chunk_count}</span> knowledge sections indexed</p>
        <p className="text-xs text-slate-400 break-all">{filename}</p>
        {d.status === 'partially_failed' && d.error?.message ? <Notice kind="warning">{d.error.message}</Notice> : null}
        <Link to={`/collections/${collectionId}/documents/${documentId}`} className="mt-2 inline-flex items-center gap-2 px-6 py-3 rounded-2xl bg-brand-gradient text-white text-sm font-display font-semibold shadow-glow hover:opacity-90">
          <MessageSquare size={16} aria-hidden="true" /> Start Studying
        </Link>
      </div>
    );
  }

  const done = completedSteps(d.status);
  return (
    <div className="rounded-2xl bg-slate-50 dark:bg-slate-800/60 p-5 flex flex-col gap-4" aria-live="polite">
      <p className="font-display font-semibold text-sm text-slate-700 dark:text-slate-200 break-all">{filename}</p>
      <div className="h-2 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden" role="progressbar" aria-valuemin={0} aria-valuemax={STEPS.length} aria-valuenow={done}>
        <div className="h-full bg-brand-gradient transition-all duration-500" style={{ width: `${(done / STEPS.length) * 100}%` }} />
      </div>
      <ol className="flex flex-col gap-2">
        {STEPS.map((label, i) => (
          <li key={label} className={`flex items-center gap-3 text-sm ${i === done ? 'font-semibold text-slate-800 dark:text-slate-100' : 'text-slate-400'}`}>
            {i < done ? (
              <CheckCircle2 size={18} className="text-emerald-500 flex-shrink-0" aria-hidden="true" />
            ) : i === done ? (
              <span className="w-[18px] h-[18px] rounded-full border-2 border-brand-500 border-t-transparent animate-spin flex-shrink-0" aria-hidden="true" />
            ) : (
              <span className="w-[18px] h-[18px] rounded-full bg-slate-200 dark:bg-slate-700 text-[10px] flex items-center justify-center flex-shrink-0" aria-hidden="true">{i + 1}</span>
            )}
            {label}
          </li>
        ))}
      </ol>
    </div>
  );
}