//frontend/src/components/chat/SourcePanel.tsx
import { AnimatePresence, motion } from 'framer-motion';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import type { ChatSource } from '../../api/types';
import { formatScore } from '../../lib/numbers';

interface Props {
  messageId: string;
  sources: ChatSource[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** Collapsible "N sources" list under an answer; each card can be focused from a citation button. */
export default function SourcePanel({ messageId, sources, open, onOpenChange }: Props) {
  if (sources.length === 0) return null;
  return (
    <div className="w-full mt-1">
      <button type="button" onClick={() => onOpenChange(!open)} aria-expanded={open} className="flex items-center gap-2 text-xs text-slate-400 hover:text-brand-500 transition-colors">
        <BookOpen size={12} className="flex-shrink-0" aria-hidden="true" />
        <span className="font-display">{sources.length} source{sources.length > 1 ? 's' : ''}</span>
        {open ? <ChevronUp size={12} aria-hidden="true" /> : <ChevronDown size={12} aria-hidden="true" />}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.ul initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.2 }} className="overflow-hidden mt-2 space-y-2" aria-label="Sources">
            {sources.map((src) => (
              <li key={src.source_id} id={`source-${messageId}-${src.source_id}`} tabIndex={-1} className="rounded-xl border border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 px-3 py-2 focus:ring-2 focus:ring-brand-500 outline-none">
                <div className="flex items-center justify-between gap-3 mb-1 flex-wrap">
                  <span className="text-xs font-display font-semibold text-brand-500">{src.source_id} · {src.document_filename}</span>
                  <span className="text-xs text-slate-400">page {src.page_number}{src.score != null ? ` · score ${formatScore(src.score)}` : ''}</span>
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed whitespace-pre-wrap break-words">{src.content}</p>
              </li>
            ))}
          </motion.ul>
        )}
      </AnimatePresence>
    </div>
  );
}
