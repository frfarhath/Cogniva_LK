//frontend/src/components/ui/Pagination.tsx
import { Button } from './Button';
import './forms.css';

interface Props {
  total: number;
  limit: number;
  offset: number;
  onChange: (offset: number) => void;
}

export function Pagination({ total, limit, offset, onChange }: Props) {
  if (total <= limit) return null;
  const from = offset + 1;
  const to = Math.min(offset + limit, total);
  return (
    <nav className="pagination" aria-label="Pagination">
      <span className="muted">Showing {from}–{to} of {total}</span>
      <span className="row">
        <Button onClick={() => onChange(Math.max(0, offset - limit))} disabled={offset === 0}>Previous</Button>
        <Button onClick={() => onChange(offset + limit)} disabled={offset + limit >= total}>Next</Button>
      </span>
    </nav>
  );
}