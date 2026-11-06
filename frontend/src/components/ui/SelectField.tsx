import { useId, type SelectHTMLAttributes } from 'react';
import './forms.css';

interface Props extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> {
  label: string;
  options: { value: string; label: string }[];
  hint?: string;
}

export function SelectField({ label, options, hint, ...rest }: Props) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id} className="field__label">{label}</label>
      <select id={id} className="field__control" aria-describedby={hint ? `${id}-hint` : undefined} {...rest}>
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
      {hint ? <span id={`${id}-hint`} className="field__hint">{hint}</span> : null}
    </div>
  );
}
