import { Link } from 'react-router-dom';
import { FiAlertCircle, FiHome, FiArrowLeft } from 'react-icons/fi';

export default function NotFound() {
  return (
    <div style={{
      minHeight: '70vh',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '2rem',
    }}>
      <div className="glass-panel" style={{ maxWidth: '480px', textAlign: 'center', padding: '2.5rem' }}>
        <FiAlertCircle size={48} style={{ color: 'var(--warning-color)', marginBottom: '1rem' }} />
        <div style={{ fontSize: '3rem', fontWeight: 800, lineHeight: 1, marginBottom: '0.5rem' }}>404</div>
        <h2 style={{ marginBottom: '0.5rem' }}>Page Not Found</h2>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginBottom: '1.5rem' }}>
          The route you requested does not exist or has been moved.
        </p>
        <div style={{ display: 'flex', justifyContent: 'center', gap: '0.75rem' }}>
          <button className="btn btn-secondary" onClick={() => window.history.back()}>
            <FiArrowLeft size={16} /> Go Back
          </button>
          <Link to="/" className="btn btn-primary">
            <FiHome size={16} /> Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
