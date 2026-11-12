//frontend/src/features/documents/StatusBadge.tsx
import type { DocumentStatus } from '../../api/types';
import { statusInfo, type StatusKind } from '../../lib/documentStatus';

const KIND: Record<StatusKind, string> = {
  success: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-400',
  warning: 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-400',
  error: 'bg-red-100 text-red-600 dark:bg-red-500/20 dark:text-red-400',
  info: 'bg-blue-100 text-blue-700 dark:bg-blue-500/20 dark:text-blue-400',
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const info = statusInfo(status);
  return (
    <span className={`inline-flex items-center gap-1 text-xs px-2.5 py-0.5 rounded-full font-display font-semibold ${KIND[info.kind]}`}>
      <span aria-hidden="true">{info.glyph}</span> {info.label}
    </span>
  );
}
