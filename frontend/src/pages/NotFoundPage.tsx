//frontend/src/pages/NotFoundPage.tsx
import { Link } from 'react-router-dom';
import { Card } from '../components/ui/Card';

export function NotFoundPage() {
  return (
    <div className="max-w-lg mx-auto">
      <Card title="Page not found">
        <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">That page does not exist.</p>
        <Link to="/" className="text-brand-500 font-display font-semibold hover:text-brand-600">Back to the dashboard</Link>
      </Card>
    </div>
  );
}
