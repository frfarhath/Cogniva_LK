//frontend/src/pages/AuthPages.tsx
import { SignIn, SignUp } from '@clerk/clerk-react';
import { motion } from 'framer-motion';
import { Logo } from '../components/Logo';
import type { ReactNode } from 'react';
import { ThemeToggle } from '../theme/ThemeToggle';

function AuthShell({ tagline, children }: { tagline: string; children: ReactNode }) {
  return (
    <div className="min-h-screen mesh-bg flex items-center justify-center p-4 bg-surface-light dark:bg-surface-dark relative">
      <div className="fixed inset-0 pointer-events-none overflow-hidden" aria-hidden="true">
        <div className="absolute top-1/4 -left-32 w-96 h-96 rounded-full bg-brand-500/10 blur-3xl" />
        <div className="absolute bottom-1/4 -right-32 w-96 h-96 rounded-full bg-violet-500/10 blur-3xl" />
      </div>
      <div className="absolute top-4 right-4"><ThemeToggle /></div>
      <motion.div initial={{ opacity: 0, y: 32 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, type: 'spring' }} className="relative flex flex-col items-center">
        <div className="flex flex-col items-center mb-6">
          <div className="mb-4"><Logo size="lg" /></div>
          <h1 className="font-display font-bold text-3xl gradient-text">Cogniva LK</h1>
          <p className="text-slate-500 dark:text-slate-400 text-sm mt-1">{tagline}</p>
        </div>
        {children}
      </motion.div>
    </div>
  );
}

export function SignInPage() {
  return (
    <AuthShell tagline="Your intelligent learning companion">
      <SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" forceRedirectUrl="/" />
    </AuthShell>
  );
}

export function SignUpPage() {
  return (
    <AuthShell tagline="Start your learning journey today">
      <SignUp routing="path" path="/sign-up" signInUrl="/sign-in" forceRedirectUrl="/" />
    </AuthShell>
  );
}
