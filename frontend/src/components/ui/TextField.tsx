//frontend/src/components/ui/TextField.tsx
import { useId, type InputHTMLAttributes, type TextareaHTMLAttributes } from 'react';

type Common = { label: string; error?: string; hint?: string };
type InputProps = Common & { multiline?: false } & Omit<InputHTMLAttributes<HTMLInputElement>, 'id'>;
type AreaProps = Common & { multiline: true } & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, 'id'>;

const CONTROL =
  'w-full bg-surface-light dark:bg-slate-800 shadow-neu-inset dark:shadow-none rounded-2xl border-2 px-4 py-3 outline-none font-body text-sm text-slate-800 dark:text-slate-100 placeholder:text-slate-400 transition-all duration-200 disabled:opacity-60';

export function TextField(props: InputProps | AreaProps) {
  const id = useId();
  const { label, error, hint, multiline, ...rest } = props;
  const describedBy = [hint ? `${id}-hint` : '', error ? `${id}-error` : ''].filter(Boolean).join(' ') || undefined;
  const shared = {
    id,
    className: `${CONTROL} ${error ? 'border-red-400' : 'border-transparent focus:border-brand-500'}`,
    'aria-invalid': error ? true : undefined,
    'aria-describedby': describedBy,
  };
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-display font-semibold text-slate-600 dark:text-slate-300">{label}</label>
      {multiline ? (
        <textarea rows={3} {...shared} {...(rest as TextareaHTMLAttributes<HTMLTextAreaElement>)} />
      ) : (
        <input {...shared} {...(rest as InputHTMLAttributes<HTMLInputElement>)} />
      )}
      {hint ? <span id={`${id}-hint`} className="text-xs text-slate-400 font-body">{hint}</span> : null}
      {error ? <span id={`${id}-error`} className="text-xs text-red-400 font-body">{error}</span> : null}
    </div>
  );
}
