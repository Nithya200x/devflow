import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  FiLayout, FiBox, FiGitBranch, FiGithub, FiServer, FiAlertTriangle,
  FiActivity, FiCpu, FiBarChart2, FiShield, FiLogOut,
  FiLayers, FiTerminal, FiMonitor, FiClock, FiTrendingUp, FiTool,
  FiBell, FiSend, FiCompass, FiGrid, FiDatabase, FiSettings,
} from 'react-icons/fi';
import { useAuth } from '../../hooks/useAuth';
import { getInitials } from '../../utils/helpers';

const NAV_SECTIONS = [
  {
    label: 'Overview',
    items: [
      { path: '/', label: 'Dashboard', icon: FiLayout },
    ],
  },
  {
    label: 'Code',
    items: [
      { path: '/repositories', label: 'Repositories', icon: FiGitBranch },
    ],
  },
  {
    label: 'Delivery',
    items: [
      { path: '/deployments', label: 'Deployments', icon: FiTerminal },
    ],
  },
  {
    label: 'Incidents',
    items: [
      { path: '/incidents', label: 'Incidents', icon: FiAlertTriangle },
      { path: '/ai-analysis', label: 'AI Analysis', icon: FiActivity },
    ],
  },
  {
    label: 'Observability',
    items: [
      { path: '/observability', label: 'Overview', icon: FiBarChart2 },
      { path: '/observability/metrics', label: 'Metrics', icon: FiCpu },
      { path: '/observability/live', label: 'Live', icon: FiMonitor },
      { path: '/observability/dashboards', label: 'Dashboards', icon: FiGrid },
      { path: '/observability/alerts', label: 'Alerts', icon: FiBell },
    ],
  },
  {
    label: 'Infrastructure',
    items: [
      { path: '/infrastructure', label: 'Overview', icon: FiServer },
      { path: '/infrastructure/kubernetes', label: 'Kubernetes', icon: FiDatabase },
      { path: '/infrastructure/docker', label: 'Docker', icon: FiBox },
    ],
  },
  {
    label: 'Insights',
    items: [
      { path: '/analytics', label: 'Analytics', icon: FiTrendingUp },
    ],
  },
  {
    label: 'System',
    items: [
      { path: '/notifications', label: 'Notifications', icon: FiSend },
      { path: '/diagnostics', label: 'Diagnostics', icon: FiTool },
      { path: '/architecture', label: 'Architecture', icon: FiLayers },
    ],
  },
];

export function Sidebar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const isActive = (path) => {
    if (['/', '/repositories', '/deployments', '/incidents', '/ai-analysis', 
         '/observability', '/infrastructure', '/analytics', '/notifications', 
         '/diagnostics', '/architecture'].includes(path)) {
      return location.pathname === path ? 'active' : '';
    }
    return location.pathname.startsWith(path) ? 'active' : '';
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <nav className="sidebar">
      <div className="sidebar-header">
        <div className="sidebar-logo"><FiLayers /></div>
        <h2>DevFlow</h2>
      </div>

      {NAV_SECTIONS.map((section) => (
        <div key={section.label}>
          <div className="sidebar-section-label">{section.label}</div>
          {section.items.map((item) => (
            <Link
              key={item.path}
              to={item.path}
              className={`sidebar-link ${isActive(item.path)}`}
            >
              <item.icon />
              <span>{item.label}</span>
            </Link>
          ))}
        </div>
      ))}

      <div className="sidebar-footer">
        <div className="user-profile">
          <div className="user-avatar">{getInitials(user?.username || 'U')}</div>
          <div className="user-info">
            <span className="user-name">{user?.username || 'User'}</span>
            <span className="user-role">
              <FiShield size={10} style={{ display: 'inline', marginRight: 3, verticalAlign: 'middle' }} />
              {user?.role || 'developer'}
            </span>
          </div>
          <button className="logout-btn" onClick={handleLogout} title="Logout">
            <FiLogOut size={16} />
          </button>
        </div>
      </div>
    </nav>
  );
}