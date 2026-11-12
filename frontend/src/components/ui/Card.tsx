//frontend/src/components/ui/Card.tsx
import { motion, type HTMLMotionProps } from 'framer-motion';
import type { ReactNode } from 'react';

interface Props extends Omit<HTMLMotionProps<'section'>, 'title' | 'children'> {
  title?: string;
  glass?: boolean;
  children?: ReactNode;
}

export function Card({ title, children, className = '', glass = false, ...props }: Props) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className={`rounded-2xl p-5 md:p-6 ${glass ? 'glass' : 'bg-white dark:bg-surface-darkcard'} shadow-neu dark:shadow-neu-dark border border-white/60 dark:border-slate-700/40 ${className}`}
      {...props}
    >
      {title ? <h2 className="font-display font-bold text-lg md:text-xl text-slate-800 dark:text-slate-100 mb-4">{title}</h2> : null}
      {children}
    </motion.section>
  );
}
