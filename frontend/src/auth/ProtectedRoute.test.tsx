//frontend/src/auth/ProtectedRoute.test.tsx
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ProtectedRoute } from './ProtectedRoute';

const useAuth = vi.fn();
vi.mock('@clerk/clerk-react', () => ({ useAuth: () => useAuth() }));

function renderAt() {
  render(
    <MemoryRouter initialEntries={['/private']}>
      <Routes>
        <Route path="/sign-in" element={<p>sign-in page</p>} />
        <Route element={<ProtectedRoute />}>
          <Route path="/private" element={<p>secret</p>} />
        </Route>
      </Routes>
    </MemoryRouter>,
  );
}

describe('ProtectedRoute', () => {
  beforeEach(() => useAuth.mockReset());

  it('shows a loading state until Clerk is ready', () => {
    useAuth.mockReturnValue({ isLoaded: false, isSignedIn: false });
    renderAt();
    expect(screen.getByRole('status')).toBeInTheDocument();
    expect(screen.queryByText('secret')).not.toBeInTheDocument();
  });

  it('redirects signed-out users to /sign-in', () => {
    useAuth.mockReturnValue({ isLoaded: true, isSignedIn: false });
    renderAt();
    expect(screen.getByText('sign-in page')).toBeInTheDocument();
  });

  it('renders the route for signed-in users', () => {
    useAuth.mockReturnValue({ isLoaded: true, isSignedIn: true });
    renderAt();
    expect(screen.getByText('secret')).toBeInTheDocument();
  });
});
