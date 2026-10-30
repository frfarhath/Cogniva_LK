//frontend/src/features/collections/CollectionForm.tsx
import { useState, type FormEvent } from 'react';
import { Button } from '../../components/ui/Button';
import { Notice } from '../../components/ui/Notice';
import { TextField } from '../../components/ui/TextField';
import { DESCRIPTION_MAX, NAME_MAX } from '../../config/limits';
import { fieldErrorsFrom, type FieldErrors } from '../../lib/formErrors';
import '../../components/ui/forms.css';

export interface CollectionValues {
  name: string;
  description: string;
}

interface Props {
  initial?: CollectionValues;
  submitLabel: string;
  onSubmit: (values: CollectionValues) => Promise<void>;
  onCancel?: () => void;
}

export function CollectionForm({ initial = { name: '', description: '' }, submitLabel, onSubmit, onCancel }: Props) {
  const [name, setName] = useState(initial.name);
  const [description, setDescription] = useState(initial.description);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const trimmed = name.trim();
    const next: FieldErrors = {};
    if (!trimmed) next.name = 'Enter a name.';
    else if (trimmed.length > NAME_MAX) next.name = `Use at most ${NAME_MAX} characters.`;
    if (description.length > DESCRIPTION_MAX) next.description = `Use at most ${DESCRIPTION_MAX} characters.`;
    if (Object.keys(next).length > 0) {
      setErrors(next);
      return;
    }
    setErrors({});
    setBusy(true);
    try {
      await onSubmit({ name: trimmed, description: description.trim() });
    } catch (error) {
      setErrors(fieldErrorsFrom(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} error={errors.name} autoComplete="off" required />
      <TextField
        label="Description (optional)"
        multiline
        value={description}
        onChange={(e) => setDescription(e.target.value)}
        error={errors.description}
      />
      {errors.form ? <Notice kind="error">{errors.form}</Notice> : null}
      <div className="form__actions">
        <Button type="submit" variant="primary" disabled={busy}>{busy ? 'Saving…' : submitLabel}</Button>
        {onCancel ? <Button onClick={onCancel} disabled={busy}>Cancel</Button> : null}
      </div>
    </form>
  );
}