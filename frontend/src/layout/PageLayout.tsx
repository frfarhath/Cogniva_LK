//frontend/src/components/layout/PageLayout.tsx
import { useCallback, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { CollectionsProvider } from '../../features/collections/CollectionsContext';
import { CreateCollectionModal } from '../../features/collections/CreateCollectionModal';
import MobileNav from './MobileNav';
import { SessionTimeout } from './SessionTimeout';
import Navbar from './Navbar';
import Sidebar from './Sidebar';

function titleFor(pathname: string): string {
  if (pathname.startsWith('/ebooks')) return 'Official E-Books';
  if (pathname.includes('/documents/')) return 'Study Session';
  if (pathname.startsWith('/collections')) return 'Collection';
  return 'Dashboard';
}

function Frame() {
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const closeMobile = useCallback(() => setMobileOpen(false), []);
  // The study session (chat / quiz) fills the whole area, like StudyMate's chat page.
  const fullBleed = pathname.includes('/documents/');

  return (
    <div className="flex h-screen bg-surface-light dark:bg-surface-dark">
      <a href="#main" className="skip-link">Skip to content</a>
      <Sidebar />
      <MobileNav open={mobileOpen} onClose={closeMobile} />
      <div className="flex-1 flex flex-col overflow-hidden min-w-0">
        <Navbar title={titleFor(pathname)} onMenuClick={() => setMobileOpen(true)} />
        <main
          id="main"
          tabIndex={-1}
          className={`outline-none ${fullBleed ? 'flex-1 flex overflow-hidden min-h-0' : 'flex-1 overflow-y-auto p-4 md:p-6 mesh-bg'}`}
        >
          <Outlet />
        </main>
      </div>
      <CreateCollectionModal />
      <SessionTimeout />
    </div>
  );
}

export function PageLayout() {
  return (
    <CollectionsProvider>
      <Frame />
    </CollectionsProvider>
  );
}
