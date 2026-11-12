//frontend/src/components/layout/Sidebar.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronRight } from 'lucide-react';
import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { Logo } from '../Logo';
import { SidebarContent, UserBlock } from './SidebarParts';

export default function Sidebar() {
  const [expanded, setExpanded] = useState(true);

  return (
    <motion.aside
      aria-label="Sidebar"
      animate={{ width: expanded ? 260 : 72 }}
      transition={{ type: 'spring', damping: 30, stiffness: 300 }}
      className="hidden md:flex flex-col h-screen sticky top-0 bg-white dark:bg-surface-darkcard shadow-neu dark:shadow-neu-dark z-30 overflow-hidden flex-shrink-0"
    >
      <NavLink to="/" aria-label="Cogniva LK home" className="flex items-center gap-3 p-5 mb-2">
        <Logo />
        <AnimatePresence>
          {expanded && (
            <motion.span initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -10 }} className="font-display font-bold text-lg gradient-text whitespace-nowrap">
              Cogniva LK
            </motion.span>
          )}
        </AnimatePresence>
      </NavLink>

      <SidebarContent expanded={expanded} />

      <div className="p-3 flex flex-col gap-2 border-t border-slate-100 dark:border-slate-700">
        <UserBlock expanded={expanded} />
        <button
          type="button"
          onClick={() => setExpanded((p) => !p)}
          aria-label={expanded ? 'Collapse sidebar' : 'Expand sidebar'}
          aria-pressed={!expanded}
          className="flex items-center justify-center px-3 py-2 rounded-xl text-slate-400 hover:text-brand-500 hover:bg-brand-50 dark:hover:bg-brand-500/10 transition-all"
        >
          <motion.div animate={{ rotate: expanded ? 180 : 0 }} transition={{ duration: 0.3 }}>
            <ChevronRight size={18} aria-hidden="true" />
          </motion.div>
        </button>
      </div>
    </motion.aside>
  );
}
