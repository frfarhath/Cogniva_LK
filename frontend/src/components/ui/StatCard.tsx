//frontend/src/components/ui/StatCard.tsx
import { motion } from 'framer-motion';
import type { LucideIcon } from 'lucide-react';

interface Props { icon: LucideIcon; label: string; value: string | number; color?: string; delay?: number }

export function StatCard({ icon: Icon, label, value, color = 'bg-brand-gradient', delay = 0 }: Props) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay, duration: 0.5 }}
      className="bg-white dark:bg-surface-darkcard rounded-2xl p-5 shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40"
    >
      <div className={`w-10 h-10 rounded-xl ${color} flex items-center justify-center mb-3`} aria-hidden="true">
        <Icon size={20} className="text-white" />
      </div>
      <p className="text-2xl font-display font-bold text-slate-800 dark:text-slate-100">{value}</p>
      <p className="text-sm text-slate-500 dark:text-slate-400 font-body mt-0.5">{label}</p>
    </motion.div>
  );
}
