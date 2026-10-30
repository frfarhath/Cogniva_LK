//frontend/src/pages/ConnectionStatus.tsx
import { useCallback } from 'react';
import { getMe, getReadiness } from '../api/endpoints';
import { useApi } from '../auth/ApiProvider';
import { ResourceBody } from '../components/ResourceBody';
import { Card } from '../components/ui/Card';
import { Notice } from '../components/ui/Notice';
import { useResource } from '../hooks/useResource';
import '../layout/shell.css';

export function ConnectionStatus() {
  const api = useApi();
  const loadMe = useCallback((signal: AbortSignal) => getMe(api, signal), [api]);
  const loadReady = useCallback((signal: AbortSignal) => getReadiness(api, signal), [api]);
  const me = useResource(loadMe);
  const ready = useResource(loadReady);

  return (
    <div className="grid">
      <Card title="Your account">
        <ResourceBody state={me.state} reload={me.reload}>
          {(data) => (
            <div className="stack">
              <Notice kind="success">Signed in and verified by the API.</Notice>
              <p>Account created {new Date(data.created_at).toLocaleDateString()}.</p>
            </div>
          )}
        </ResourceBody>
      </Card>
      <Card title="Backend status">
        <ResourceBody state={ready.state} reload={ready.reload}>
          {(data) => (
            <>
              <Notice kind={data.status === 'ready' ? 'success' : 'warning'}>
                {data.status === 'ready' ? 'The API is ready.' : 'The API is up but not fully ready.'}
              </Notice>
              <ul className="checks">
                {Object.entries(data.checks).map(([name, result]) => (
                  <li key={name}>
                    <span>{name}</span>
                    <span className={`badge badge--${result === 'ok' ? 'ok' : 'fail'}`}>{result === 'ok' ? '✓ OK' : '✕ Failed'}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </ResourceBody>
      </Card>
    </div>
  );
}