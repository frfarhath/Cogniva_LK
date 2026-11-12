//frontend/src/components/ui/Pagination.tsx
import { Button } from './Button';

interface Props { total: number; limit: number; offset: number; onChange: (offset: number) => void }

export function Pagination({ total, limit, offset, onChange }: Props) {
  if (total <= limit) return null;
  const from = offset + 1;
  const to = Math.min(offset + limit, total);
  return (
    <nav className="flex flex-wrap items-center justify-between gap-3 mt-5" aria-label="Pagination">
      <span className="text-sm text-slate-500 dark:text-slate-400">Showing {from}–{to} of {total}</span>
      <span className="flex items-center gap-2">
        <Button variant="secondary" size="sm" onClick={() => onChange(Math.max(0, offset - limit))} disabled={offset === 0}>Previous</Button>
        <Button variant="secondary" size="sm" onClick={() => onChange(offset + limit)} disabled={offset + limit >= total}>Next</Button>
      </span>
    </nav>
  );
}
