//frontend/src/components/layout/Navbar.tsx
import { Menu } from 'lucide-react';
import { ThemeToggle } from '../../theme/ThemeToggle';

export default function Navbar({ title = 'Dashboard', onMenuClick }: { title?: string; onMenuClick: () => void }) {
  return (
    <header className="sticky top-0 z-20 h-16 flex items-center justify-between px-4 md:px-6 bg-white/80 dark:bg-surface-darkcard/80 backdrop-blur-xl border-b border-slate-100 dark:border-slate-700/50 flex-shrink-0">
      <div className="flex items-center gap-3 min-w-0">
        <button type="button" onClick={onMenuClick} aria-label="Open navigation menu" aria-controls="mobile-drawer" className="md:hidden flex items-center justify-center w-9 h-9 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 transition-colors">
          <Menu size={20} aria-hidden="true" />
        </button>
        <p className="font-display font-bold text-xl text-slate-800 dark:text-slate-100 truncate">{title}</p>
      </div>
      <ThemeToggle />
    </header>
  );
}
