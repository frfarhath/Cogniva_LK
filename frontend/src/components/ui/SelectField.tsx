//frontend/src/components/ui/SelectField.tsx
import { useId, type SelectHTMLAttributes } from 'react';

interface Props extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> {
  label: string;
  options: { value: string; label: string }[];
  hint?: string;
}

export function SelectField({ label, options, hint, className = '', ...rest }: Props) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-display font-semibold text-slate-600 dark:text-slate-300">{label}</label>
      <select
        id={id}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={`w-full bg-surface-light dark:bg-slate-800 border-2 border-transparent focus:border-brand-500 rounded-2xl px-4 py-3 text-sm font-body text-slate-800 dark:text-slate-100 outline-none transition-all cursor-pointer disabled:opacity-60 ${className}`}
        {...rest}
      >
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
      {hint ? <span id={`${id}-hint`} className="text-xs text-slate-400 font-body">{hint}</span> : null}
    </div>
  );
}
