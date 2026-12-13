import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, act } from '@testing-library/react';
import { usePolling } from '../hooks/usePolling';

function PollingHarness({ callback, intervalMs, enabled = true }) {
  usePolling(callback, intervalMs, enabled);
  return null;
}

describe('usePolling', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('skips ticks while tab is hidden and refreshes when visible', async () => {
    const cb = vi.fn().mockResolvedValue(undefined);
    render(<PollingHarness callback={cb} intervalMs={5000} />);
    expect(cb).toHaveBeenCalledTimes(1);

    Object.defineProperty(document, 'hidden', { configurable: true, value: true });
    await act(async () => {
      vi.advanceTimersByTime(10000);
    });
    expect(cb).toHaveBeenCalledTimes(1);

    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
    await act(async () => {
      document.dispatchEvent(new Event('visibilitychange'));
    });
    expect(cb).toHaveBeenCalledTimes(2);
  });

  it('prevents overlapping calls and aborts signal on unmount', async () => {
    let resolveFirst;
    let capturedSignal;
    const cb = vi.fn((signal) => {
      capturedSignal = signal;
      return new Promise((resolve) => { resolveFirst = resolve; });
    });

    const { unmount } = render(<PollingHarness callback={cb} intervalMs={1000} />);
    expect(cb).toHaveBeenCalledTimes(1);
    expect(capturedSignal.aborted).toBe(false);

    await act(async () => {
      vi.advanceTimersByTime(3000);
    });
    expect(cb).toHaveBeenCalledTimes(1); // still in-flight, no overlap

    unmount();
    expect(capturedSignal.aborted).toBe(true);
    resolveFirst();
  });
});
