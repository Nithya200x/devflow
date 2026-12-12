const VARIANTS = ['blue', 'green', 'red', 'violet', 'cyan', 'amber'];

const HEX_TO_VARIANT = {
  '#22c55e': 'green',
  '#3b82f6': 'blue',
  '#f59e0b': 'amber',
  '#ef4444': 'red',
  '#8b5cf6': 'violet',
  '#06b6d4': 'cyan',
};

export function StatCard({ icon: Icon, label, value, color = 'blue' }) {
  const variant = VARIANTS.includes(color) ? color : (HEX_TO_VARIANT[color] || 'blue');
  return (
    <div className="glass-panel stat-card">
      <div className={`stat-icon-wrap ${variant}`}><Icon /></div>
      <div className="stat-content">
        <h3>{label}</h3>
        <p>{value}</p>
      </div>
    </div>
  );
}
