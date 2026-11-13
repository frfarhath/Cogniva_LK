
// frontend/src/features/session/DocumentsPanel.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { BookOpen, Check, ChevronDown } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { DocumentSummary } from '../../api/types';

interface Props {
  collectionId: string;
  docs: DocumentSummary[];
  activeId: string;
}

const usable = (d: DocumentSummary) =>
  d.status === 'ready' || d.status === 'partially_failed';

export function DocumentsPanel({ collectionId, docs, activeId }: Props) {
  const [open, setOpen] = useState(false);
  const active = docs.find((d) => d.id === activeId);

  return (
    <div className="relative min-w-0">
      <button
        type="button"
        onClick={() => setOpen((previous) => !previous)}
        aria-expanded={open}
        aria-label="Select a document"
        className="flex items-center gap-2 max-w-[260px] rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm hover:border-brand-300 transition-colors"
      >
        <BookOpen size={16} className="text-brand-500 flex-shrink-0" />
        <span className="truncate font-semibold text-slate-700 dark:text-slate-200">
          {active?.original_filename ?? 'Select PDF'}
        </span>
        <ChevronDown
          size={15}
          className={`flex-shrink-0 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`}
        />
      </button>

      <AnimatePresence>
        {open && (
          <>
            <button
              type="button"
              aria-label="Close document selector"
              className="fixed inset-0 z-40 cursor-default"
              onClick={() => setOpen(false)}
            />

            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.15 }}
              className="absolute left-0 top-full mt-2 z-50 w-72 max-w-[85vw] rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-surface-darkcard shadow-xl overflow-hidden"
            >
              <div className="p-2">
                <p className="px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Documents in this collection
                </p>

                <div className="max-h-64 overflow-y-auto space-y-1">
                  {docs.map((document) => {
                    const isActive = document.id === activeId;
                    const available = usable(document);

                    return available ? (
                      <Link
                        key={document.id}
                        to={`/collections/${collectionId}/documents/${document.id}`}
                        onClick={() => setOpen(false)}
                        aria-current={isActive ? 'page' : undefined}
                        className={`flex items-center justify-between gap-2 rounded-xl px-3 py-3 text-sm transition-colors ${
                          isActive
                            ? 'bg-brand-50 dark:bg-brand-500/10 text-brand-600 dark:text-brand-400'
                            : 'text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-700'
                        }`}
                      >
                        <span className="flex items-center gap-2 min-w-0">
                          <BookOpen size={15} className="flex-shrink-0" />
                          <span className="truncate">{document.original_filename}</span>
                        </span>
                        {isActive ? <Check size={16} className="flex-shrink-0" /> : null}
                      </Link>
                    ) : (
                      <div
                        key={document.id}
                        className="flex items-center justify-between gap-2 rounded-xl px-3 py-3 text-sm text-slate-400 opacity-60"
                      >
                        <span className="truncate">{document.original_filename}</span>
                        <span className="text-xs capitalize">{document.status.replace('_', ' ')}</span>
                      </div>
                    );
                  })}

                  {docs.length === 0 ? (
                    <p className="px-3 py-4 text-sm text-slate-400">
                      No documents found.
                    </p>
                  ) : null}
                </div>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
