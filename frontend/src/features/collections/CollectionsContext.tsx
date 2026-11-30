//frontend/src/features/collections/CollectionsContext.tsx
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import { listCollections } from '../../api/endpoints';
import type { Collection } from '../../api/types';
import { useApi } from '../../auth/ApiProvider';
import { FETCH_ALL_PAGE_SIZE } from '../../config/limits';
import { useResource, type ResourceState } from '../../hooks/useResource';
import { fetchAllPages } from '../../lib/fetchAll';

interface Value {
  /** Every collection of the signed-in user (all pages), shared by the sidebar and the dashboard. */
  collections: ResourceState<Collection[]>;
  reload: () => void;
  /** Bumps a version so the sidebar and dashboard refetch (after create / rename / delete / upload). */
  bump: () => void;
  version: number;
  createOpen: boolean;
  openCreate: () => void;
  closeCreate: () => void;
}

const noop = () => undefined;
const CollectionsContext = createContext<Value>({
  collections: { status: 'loading' },
  reload: noop,
  bump: noop,
  version: 0,
  createOpen: false,
  openCreate: noop,
  closeCreate: noop,
});

export function CollectionsProvider({ children }: { children: ReactNode }) {
  const api = useApi();
  const [version, setVersion] = useState(0);
  const [createOpen, setCreateOpen] = useState(false);

  // One request of up to 100 collections instead of many sequential pages of 12.
  const load = useCallback(
    (signal: AbortSignal) =>
      fetchAllPages(
        (offset) => listCollections(api, { limit: FETCH_ALL_PAGE_SIZE, offset }, signal),
        FETCH_ALL_PAGE_SIZE,
      ),
    [api],
  );
  const { state, reload } = useResource(load, { refreshKey: version });

  const bump = useCallback(() => setVersion((v) => v + 1), []);
  const openCreate = useCallback(() => setCreateOpen(true), []);
  const closeCreate = useCallback(() => setCreateOpen(false), []);

  const value = useMemo(
    () => ({ collections: state, reload, bump, version, createOpen, openCreate, closeCreate }),
    [state, reload, bump, version, createOpen, openCreate, closeCreate],
  );
  return <CollectionsContext.Provider value={value}>{children}</CollectionsContext.Provider>;
}

export const useCollections = (): Value => useContext(CollectionsContext);