//frontend/src/hooks/useResource.test.tsx
import { renderHook, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useResource } from './useResource';

describe('useResource', () => {
  it('polls silently while shouldRefresh is true, then stops', async () => {
    const load = vi.fn()
      .mockResolvedValueOnce({ busy: true })
      .mockResolvedValueOnce({ busy: false });
    const stable = (s: AbortSignal) => load(s) as Promise<{ busy: boolean }>;
    const shouldRefresh = (d: { busy: boolean }) => d.busy;
    const { result } = renderHook(() => useResource(stable, { refreshMs: 20, shouldRefresh }));
    await waitFor(() => expect(result.current.state).toEqual({ status: 'success', data: { busy: false } }));
    await new Promise((r) => setTimeout(r, 80));
    expect(load).toHaveBeenCalledTimes(2);
  });

  it('reports errors', async () => {
    const load = (): Promise<number> => Promise.reject(new Error('x'));
    const { result } = renderHook(() => useResource(load));
    await waitFor(() => expect(result.current.state.status).toBe('error'));
  });
});