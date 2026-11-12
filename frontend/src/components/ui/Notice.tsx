//frontend/src/components/ui/Notice.tsx
import { AlertTriangle, CheckCircle2, Info, XCircle } from 'lucide-react';
import type { ReactNode } from 'react';

export type NoticeKind = 'success' | 'warning' | 'error' | 'info';

const STYLE: Record<NoticeKind, { box: string; Icon: typeof Info; label: string }> = {
  success: { box: 'bg-emerald-50 border-emerald-200 text-emerald-700 dark:bg-emerald-500/10 dark:border-emerald-500/30 dark:text-emerald-400', Icon: CheckCircle2, label: 'Success' },
  warning: { box: 'bg-amber-50 border-amber-200 text-amber-700 dark:bg-amber-500/10 dark:border-amber-500/30 dark:text-amber-400', Icon: AlertTriangle, label: 'Warning' },
  error: { box: 'bg-red-50 border-red-200 text-red-600 dark:bg-red-500/10 dark:border-red-500/30 dark:text-red-400', Icon: XCircle, label: 'Error' },
  info: { box: 'bg-blue-50 border-blue-200 text-blue-700 dark:bg-blue-500/10 dark:border-blue-500/30 dark:text-blue-400', Icon: Info, label: 'Note' },
};

/** Status is conveyed by an icon and a screen-reader label as well as colour. */
export function Notice({ kind, children }: { kind: NoticeKind; children: ReactNode }) {
  const { box, Icon, label } = STYLE[kind];
  return (
    <div className={`flex items-start gap-3 rounded-2xl border px-4 py-3 text-sm font-body leading-relaxed ${box}`} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon size={18} className="flex-shrink-0 mt-0.5" aria-hidden="true" />
      <div className="min-w-0">
        <span className="sr-only">{label}: </span>
        <span>{children}</span>
      </div>
    </div>
  );
}
