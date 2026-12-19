import { render, screen, act } from '@testing-library/react';
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';
import { ErrorBoundary } from '../components/Common/ErrorBoundary';

describe('ErrorBoundary', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    console.error.mockRestore();
  });

  it('renders children when no error', () => {
    render(
      <ErrorBoundary>
        <div data-testid="child">Child content</div>
      </ErrorBoundary>
    );
    expect(screen.getByTestId('child')).toBeInTheDocument();
  });

  it('shows fallback when child throws', () => {
    const ThrowError = () => {
      throw new Error('Test error');
    };
    render(
      <ErrorBoundary>
        <ThrowError />
      </ErrorBoundary>
    );
    expect(screen.getByText('This tab failed to load')).toBeInTheDocument();
    expect(screen.getByText('Test error')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
  });

  it('shows custom fallback when provided', () => {
    const ThrowError = () => {
      throw new Error('Custom error');
    };
    const CustomFallback = ({ error, retry }) => (
      <div data-testid="custom-fallback">
        <span>Custom: {error?.message || 'Unknown error'}</span>
        <button onClick={retry}>Retry</button>
      </div>
    );
    render(
      <ErrorBoundary fallback={CustomFallback}>
        <ThrowError />
      </ErrorBoundary>
    );
    expect(screen.getByTestId('custom-fallback')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
  });

  it('retries when retry button clicked', () => {
    let shouldThrow = true;
    const ThrowError = () => {
      if (shouldThrow) throw new Error('Test error');
      return <div data-testid="recovered">Recovered</div>;
    };
    render(
      <ErrorBoundary>
        <ThrowError />
      </ErrorBoundary>
    );
    expect(screen.getByText('This tab failed to load')).toBeInTheDocument();
    act(() => {
      shouldThrow = false;
      screen.getByRole('button', { name: /retry/i }).click();
    });
    expect(screen.getByTestId('recovered')).toBeInTheDocument();
  });
});