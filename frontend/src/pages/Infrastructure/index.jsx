import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FiServer, FiBox, FiActivity, FiList, FiGrid, FiLayers, FiMonitor, FiDatabase, FiRefreshCw, FiCpu, FiHardDrive } from 'react-icons/fi';
import * as k8sService from '../../services/kubernetesService';
import * as dockerService from '../../services/dockerService';
import { LoadingSpinner } from '../../components/Common/LoadingSpinner';
import { NetworkError } from '../../components/Common/NetworkError';
import { EmptyState } from '../../components/Common/EmptyState';
import { usePolling } from '../../hooks/usePolling';

const TABS = [
  { key: 'overview', label: 'Overview', icon: FiServer },
  { key: 'kubernetes', label: 'Kubernetes', icon: FiDatabase },
  { key: 'docker', label: 'Docker', icon: FiBox },
];

function HealthCard({ health, title, icon: Icon }) {
  if (!health || !health.connected) {
    return (
      <div className="glass-panel">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
          <Icon size={18} />
          <h3 style={{ margin: 0, fontSize: '0.95rem' }}>{title} Health</h3>
          <span className="badge danger">Disconnected</span>
        </div>
        <p style={{ color: 'var(--text-secondary)', margin: 0 }}>
          {health?.reason || `${title} is not reachable`}
        </p>
      </div>
    );
  }

  return (
    <div className="glass-panel">
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
        <Icon size={18} />
        <h3 style={{ margin: 0, fontSize: '0.95rem' }}>{title} Health</h3>
        <span className="badge success">Connected</span>
      </div>
      <div style={{ display: 'flex', gap: '2rem', flexWrap: 'wrap' }}>
        <div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Status</div>
          <div style={{ fontSize: '1.5rem', fontWeight: '700', color: '#fff' }}>
            {health.status || 'Connected'}
          </div>
        </div>
        {health.nodes_total !== undefined && (
          <>
            <div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Nodes</div>
              <div style={{ fontSize: '1.5rem', fontWeight: '700', color: '#fff' }}>
                {health.nodes_ready}<span style={{ color: 'var(--text-secondary)', fontSize: '1rem' }}> / {health.nodes_total}</span>
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Pods Running</div>
              <div style={{ fontSize: '1.5rem', fontWeight: '700', color: '#22c55e' }}>{health.pods_running}</div>
            </div>
            <div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Pods Failed</div>
              <div style={{ fontSize: '1.5rem', fontWeight: '700', color: health.pods_failed > 0 ? '#ef4444' : 'var(--text-secondary)' }}>{health.pods_failed}</div>
            </div>
          </>
        )}
        {health.containers_total !== undefined && (
          <>
            <div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Containers</div>
              <div style={{ fontSize: '1.5rem', fontWeight: '700', color: '#fff' }}>
                {health.containers_running}<span style={{ color: 'var(--text-secondary)', fontSize: '1rem' }}> / {health.containers_total}</span>
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', textTransform: 'uppercase' }}>Images</div>
              <div style={{ fontSize: '1.5rem', fontWeight: '700', color: '#22c55e' }}>{health.images_count}</div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function NotConfiguredSection({ icon: Icon, title, reason, setupUrl }) {
  return (
    <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
      <h3 style={{ fontSize: '0.95rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <Icon /> {title}
      </h3>
      <EmptyState
        icon={Icon}
        message={title + " Not Connected"}
        description={reason || 'Configure connection to use this feature'}
        action={setupUrl ? { label: 'View Setup Guide', onClick: () => window.open(setupUrl, '_blank', 'noopener,noreferrer') } : null}
      />
    </div>
  );
}

function KubernetesDetails({ health, pods, deployments, services }) {
  if (!health || !health.connected) return null;

  return (
    <>
      <div className="glass-panel" style={{ marginBottom: '1.5rem', padding: '1.25rem', overflow: 'hidden' }}>
        <h3 style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiGrid size={14} /> Cluster Topology
        </h3>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', fontSize: '0.82rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.5rem 0.75rem', background: 'rgba(255,255,255,0.03)', borderRadius: '6px' }}>
            <FiMonitor size={16} style={{ color: '#3b82f6' }} />
            <span style={{ fontWeight: 600 }}>Cluster</span>
            <span style={{ color: 'var(--text-secondary)', fontSize: '0.75rem' }}>({health.nodes_ready || 0} nodes)</span>
          </div>
          <div style={{ marginLeft: '1.5rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {[...new Set(pods.map(p => p.namespace).filter(Boolean))].slice(0, 6).map(ns => {
              const nsPods = pods.filter(p => p.namespace === ns);
              const nsDeployments = deployments.filter(d => d.namespace === ns);
              const nsServices = services.filter(s => s.namespace === ns);
              return (
                <div key={ns} style={{ padding: '0.5rem 0.75rem', background: 'rgba(255,255,255,0.03)', borderRadius: '6px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
                    <FiLayers size={14} style={{ color: '#8b5cf6' }} />
                    <span style={{ fontWeight: 600 }}>{ns}</span>
                    <span className="badge neutral" style={{ fontSize: '0.65rem' }}>{nsPods.length} pods</span>
                    {nsDeployments.length > 0 && <span className="badge neutral" style={{ fontSize: '0.65rem' }}>{nsDeployments.length} deployments</span>}
                    {nsServices.length > 0 && <span className="badge neutral" style={{ fontSize: '0.65rem' }}>{nsServices.length} services</span>}
                  </div>
                  <div style={{ marginLeft: '1.5rem', display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                    {nsDeployments.slice(0, 4).map(dep => (
                      <div key={dep.name} style={{ padding: '0.25rem 0.5rem', background: 'rgba(59,130,246,0.1)', borderRadius: '4px', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                        <FiBox size={10} style={{ color: '#3b82f6' }} />
                        {dep.name}
                      </div>
                    ))}
                    {nsDeployments.length > 4 && <span style={{ color: 'var(--text-secondary)', fontSize: '0.7rem' }}>+{nsDeployments.length - 4} more</span>}
                  </div>
                  <div style={{ marginLeft: '1.5rem', marginTop: '0.3rem', display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                    {nsPods.slice(0, 6).map(pod => (
                      <div key={pod.name} style={{ padding: '0.2rem 0.4rem', background: 'rgba(34,197,94,0.08)', borderRadius: '4px', fontSize: '0.7rem', display: 'flex', alignItems: 'center', gap: '0.2rem' }}>
                        <FiServer size={9} style={{ color: pod.status === 'Running' ? '#22c55e' : '#ef4444' }} />
                        {pod.name?.length > 20 ? pod.name.substring(0, 20) + '...' : pod.name}
                      </div>
                    ))}
                    {nsPods.length > 6 && <span style={{ color: 'var(--text-secondary)', fontSize: '0.7rem' }}>+{nsPods.length - 6} more</span>}
                  </div>
                </div>
              );
            })}
            {[...new Set(pods.map(p => p.namespace).filter(Boolean))].length > 6 && (
              <div style={{ color: 'var(--text-secondary)', fontSize: '0.75rem', textAlign: 'center', padding: '0.25rem' }}>
                +{[...new Set(pods.map(p => p.namespace).filter(Boolean))].length - 6} more namespaces
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}

function PodsTable({ pods }) {
  if (!pods || pods.length === 0) {
    return (
      <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: '0.95rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiBox /> Pods
        </h3>
        <EmptyState icon={FiBox} message="No pods found" description="No pods are running in this cluster" />
      </div>
    );
  }

  return (
    <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
        <FiBox size={18} />
        <h3 style={{ margin: 0, fontSize: '0.95rem' }}>Pods</h3>
        <span className="badge info">{pods.length} total</span>
      </div>
      <div className="table-container">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Namespace</th>
              <th>Status</th>
              <th>Restarts</th>
              <th>Age</th>
            </tr>
          </thead>
          <tbody>
            {pods.slice(0, 50).map((pod, i) => (
              <tr key={pod.name || i}>
                <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{pod.name}</td>
                <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{pod.namespace}</td>
                <td>
                  <span className={`badge ${pod.status === 'Running' ? 'success' : pod.status === 'Pending' ? 'pending' : 'danger'}`}>
                    {pod.status}
                  </span>
                </td>
                <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{pod.restart_count}</td>
                <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{pod.start_time ? new Date(pod.start_time).toLocaleString() : '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function DeploymentsTable({ deployments }) {
  if (!deployments || deployments.length === 0) {
    return (
      <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: '0.95rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiActivity /> Deployments
        </h3>
        <p style={{ color: 'var(--text-secondary)', margin: 0 }}>No deployments found</p>
      </div>
    );
  }

  return (
    <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
        <FiActivity size={18} />
        <h3 style={{ margin: 0, fontSize: '0.95rem' }}>Deployments</h3>
        <span className="badge info">{deployments.length} total</span>
      </div>
      <div className="table-container">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Namespace</th>
              <th>Ready</th>
              <th>Desired</th>
              <th>Available</th>
            </tr>
          </thead>
          <tbody>
            {deployments.map((dep, i) => (
              <tr key={dep.name || i}>
                <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{dep.name}</td>
                <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{dep.namespace}</td>
                <td>
                  <span className={`badge ${dep.ready_replicas > 0 ? 'success' : 'danger'}`}>
                    {dep.ready_replicas}
                  </span>
                </td>
                <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{dep.replicas}</td>
                <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{dep.available_replicas}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ServicesTable({ services }) {
  if (!services || services.length === 0) {
    return (
      <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: '0.95rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiList /> Services
        </h3>
        <p style={{ color: 'var(--text-secondary)', margin: 0 }}>No services found</p>
      </div>
    );
  }

  return (
    <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
        <FiList size={18} />
        <h3 style={{ margin: 0, fontSize: '0.95rem' }}>Services</h3>
        <span className="badge info">{services.length} total</span>
      </div>
      <div className="table-container">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Namespace</th>
              <th>Type</th>
              <th>Cluster IP</th>
              <th>Ports</th>
            </tr>
          </thead>
          <tbody>
            {services.map((svc, i) => (
              <tr key={svc.name || i}>
                <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{svc.name}</td>
                <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{svc.namespace}</td>
                <td><span className="badge neutral">{svc.type}</span></td>
                <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{svc.cluster_ip}</td>
                <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>
                  {svc.ports && svc.ports.map(p => `${p.port}${p.protocol ? '/' + p.protocol : ''}`).join(', ')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function DockerDetails({ health, containers, images }) {
  if (!health || !health.connected) return null;

  return (
    <div className="grid-cards" style={{ marginTop: '1rem' }}>
      <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: '0.95rem', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiCpu size={18} /> Containers
        </h3>
        {containers && containers.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Image</th>
                  <th>Status</th>
                  <th>Ports</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {containers.slice(0, 20).map((c, i) => (
                  <tr key={c.Id || i}>
                    <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{c.Names?.[0] || c.Id?.substring(0, 12)}</td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{c.Image}</td>
                    <td><span className={`badge ${c.State === 'running' ? 'success' : 'danger'}`}>{c.State}</span></td>
                    <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {c.Ports?.map(p => `${p.IP}:${p.PrivatePort}->${p.PublicPort}/${p.Type}`).join(', ') || '—'}
                    </td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{c.Created ? new Date(c.Created * 1000).toLocaleString() : '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState icon={FiBox} message="No containers running" description="No Docker containers are currently running" />
        )}
      </div>

      <div className="glass-panel" style={{ gridColumn: '1 / -1' }}>
        <h3 style={{ fontSize: '0.95rem', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <FiHardDrive size={18} /> Images
        </h3>
        {images && images.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Repository</th>
                  <th>Tag</th>
                  <th>Size</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {images.slice(0, 20).map((img, i) => (
                  <tr key={img.Id || i}>
                    <td style={{ fontWeight: 600, fontFamily: 'var(--mono-font)', fontSize: '0.8rem' }}>{img.RepoTags?.[0]?.split(':')[0] || '—'}</td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{img.RepoTags?.[0]?.split(':')[1] || 'latest'}</td>
                    <td style={{ fontFamily: 'var(--mono-font)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>{img.Size ? (img.Size / 1024 / 1024).toFixed(1) + ' MB' : '—'}</td>
                    <td style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>{img.Created ? new Date(img.Created * 1000).toLocaleString() : '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState icon={FiHardDrive} message="No images" description="No Docker images available" />
        )}
      </div>
    </div>
  );
}

function isNotConfigured(response) {
  return response && response.configured === false;
}

export default function Infrastructure() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = TABS.some(t => t.key === searchParams.get('tab')) ? searchParams.get('tab') : 'overview';
  const setActiveTab = (tabKey) => setSearchParams({ tab: tabKey }, { replace: true });

  const [k8sHealth, setK8sHealth] = useState(null);
  const [pods, setPods] = useState([]);
  const [podsNotConfigured, setPodsNotConfigured] = useState(false);
  const [deployments, setDeployments] = useState([]);
  const [depNotConfigured, setDepNotConfigured] = useState(false);
  const [services, setServices] = useState([]);
  const [svcNotConfigured, setSvcNotConfigured] = useState(false);

  const [dockerHealth, setDockerHealth] = useState(null);
  const [containers, setContainers] = useState([]);
  const [images, setImages] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchK8s = useCallback(async () => {
    try {
      const [healthData, podsData, depData, svcData] = await Promise.all([
        k8sService.getKubernetesHealth().catch(() => ({ connected: false })),
        k8sService.listPods().catch(() => ({ pods: [], count: 0, configured: false, reason: 'Kubernetes not connected' })),
        k8sService.listDeployments().catch(() => ({ deployments: [], count: 0, configured: false, reason: 'Kubernetes not connected' })),
        k8sService.listServices().catch(() => ({ services: [], count: 0, configured: false, reason: 'Kubernetes not connected' })),
      ]);
      setK8sHealth(healthData);
      setPodsNotConfigured(isNotConfigured(podsData));
      setPods(podsData.pods || []);
      setDepNotConfigured(isNotConfigured(depData));
      setDeployments(depData.deployments || []);
      setSvcNotConfigured(isNotConfigured(svcData));
      setServices(svcData.services || []);
    } catch (err) {
      console.error('K8s fetch error:', err);
    }
  }, []);

  const fetchDocker = useCallback(async () => {
    try {
      const [healthData, containersData, imagesData] = await Promise.all([
        dockerService.getDockerHealth().catch(() => ({ connected: false, containers_running: 0, containers_total: 0, images_count: 0 })),
        dockerService.listContainers({ all: true }).catch(() => ({ containers: [], count: 0 })),
        dockerService.listImages().catch(() => ({ images: [], count: 0 })),
      ]);
      setDockerHealth(healthData);
      setContainers(healthData.configured ? containersData.containers || [] : []);
      setImages(healthData.configured ? imagesData.images || [] : []);
    } catch (err) {
      console.error('Docker fetch error:', err);
    }
  }, []);

  const fetchAll = useCallback(async () => {
    setLoading(true);
    try {
      await Promise.all([fetchK8s(), fetchDocker()]);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [fetchK8s, fetchDocker]);

  useEffect(() => { (async () => { await fetchAll(); })(); }, [fetchAll]);
  usePolling(fetchAll, 15000);

  if (loading) return <LoadingSpinner />;
  if (error) return <NetworkError error={error} onRetry={fetchAll} />;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Infrastructure</h1>
          <p className="page-subtitle">Kubernetes cluster and Docker daemon monitoring.</p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {TABS.map(tab => (
            <button
              key={tab.key}
              className={`btn ${activeTab === tab.key ? '' : 'btn-ghost'}`}
              onClick={() => setActiveTab(tab.key)}
              style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}
            >
              <tab.icon size={14} />
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {activeTab === 'overview' && (
        <>
          <div className="grid-cards" style={{ marginBottom: '2rem' }}>
            <HealthCard health={k8sHealth} title="Kubernetes" icon={FiDatabase} />
            <HealthCard health={dockerHealth} title="Docker" icon={FiBox} />
          </div>

          <div className="grid-cards" style={{ marginBottom: '1.5rem' }}>
            <div className="glass-panel">
              <h3 style={{ fontSize: '0.95rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <FiCpu size={18} /> Quick Stats
              </h3>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '1rem' }}>
                <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: '8px', textAlign: 'center' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: 700, color: k8sHealth?.connected ? '#22c55e' : '#ef4444' }}>
                    {k8sHealth?.connected ? 'Connected' : 'Disconnected'}
                  </div>
                  <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Kubernetes</div>
                </div>
                <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: '8px', textAlign: 'center' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: 700, color: dockerHealth?.connected ? '#22c55e' : '#ef4444' }}>
                    {dockerHealth?.connected ? 'Connected' : 'Disconnected'}
                  </div>
                  <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Docker</div>
                </div>
                <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: '8px', textAlign: 'center' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--accent-color)' }}>
                    {k8sHealth?.pods_running || 0}
                  </div>
                  <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Pods Running</div>
                </div>
                <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: '8px', textAlign: 'center' }}>
                  <div style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--accent-color)' }}>
                    {dockerHealth?.containers_running || 0}
                  </div>
                  <div style={{ color: 'var(--text-secondary)', fontSize: '0.8rem' }}>Containers</div>
                </div>
              </div>
            </div>
          </div>

          <KubernetesDetails health={k8sHealth} pods={pods} deployments={deployments} services={services} />
          <DockerDetails health={dockerHealth} containers={containers} images={images} />
        </>
      )}

      {activeTab === 'kubernetes' && (
        <>
          <div className="glass-panel" style={{ marginBottom: '1.5rem' }}>
            <h3 style={{ fontSize: '0.95rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <FiDatabase size={18} /> Cluster Health
            </h3>
            <HealthCard health={k8sHealth} title="Kubernetes" icon={FiDatabase} />
          </div>

          {podsNotConfigured ? (
            <NotConfiguredSection icon={FiBox} title="Pods" reason={k8sHealth?.reason || 'Kubernetes cluster not connected'} setupUrl="https://github.com/Nithya200x/devflow/blob/main/docs/KUBERNETES_INTEGRATION.md" />
          ) : (
            <PodsTable pods={pods} />
          )}
          {depNotConfigured ? (
            <NotConfiguredSection icon={FiActivity} title="Deployments" reason={k8sHealth?.reason || 'Kubernetes cluster not connected'} setupUrl="https://github.com/Nithya200x/devflow/blob/main/docs/KUBERNETES_INTEGRATION.md" />
          ) : (
            <DeploymentsTable deployments={deployments} />
          )}
          {svcNotConfigured ? (
            <NotConfiguredSection icon={FiList} title="Services" reason={k8sHealth?.reason || 'Kubernetes cluster not connected'} setupUrl="https://github.com/Nithya200x/devflow/blob/main/docs/KUBERNETES_INTEGRATION.md" />
          ) : (
            <ServicesTable services={services} />
          )}
        </>
      )}

      {activeTab === 'docker' && (
        <>
          <div className="glass-panel" style={{ marginBottom: '1.5rem' }}>
            <h3 style={{ fontSize: '0.95rem', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <FiBox size={18} /> Docker Health
            </h3>
            <HealthCard health={dockerHealth} title="Docker" icon={FiBox} />
          </div>

          <DockerDetails health={dockerHealth} containers={containers} images={images} />
        </>
      )}
    </div>
  );
}