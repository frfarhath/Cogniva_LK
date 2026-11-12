//frontend/src/components/layout/MobileNav.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { X } from 'lucide-react';
import { useEffect } from 'react';
import { NavLink } from 'react-router-dom';
import { Logo } from '../Logo';
import { SidebarContent, UserBlock } from './SidebarParts';

export default function MobileNav({ open, onClose }: { open: boolean; onClose: () => void }) {
  useEffect(() => {
    if (!open) return;
    document.body.style.overflow = 'hidden';
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => { document.body.style.overflow = ''; document.removeEventListener('keydown', onKey); };
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div key="mobile-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} className="fixed inset-0 bg-black/50 backdrop-blur-sm z-40 md:hidden" onClick={onClose} aria-hidden="true" />
          <motion.div
            key="mobile-drawer"
            id="mobile-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Navigation"
            initial={{ x: '-100%' }}
            animate={{ x: 0 }}
            exit={{ x: '-100%' }}
            transition={{ type: 'spring', damping: 30, stiffness: 300 }}
            className="fixed top-0 left-0 bottom-0 w-72 bg-white dark:bg-slate-900 z-50 flex flex-col shadow-2xl md:hidden"
          >
            <div className="flex items-center justify-between p-5 border-b border-slate-100 dark:border-slate-700">
              <NavLink to="/" onClick={onClose} aria-label="Cogniva LK home" className="flex items-center gap-3">
                <Logo />
                <span className="font-display font-bold text-lg gradient-text">Cogniva LK</span>
              </NavLink>
              <button type="button" onClick={onClose} aria-label="Close menu" className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">
                <X size={18} aria-hidden="true" />
              </button>
            </div>
            <div className="flex-1 min-h-0 flex flex-col pt-4">
              <SidebarContent expanded onNavigate={onClose} />
            </div>
            <div className="p-4 border-t border-slate-100 dark:border-slate-700 flex flex-col gap-2">
              <UserBlock expanded onNavigate={onClose} />
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
