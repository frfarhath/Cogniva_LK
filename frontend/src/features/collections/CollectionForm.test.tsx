//frontend/src/features/collections/CollectionForm.tsx
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/errors';
import { CollectionForm } from './CollectionForm';

describe('CollectionForm', () => {
  it('requires a name before submitting', async () => {
    const onSubmit = vi.fn();
    render(<CollectionForm submitLabel="Create" onSubmit={onSubmit} />);
    await userEvent.click(screen.getByRole('button', { name: 'Create' }));
    expect(screen.getByText('Enter a name.')).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('shows the 409 name conflict on the name field', async () => {
    const onSubmit = vi.fn().mockRejectedValue(new ApiError({ status: 409, code: 'collection_name_taken', message: 'x' }));
    render(<CollectionForm submitLabel="Create" onSubmit={onSubmit} />);
    await userEvent.type(screen.getByLabelText(/^Name/), '  Biology ');
    await userEvent.click(screen.getByRole('button', { name: 'Create' }));
    expect(await screen.findByText('You already have a collection with this name.')).toBeInTheDocument();
    expect(onSubmit).toHaveBeenCalledWith({ name: 'Biology', description: '' });
    expect(screen.getByLabelText(/^Name/)).toHaveAttribute('aria-invalid', 'true');
  });
});