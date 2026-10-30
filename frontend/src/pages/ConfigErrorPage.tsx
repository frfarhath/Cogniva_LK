//frontend/src/pages/ConfigErrorPage.tsx
import { Card } from '../components/ui/Card';
import '../layout/shell.css';

export function ConfigErrorPage() {
  return (
    <div className="page-center">
      <Card title="Configuration needed">
        <p>
          <code>VITE_CLERK_PUBLISHABLE_KEY</code> is missing or is not a publishable key (it must start with{' '}
          <code>pk_test_</code> or <code>pk_live_</code>).
        </p>
        <p>Copy <code>.env.example</code> to <code>.env</code>, set the key, and restart the dev server.</p>
        <p>Never put a secret key (<code>sk_…</code>) in a <code>VITE_</code> variable.</p>
      </Card>
    </div>
  );
}
