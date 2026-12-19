import { Component } from 'react';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
    this._error = null;
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
    this._error = error;
    this.setState({ error, errorInfo });
  }

  handleRetry = () => {
    this._error = null;
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  render() {
    const error = this.state.error || this._error;
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback(error, this.handleRetry);
      }
      return (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-secondary)' }}>
          <h3 style={{ marginBottom: '0.5rem' }}>This tab failed to load</h3>
          <p style={{ fontSize: '0.85rem', marginBottom: '1rem' }}>
            {error?.message || 'An unexpected error occurred'}
          </p>
          <button className="btn btn-primary btn-sm" onClick={this.handleRetry}>
            Retry
          </button>
          {import.meta.env.DEV && this.state.errorInfo && (
            <details style={{ marginTop: '1rem', textAlign: 'left', fontSize: '0.7rem' }}>
              <summary>Error details</summary>
              <pre style={{ overflow: 'auto', maxHeight: '200px' }}>
                {error?.stack || String(error)}
              </pre>
            </details>
          )}
        </div>
      );
    }
    return this.props.children;
  }
}

export default ErrorBoundary;