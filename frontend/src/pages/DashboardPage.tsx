//frontend/src/pages/DashboardPage.tsx
import { useCallback } from 'react';
import { getMe, getReadiness } from '../api/endpoints';
import { describeError } from '../api/errors';
import { useApi } from '../auth/ApiProvider';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { Notice } from '../components/ui/Notice';
import { Loading } from '../components/ui/Spinner';
import { useResource, type ResourceState } from '../hooks/useResource';
import '../layout/shell.css';

function Body<T>({ state, reload, children }: {
  state: ResourceState<T>;
  reload: () => void;
  children: (data: T) => React.ReactNode;
}) {
  if (state.status === 'loading') return <Loading />;
  if (state.status === 'error') {
    return (
      <>
        <Notice kind="error">{describeError(state.error)}</Notice>
        <p style={{ marginTop: 'var(--space-3)' }}><Button onClick={reload}>Retry</Button></p>
      </>
    );
  }
  return <>{children(state.data)}</>;
}

export function DashboardPage() {
  const api = useApi();
  const loadMe = useCallback((signal: AbortSignal) => getMe(api, signal), [api]);
  const loadReady = useCallback((signal: AbortSignal) => getReadiness(api, signal), [api]);
  const me = useResource(loadMe);
  const ready = useResource(loadReady);

  return (
    <>
      <h1>Dashboard</h1>
      <p>Phase 1 checks the connection to your Cogniva backend. Collections arrive in the next phase.</p>
      <div className="grid">
        <Card title="Your account">
          <Body state={me.state} reload={me.reload}>
            {(data) => (
              <>
                <Notice kind="success">Signed in and verified by the API.</Notice>
                <p style={{ marginTop: 'var(--space-3)' }}>
                  Account created {new Date(data.created_at).toLocaleDateString()}.
                </p>
              </>
            )}
          </Body>
        </Card>
        <Card title="Backend status">
          <Body state={ready.state} reload={ready.reload}>
            {(data) => (
              <>
                <Notice kind={data.status === 'ready' ? 'success' : 'warning'}>
                  {data.status === 'ready' ? 'The API is ready.' : 'The API is up but not fully ready.'}
                </Notice>
                <ul className="checks">
                  {Object.entries(data.checks).map(([name, result]) => (
                    <li key={name}>
                      <span>{name}</span>
                      <span className={`badge badge--${result === 'ok' ? 'ok' : 'fail'}`}>
                        {result === 'ok' ? '✓ OK' : '✕ Failed'}
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </Body>
        </Card>
      </div>
    </>
  );
}
