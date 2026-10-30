//frontend/src/components/ui/Notice.tsx
import type { ReactNode } from 'react';
import './ui.css';

export type NoticeKind = 'success' | 'warning' | 'error' | 'info';
const LABEL: Record<NoticeKind, string> = { success: 'Success', warning: 'Warning', error: 'Error', info: 'Note' };
const GLYPH: Record<NoticeKind, string> = { success: '✓', warning: '!', error: '✕', info: 'i' };

/** Status is conveyed by a text label and glyph as well as color. */
export function Notice({ kind, children }: { kind: NoticeKind; children: ReactNode }) {
  return (
    <div className={`notice notice--${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <span aria-hidden="true">{GLYPH[kind]}</span>
      <div>
        <span className="notice__label">{LABEL[kind]}: </span>
        <span className="notice__body">{children}</span>
      </div>
    </div>
  );
}
