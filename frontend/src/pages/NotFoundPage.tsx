//frontend/src/pages/NotFoundPage.tsx
import { Link } from 'react-router-dom';
import { Card } from '../components/ui/Card';

export function NotFoundPage() {
  return (
    <Card title="Page not found">
      <p>That page does not exist.</p>
      <Link to="/">Back to the dashboard</Link>
    </Card>
  );
}
