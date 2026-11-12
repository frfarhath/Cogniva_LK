//frontend/src/pages/ConfigErrorPage.tsx
import { Card } from '../components/ui/Card';

export function ConfigErrorPage() {
  return (
    <div className="min-h-screen flex items-center justify-center p-4 mesh-bg bg-surface-light dark:bg-surface-dark">
      <Card title="Configuration needed" className="max-w-lg text-sm text-slate-600 dark:text-slate-300 space-y-3">
        <p><code>VITE_CLERK_PUBLISHABLE_KEY</code> is missing or is not a publishable key (it must start with <code>pk_test_</code> or <code>pk_live_</code>).</p>
        <p>Copy <code>.env.example</code> to <code>.env</code>, set the key, and restart the dev server.</p>
        <p>Never put a secret key (<code>sk_…</code>) in a <code>VITE_</code> variable.</p>
      </Card>
    </div>
  );
}
