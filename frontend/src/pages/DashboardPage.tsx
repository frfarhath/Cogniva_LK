//frontend/src/pages/DashboardPage.tsx
import { CollectionList } from '../../src/features/collections/CollectionList';
import { ConnectionStatus } from './ConnectionStatus';

export function DashboardPage() {
  return (
    <>
      <h1>Dashboard</h1>
      <CollectionList />
      <section className="section" aria-labelledby="status-heading" style={{ marginTop: 'var(--space-7)' }}>
        <h2 id="status-heading">Connection</h2>
        <ConnectionStatus />
      </section>
    </>
  );
}