//frontend/src/components/ui/Button.tsx
import { motion, type HTMLMotionProps } from 'framer-motion';
import { forwardRef, type ReactNode } from 'react';

const variants = {
  primary: 'bg-brand-gradient text-white shadow-glow hover:opacity-90',
  secondary: 'neu text-slate-700 dark:text-slate-200 hover:shadow-neu-dark',
  ghost: 'bg-transparent text-brand-500 hover:bg-brand-50 dark:hover:bg-brand-500/10',
  danger: 'bg-red-500 text-white hover:bg-red-600',
};

const sizes = {
  sm: 'px-4 py-2 text-sm rounded-xl',
  md: 'px-6 py-3 text-sm rounded-2xl',
  lg: 'px-8 py-4 text-base rounded-2xl',
};

interface Props extends Omit<HTMLMotionProps<'button'>, 'children'> {
  variant?: keyof typeof variants;
  size?: keyof typeof sizes;
  loading?: boolean;
  icon?: ReactNode;
  children?: ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { children, variant = 'primary', size = 'md', loading = false, disabled = false, className = '', icon, type = 'button', ...props },
  ref,
) {
  return (
    <motion.button
      ref={ref}
      type={type}
      whileTap={{ scale: 0.97 }}
      whileHover={{ scale: 1.02 }}
      disabled={disabled || loading}
      className={`font-display font-semibold transition-all duration-200 flex items-center justify-center gap-2 select-none disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {loading ? <span aria-hidden="true" className="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin" /> : icon}
      {children}
    </motion.button>
  );
});
