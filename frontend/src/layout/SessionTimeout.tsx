//frontend/src/components/layout/SessionTimeout.tsx
import { useClerk } from '@clerk/clerk-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { IDLE_TIMEOUT_MS, IDLE_WARNING_MS } from '../../config/limits';
import { Button } from '../ui/Button';

const ACTIVITY_EVENTS = ['mousedown', 'mousemove', 'keydown', 'scroll', 'touchstart', 'click'] as const;

/**
 * Signs the user out after IDLE_TIMEOUT_MS without activity. A warning with a countdown appears
 * IDLE_WARNING_MS before sign-out, and any "Stay signed in" click resets the timer.
 */
export function SessionTimeout() {
  const { signOut } = useClerk();
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const lastActivity = useRef(Date.now());
  const warning = useRef(false);

  const stay = useCallback(() => {
    lastActivity.current = Date.now();
    warning.current = false;
    setSecondsLeft(null);
  }, []);

  useEffect(() => {
    const onActivity = () => {
      if (!warning.current) lastActivity.current = Date.now(); // once warned, only the button counts
    };
    for (const name of ACTIVITY_EVENTS) window.addEventListener(name, onActivity, { passive: true });

    const timer = window.setInterval(() => {
      const idle = Date.now() - lastActivity.current;
      if (idle >= IDLE_TIMEOUT_MS) {
        window.clearInterval(timer);
        void signOut({ redirectUrl: '/sign-in' });
      } else if (idle >= IDLE_TIMEOUT_MS - IDLE_WARNING_MS) {
        warning.current = true;
        setSecondsLeft(Math.max(0, Math.ceil((IDLE_TIMEOUT_MS - idle) / 1000)));
      }
    }, 1000);

    return () => {
      window.clearInterval(timer);
      for (const name of ACTIVITY_EVENTS) window.removeEventListener(name, onActivity);
    };
  }, [signOut]);

  if (secondsLeft === null) return null;
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
      <div role="alertdialog" aria-modal="true" aria-labelledby="idle-title" className="w-full max-w-sm bg-white dark:bg-surface-darkcard rounded-3xl shadow-glass p-6 text-center">
        <h2 id="idle-title" className="font-display font-bold text-lg text-slate-800 dark:text-slate-100 mb-2">Still there?</h2>
        <p className="text-sm text-slate-500 dark:text-slate-400 mb-5">
          You will be signed out in <strong>{secondsLeft}</strong> seconds because of inactivity.
        </p>
        <div className="flex gap-3">
          <Button variant="secondary" className="flex-1" onClick={() => void signOut({ redirectUrl: '/sign-in' })}>Sign out</Button>
          <Button className="flex-1" onClick={stay} autoFocus>Stay signed in</Button>
        </div>
      </div>
    </div>
  );
}
