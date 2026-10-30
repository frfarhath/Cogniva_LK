//frontend/src/layout/AppShell.tsx
import { UserButton } from '@clerk/clerk-react';
import { NavLink, Outlet } from 'react-router-dom';
import { ThemeToggle } from '../theme/ThemeToggle';
import './shell.css';

export function AppShell() {
  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      <header className="shell__header">
        <NavLink to="/" className="shell__brand" aria-label="Cogniva LK home">
          <span className="shell__logo" aria-hidden="true">C</span>
          <span>Cogniva LK</span>
        </NavLink>
        <nav className="shell__nav" aria-label="Main">
          <NavLink to="/" end className="shell__link">Dashboard</NavLink>
        </nav>
        <div className="shell__actions">
          <ThemeToggle />
          <UserButton />
        </div>
      </header>
      <main id="main" className="shell__main" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  );
}
