//frontend/src/layout/AppShell.tsx
import { UserButton } from '@clerk/clerk-react';
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { Logo } from '../components/Logo';
import { Icon, type IconName } from '../components/ui/Icon';
import { ThemeToggle } from '../theme/ThemeToggle';
import './shell.css';

const NAV: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: '/', label: 'Dashboard', icon: 'dashboard', end: true },
  { to: '/ebooks', label: 'Official E-Books', icon: 'library' },
];

function titleFor(pathname: string): string {
  if (pathname.startsWith('/ebooks')) return 'Official E-Books';
  if (pathname.startsWith('/collections')) return 'Collections';
  return 'Dashboard';
}

export function AppShell() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false); // mobile drawer
  const [collapsed, setCollapsed] = useState(false); // desktop rail

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  const close = () => setOpen(false);

  return (
    <div className="shell">
      <a href="#main" className="skip-link">Skip to content</a>

      {open ? <div className="shell__backdrop" onClick={close} aria-hidden="true" /> : null}

      <aside
        id="sidebar"
        aria-label="Sidebar"
        className={`sidebar${open ? ' sidebar--open' : ''}${collapsed ? ' sidebar--collapsed' : ''}`}
      >
        <div className="sidebar__head">
          <NavLink to="/" className="sidebar__brand" aria-label="Cogniva LK home" onClick={close}>
            <Logo />
            <span className="sidebar__label gradient-text">Cogniva LK</span>
          </NavLink>
          <button type="button" className="sidebar__close" onClick={close} aria-label="Close menu">
            <Icon name="close" />
          </button>
        </div>

        <nav className="sidebar__nav" aria-label="Main">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className="sidebar__link"
              aria-label={item.label}
              onClick={close}
            >
              <Icon name={item.icon} />
              <span className="sidebar__label">{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar__foot">
          <div className="sidebar__user">
            <UserButton />
          </div>
          <button
            type="button"
            className="sidebar__collapse"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-pressed={collapsed}
          >
            <span className={`sidebar__chevron${collapsed ? '' : ' sidebar__chevron--flip'}`}>
              <Icon name="chevron" size={18} />
            </span>
          </button>
        </div>
      </aside>

      <div className="shell__body">
        <header className="topbar">
          <div className="topbar__left">
            <button
              type="button"
              className="topbar__menu"
              onClick={() => setOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={open}
              aria-controls="sidebar"
            >
              <Icon name="menu" />
            </button>
            <p className="topbar__title">{titleFor(pathname)}</p>
          </div>
          <ThemeToggle />
        </header>

        <main id="main" className="shell__main" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
