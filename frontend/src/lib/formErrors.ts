//frontend/src/lib/formErrors.ts
import { ApiError, describeError } from '../api/errors';

export interface FieldErrors {
  name?: string;
  description?: string;
  form?: string;
}

/** Maps backend errors to form fields (409 name clash, 422 field details) or a general message. */
export function fieldErrorsFrom(error: unknown): FieldErrors {
  if (error instanceof ApiError) {
    if (error.code === 'collection_name_taken') {
      return { name: 'You already have a collection with this name.' };
    }
    if (error.code === 'validation_error' && error.details?.length) {
      const out: FieldErrors = {};
      for (const detail of error.details) {
        const field = detail.loc[detail.loc.length - 1];
        if (field === 'name' || field === 'description') out[field] = detail.msg ?? 'Invalid value.';
      }
      if (Object.keys(out).length > 0) return out;
    }
  }
  return { form: describeError(error) };
}