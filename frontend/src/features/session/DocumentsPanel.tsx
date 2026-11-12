//frontend/src/features/session/DocumentsPanel.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { BookOpen, ChevronDown, UploadCloud } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import type { DocumentSummary } from '../../api/types';
import { Button } from '../../components/ui/Button';

interface Props {
  collectionId: string;
  collectionName: string;
  docs: DocumentSummary[];
  activeId: string;
}

const usable = (d: DocumentSummary) => d.status === 'ready' || d.status === 'partially_failed';

function DocRow({ d, collectionId, active, onPick }: { d: DocumentSummary; collectionId: string; active: boolean; onPick?: () => void }) {
  const cls = `w-full text-left p-3 rounded-xl transition-all block ${active ? 'bg-brand-gradient text-white shadow-glow' : 'hover:bg-slate-50 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300'}`;
  const sub = (
    <p className={`text-xs mt-0.5 ${active ? 'text-white/70' : 'text-slate-400'}`}>
      {d.page_count ? `${d.page_count} pages` : 'PDF'}{usable(d) ? '' : ` · ${d.status.replace('_', ' ')}`}
    </p>
  );
  const head = (
    <div className="flex items-center gap-2">
      <BookOpen size={16} className="flex-shrink-0" aria-hidden="true" />
      <p className="font-display font-semibold text-sm truncate">{d.original_filename}</p>
    </div>
  );
  return usable(d) ? (
    <Link to={`/collections/${collectionId}/documents/${d.id}`} onClick={onPick} aria-current={active ? 'page' : undefined} className={cls}>
      {head}{sub}
    </Link>
  ) : (
    <div className={`${cls} opacity-60 cursor-not-allowed`} aria-disabled="true">{head}{sub}</div>
  );
}

/** Desktop: StudyMate "Your Documents" side list. Mobile: collapsible selector. */
export function DocumentsPanel({ collectionId, collectionName, docs, activeId }: Props) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const active = docs.find((d) => d.id === activeId);
  const upload = () => navigate(`/collections/${collectionId}`);

  return (
    <>
      <aside aria-label="Documents in this collection" className="hidden lg:flex w-72 flex-col border-r border-slate-100 dark:border-slate-700 bg-white dark:bg-surface-darkcard overflow-hidden flex-shrink-0">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700">
          <p className="font-display font-bold text-sm text-slate-700 dark:text-slate-300">Your Documents</p>
          <p className="text-xs text-slate-400 truncate mb-3">{collectionName}</p>
          <Button variant="ghost" size="sm" className="w-full" onClick={upload} icon={<UploadCloud size={14} aria-hidden="true" />}>Upload New</Button>
        </div>
        <div className="flex-1 overflow-y-auto p-3 flex flex-col gap-2">
          {docs.map((d) => <DocRow key={d.id} d={d} collectionId={collectionId} active={d.id === activeId} />)}
        </div>
      </aside>

      <div className="lg:hidden border-b border-slate-100 dark:border-slate-700 bg-white dark:bg-surface-darkcard px-4 py-3 relative z-20 flex-shrink-0">
        <button type="button" onClick={() => setOpen((p) => !p)} aria-expanded={open} className="w-full flex items-center justify-between bg-brand-50 dark:bg-brand-500/10 border border-brand-100 dark:border-brand-500/20 rounded-2xl px-4 py-3">
          <span className="flex items-center gap-3 min-w-0">
            <BookOpen size={18} className="text-brand-500 flex-shrink-0" aria-hidden="true" />
            <span className="min-w-0 text-left">
              <span className="block text-xs text-slate-400 font-medium">{collectionName}</span>
              <span className="block text-sm font-display font-semibold text-slate-700 dark:text-slate-200 truncate">{active?.original_filename ?? 'Select Document'}</span>
            </span>
          </span>
          <ChevronDown size={18} className={`text-slate-400 transition-transform duration-200 ${open ? 'rotate-180' : ''}`} aria-hidden="true" />
        </button>
        <AnimatePresence>
          {open && (
            <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }} transition={{ duration: 0.18 }} className="absolute left-4 right-4 mt-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl shadow-2xl overflow-hidden max-h-80 overflow-y-auto">
              <div className="p-2">
                <Button variant="ghost" size="sm" className="w-full mb-2" onClick={() => { setOpen(false); upload(); }} icon={<UploadCloud size={14} aria-hidden="true" />}>Upload New</Button>
                {docs.map((d) => <DocRow key={d.id} d={d} collectionId={collectionId} active={d.id === activeId} onPick={() => setOpen(false)} />)}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </>
  );
}
