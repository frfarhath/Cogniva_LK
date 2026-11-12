//frontend/src/components/ui/Spinner.tsx
import { motion } from 'framer-motion';

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center gap-4 py-6" role="status">
      <div className="flex gap-2" aria-hidden="true">
        {[0, 1, 2].map((i) => (
          <motion.div key={i} className="w-3 h-3 rounded-full bg-brand-500" animate={{ y: [0, -10, 0] }} transition={{ duration: 0.7, repeat: Infinity, delay: i * 0.15 }} />
        ))}
      </div>
      <p className="text-sm text-slate-500 dark:text-slate-400 font-display">{label}</p>
    </div>
  );
}

export function PageLoader({ label = 'Preparing your experience…' }: { label?: string }) {
  return (
    <div className="fixed inset-0 flex items-center justify-center bg-surface-light dark:bg-surface-dark z-50">
      <Loading label={label} />
    </div>
  );
}
