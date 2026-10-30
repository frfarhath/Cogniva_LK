//frontend/src/auth/ApiProvider.tsx
import { useAuth } from '@clerk/clerk-react';
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { createApiClient, type ApiClient, type TokenProvider } from '../api/client';
import { env } from '../config/env';

const ApiContext = createContext<ApiClient | null>(null);

/** Lets a client created once always call the latest Clerk getToken. */
class TokenBridge {
  private source: TokenProvider | undefined;
  set(source: TokenProvider): void {
    this.source = source;
  }
  readonly get: TokenProvider = (options) => (this.source ? this.source(options) : Promise.resolve(null));
}

/**
 * One API client for the whole app, so its identity never changes (data hooks depend on it).
 * It asks Clerk for a token on every request because session tokens last only ~60 s.
 */
export function ApiProvider({ children }: { children: ReactNode }) {
  const { getToken } = useAuth();
  const [bridge] = useState(() => new TokenBridge());
  const [client] = useState(() => createApiClient({ baseUrl: env.apiBaseUrl, getToken: bridge.get }));

  useEffect(() => {
    bridge.set((options) => getToken(options));
  }, [bridge, getToken]);

  return <ApiContext.Provider value={client}>{children}</ApiContext.Provider>;
}

export function useApi(): ApiClient {
  const client = useContext(ApiContext);
  if (!client) throw new Error('useApi must be used inside ApiProvider');
  return client;
}
