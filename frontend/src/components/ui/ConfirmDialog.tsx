//frontend/src/components/ui/ConfirmDialog.tsx
import { motion } from 'framer-motion';
import { AlertTriangle } from 'lucide-react';
import { useEffect, useId, useRef, type KeyboardEvent } from 'react';
import { Button } from './Button';

interface Props {
  title: string;
  message: string;
  confirmLabel: string;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

/** Modal confirmation: Escape cancels, Tab stays inside, focus starts on the safe (Cancel) button. */
export function ConfirmDialog({ title, message, confirmLabel, busy = false, onConfirm, onCancel }: Props) {
  const titleId = useId();
  const cancelRef = useRef<HTMLButtonElement>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    cancelRef.current?.focus();
    return () => previous?.focus?.();
  }, []);

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Escape' && !busy) {
      event.stopPropagation();
      onCancel();
    } else if (event.key === 'Tab') {
      const first = cancelRef.current;
      const last = confirmRef.current;
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm"
      onClick={() => { if (!busy) onCancel(); }}
    >
      <motion.div
        initial={{ scale: 0.92, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        transition={{ type: 'spring', damping: 25, stiffness: 300 }}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onKeyDown={onKeyDown}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md bg-white dark:bg-surface-darkcard rounded-3xl shadow-glass overflow-hidden"
      >
        <div className="flex items-center gap-3 px-6 py-4 border-b border-slate-100 dark:border-slate-700">
          <div className="w-9 h-9 rounded-xl bg-red-100 dark:bg-red-500/20 flex items-center justify-center" aria-hidden="true">
            <AlertTriangle size={18} className="text-red-500" />
          </div>
          <h2 id={titleId} className="font-display font-bold text-lg text-slate-800 dark:text-slate-100">{title}</h2>
        </div>
        <div className="p-6">
          <p className="text-slate-500 dark:text-slate-400 text-sm mb-6">{message}</p>
          <div className="flex gap-3">
            <Button ref={cancelRef} variant="secondary" onClick={onCancel} disabled={busy} className="flex-1">Cancel</Button>
            <Button ref={confirmRef} variant="danger" onClick={onConfirm} disabled={busy} className="flex-1">
              {busy ? 'Working…' : confirmLabel}
            </Button>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
