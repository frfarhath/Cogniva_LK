
import { useCallback, useEffect, useState } from 'react';

export type ResourceState<T> =
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; error: unknown };

export interface ResourceOptions<T> {
  /** Re-fetch when this value changes. */
  refreshKey?: string | number;

  /** Re-fetch silently every `refreshMs` while `shouldRefresh(data)` is true. Keep both stable. */
  refreshMs?: number;
  shouldRefresh?: (data: T) => boolean;
}

/** `load` must be referentially stable (wrap it in useCallback). */
export function useResource<T>(
  load: (signal: AbortSignal) => Promise<T>,
  options?: ResourceOptions<T>,
) {
  const refreshKey = options?.refreshKey;
  const refreshMs = options?.refreshMs;
  const shouldRefresh = options?.shouldRefresh;

  const [state, setState] = useState<ResourceState<T>>({
    status: 'loading',
  });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;

    load(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;

        setState({ status: 'success', data });

        if (refreshMs && shouldRefresh?.(data)) {
          timer = setTimeout(
            () => setNonce((n) => n + 1),
            refreshMs,
          );
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setState({ status: 'error', error });
        }
      });

    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [load, nonce, refreshKey, refreshMs, shouldRefresh]);

  /** Show the loading state, then fetch again. */
  const reload = useCallback(() => {
    setState({ status: 'loading' });
    setNonce((n) => n + 1);
  }, []);

  /** Fetch again without flashing the loading state. */
  const refresh = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  return { state, reload, refresh };
}
