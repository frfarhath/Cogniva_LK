//frontend/src/lib/documentStatus.ts
import type { DocumentStatus, DocumentSummary, Page } from '../api/types';

export type StatusKind = 'success' | 'warning' | 'error' | 'info';
export interface StatusInfo {
  label: string;
  kind: StatusKind;
  glyph: string;
}

const TERMINAL: ReadonlySet<DocumentStatus> = new Set(['ready', 'partially_failed', 'failed']);
export const isTerminal = (status: DocumentStatus): boolean => TERMINAL.has(status);

const PROCESSING: Record<string, string> = {
  validating: 'Checking file',
  extracting: 'Reading text',
  chunking: 'Splitting text',
  embedding: 'Embedding',
  indexing: 'Indexing',
  extracting_topics: 'Finding topics',
};

export function statusInfo(status: DocumentStatus): StatusInfo {
  switch (status) {
    case 'ready':
      return { label: 'Ready', kind: 'success', glyph: '✓' };
    case 'partially_failed':
      return { label: 'Partly processed', kind: 'warning', glyph: '!' };
    case 'failed':
      return { label: 'Failed', kind: 'error', glyph: '✕' };
    case 'pending':
      return { label: 'Queued', kind: 'info', glyph: '…' };
    default:
      return { label: `Processing: ${PROCESSING[status] ?? status}`, kind: 'info', glyph: '…' };
  }
}

export const hasActiveDocuments = (page: Page<DocumentSummary>): boolean =>
  page.items.some((document) => !isTerminal(document.status));