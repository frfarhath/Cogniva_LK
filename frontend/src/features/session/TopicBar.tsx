
// frontend/src/features/session/TopicBar.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown, Tag, X } from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';

interface Props {
  topics: [string, string][];
  value: string;
  onChange: (topicId: string) => void;
  actions?: ReactNode;
}

/** Focus filter for the current PDF's study chat. */
export function TopicBar({ topics, value, onChange, actions }: Props) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const current = topics.find(([id]) => id === value)?.[1];
  const hasTopics = topics.length > 0;

  useEffect(() => {
    if (!open) return;

    const onDoc = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };

    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };

    document.addEventListener('click', onDoc);
    document.addEventListener('keydown', onKey);

    return () => {
      document.removeEventListener('click', onDoc);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const pick = (id: string) => {
    onChange(id);
    setOpen(false);
  };

  const optionCls = (active: boolean) =>
    `w-full text-left px-3 py-2.5 rounded-xl text-sm font-display transition-colors ${
      active
        ? 'bg-brand-gradient text-white'
        : 'hover:bg-brand-50 dark:hover:bg-brand-500/10 text-slate-700 dark:text-slate-300'
    }`;

  return (
    <div className="relative z-10 px-4 py-2.5 border-b border-slate-100 dark:border-slate-700 bg-white dark:bg-surface-darkcard flex items-center gap-3 flex-shrink-0 flex-wrap">
      <Tag size={15} className="text-brand-500 flex-shrink-0" aria-hidden="true" />

      <span className="text-xs font-display font-semibold text-slate-500 dark:text-slate-400">
        Focus:
      </span>

      <div className="relative" ref={root}>
        <button
          type="button"
          aria-haspopup="listbox"
          aria-expanded={open}
          onClick={() => setOpen((p) => !p)}
          className="flex items-center gap-2 text-sm font-display font-semibold text-brand-600 dark:text-brand-400 bg-brand-50 dark:bg-brand-500/10 px-3 py-1.5 rounded-xl hover:bg-brand-100 transition-colors max-w-[16rem]"
        >
          <span className="truncate">
            {current || 'All Knowledge'}
          </span>

          <ChevronDown
            size={14}
            className={`flex-shrink-0 transition-transform duration-200 ${
              open ? 'rotate-180' : ''
            }`}
            aria-hidden="true"
          />
        </button>

        <AnimatePresence>
          {open && (
            <motion.div
              initial={{ opacity: 0, y: -6, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -6, scale: 0.97 }}
              transition={{ duration: 0.13 }}
              className="absolute top-full left-0 mt-2 w-72 max-w-[85vw] bg-white dark:bg-slate-800 rounded-2xl border border-slate-100 dark:border-slate-700 z-50 overflow-hidden shadow-pop"
            >
              <div
                role="listbox"
                aria-label="Focus topic"
                className="p-1 max-h-72 overflow-y-auto"
              >
                <button
                  type="button"
                  role="option"
                  aria-selected={!value}
                  onClick={() => pick('')}
                  className={optionCls(!value)}
                >
                  🌐 All Knowledge
                </button>

                {hasTopics ? (
                  topics.map(([id, name]) => (
                    <button
                      key={id}
                      type="button"
                      role="option"
                      aria-selected={value === id}
                      onClick={() => pick(id)}
                      className={`${optionCls(value === id)} mt-0.5`}
                    >
                      {name}
                    </button>
                  ))
                ) : (
                  <p className="px-3 py-3 text-xs text-slate-400">
                    No individual topics were detected. Your questions will
                    use the entire PDF.
                  </p>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {current && (
        <div className="flex items-center gap-1.5 bg-brand-500 text-white px-2.5 py-1 rounded-full">
          <span className="text-xs font-display font-semibold max-w-[10rem] truncate">
            {current}
          </span>

          <button
            type="button"
            onClick={() => onChange('')}
            aria-label="Clear topic focus"
            className="hover:opacity-70 transition-opacity leading-none"
          >
            <X size={11} aria-hidden="true" />
          </button>
        </div>
      )}

      {actions && (
        <div className="ml-auto flex items-center gap-2">
          {actions}
        </div>
      )}
    </div>
  );
}
