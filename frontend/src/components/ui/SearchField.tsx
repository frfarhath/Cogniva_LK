//frontend/src/components/ui/SearchField.tsx
import { Search, X } from 'lucide-react';
import { useId } from 'react';

interface Props { label: string; value: string; onChange: (value: string) => void; placeholder?: string; className?: string }

/** Search box with a magnifier and a clear button. The label is for screen readers. */
export function SearchField({ label, value, onChange, placeholder, className = '' }: Props) {
  const id = useId();
  return (
    <div className={`relative flex items-center w-full max-w-md ${className}`}>
      <label htmlFor={id} className="sr-only">{label}</label>
      <Search size={16} className="absolute left-4 text-slate-400 pointer-events-none" aria-hidden="true" />
      <input
        id={id}
        type="search"
        value={value}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(e) => onChange(e.target.value)}
        className="w-full bg-white dark:bg-slate-800 shadow-neu-inset dark:shadow-none rounded-2xl border-2 border-transparent focus:border-brand-500 outline-none pl-10 pr-10 py-3 text-sm font-body text-slate-800 dark:text-slate-100 placeholder:text-slate-400 [&::-webkit-search-cancel-button]:hidden"
      />
      {value ? (
        <button type="button" onClick={() => onChange('')} aria-label="Clear search" className="absolute right-2 w-7 h-7 rounded-lg flex items-center justify-center text-slate-400 hover:text-brand-500 hover:bg-brand-50 dark:hover:bg-brand-500/10 transition-colors">
          <X size={14} aria-hidden="true" />
        </button>
      ) : null}
    </div>
  );
}
