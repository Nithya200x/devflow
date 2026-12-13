import { useEffect, useRef } from 'react';

// Polls `callback` on a fixed interval.
// - Skips ticks while the tab is hidden (and refreshes immediately when it becomes visible)
// - Never runs overlapping ticks (waits for async callbacks to settle)
// - Cancels post-unmount state updates via a `cancelled` guard
export function usePolling(callback, intervalMs, enabled = true) {
  const savedCallback = useRef(callback);

  useEffect(() => {
    savedCallback.current = callback;
  }, [callback]);

  useEffect(() => {
    if (!enabled) return undefined;
    let cancelled = false;
    let inFlight = false;
    let controller = null;

    const tick = async () => {
      if (cancelled || document.hidden || inFlight) return;
      inFlight = true;
      controller = new AbortController();
      try {
        await savedCallback.current(controller.signal);
      } catch {
        // polling callbacks handle their own errors; never let one break the loop
      } finally {
        inFlight = false;
      }
    };

    tick();
    const id = setInterval(tick, intervalMs);
    const onVisibility = () => {
      if (!document.hidden) tick();
    };
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      cancelled = true;
      controller?.abort();
      clearInterval(id);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [intervalMs, enabled]);
}
