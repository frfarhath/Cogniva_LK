//frontend/src/features/documents/StatusBadge.tsx
import type { DocumentStatus } from '../../api/types';
import { statusInfo } from '../../lib/documentStatus';
import '../../components/ui/ui.css';

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const info = statusInfo(status);
  return (
    <span className={`badge badge--${info.kind}`}>
      <span aria-hidden="true">{info.glyph}</span> {info.label}
    </span>
  );
}