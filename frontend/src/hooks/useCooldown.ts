import { useCallback, useEffect, useRef, useState } from 'react';

/** Disables a control briefly after a rate-limit response (Retry-After is not readable from the browser). */
export function useCooldown(ms: number) {
  const [cooling, setCooling] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const start = useCallback(() => {
    setCooling(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setCooling(false), ms);
  }, [ms]);
  return { cooling, start };
}
