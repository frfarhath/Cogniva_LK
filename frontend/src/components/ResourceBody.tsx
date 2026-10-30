//frontend/src/components/ResourceBody.tsx
import type { ReactNode } from 'react';
import { describeError } from '../api/errors';
import type { ResourceState } from '../hooks/useResource';
import { Button } from './ui/Button';
import { Notice } from './ui/Notice';
import { Loading } from './ui/Spinner';
import './ui/forms.css';

/** Standard loading / error(+retry) / success rendering for a useResource state. */
export function ResourceBody<T>({ state, reload, children }: {
  state: ResourceState<T>;
  reload: () => void;
  children: (data: T) => ReactNode;
}) {
  if (state.status === 'loading') return <Loading />;
  if (state.status === 'error') {
    return (
      <div className="stack">
        <Notice kind="error">{describeError(state.error)}</Notice>
        <div><Button onClick={reload}>Retry</Button></div>
      </div>
    );
  }
  return <>{children(state.data)}</>;
}