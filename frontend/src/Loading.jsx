import { DotLottieReact } from '@lottiefiles/dotlottie-react';
import animation from './assets/loading-money.lottie?url';

const reducedMotion = typeof window !== 'undefined'
  && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

function Bone({ className = '' }) {
  return <span className={`bone ${className}`} aria-hidden="true" />;
}

/* Skeleton shapes with the "Loading money" animation centred over them. */
function Overlay({ label, size = 'md', children, className = '' }) {
  return <div className={`skeleton ${className}`} role="status" aria-live="polite">
    <span className="visually-hidden">{label}</span>
    {children}
    <div className={`skeleton-lottie skeleton-lottie-${size}`} aria-hidden="true">
      <DotLottieReact src={animation} loop autoplay={!reducedMotion} />
    </div>
  </div>;
}

function Table({ rows = 5 }) {
  return <div className="skeleton-table">
    <Bone className="bone-heading" />
    {Array.from({ length: rows }, (_, index) => <Bone key={index} className="bone-row" />)}
  </div>;
}

export function SectionSkeleton({ label }) {
  return <Overlay label={label}>
    <div className="skeleton-actions">
      {Array.from({ length: 6 }, (_, index) => <Bone key={index} className="bone-action" />)}
    </div>
    <Table />
  </Overlay>;
}

export function DashboardSkeleton({ label }) {
  return <Overlay label={label} size="lg">
    <div className="kpi-row">
      {['primary', 'success', 'warning', 'danger'].map(tone => <div key={tone} className={`bone-kpi bone-${tone}`}>
        <Bone className="bone-kpi-body" /><Bone className="bone-kpi-footer" />
      </div>)}
    </div>
    <Bone className="bone-band" />
    <div className="chart-grid">
      {[0, 1].map(index => <div key={index} className="skeleton-chart">
        <Bone className="bone-title" /><Bone className="bone-chart" />
      </div>)}
    </div>
  </Overlay>;
}

export function WorkspaceSkeleton({ label }) {
  return <Overlay label={label} size="lg" className="skeleton-shell">
    <div className="shell">
      <aside className="sidebar">
        <div className="sidebar-search"><Bone className="bone-input" /></div>
        <ul>{Array.from({ length: 10 }, (_, index) => <li key={index}><Bone className="bone-nav" /></li>)}</ul>
      </aside>
      <div className="content">
        <div className="page-header"><Bone className="bone-h1" /></div>
        <div className="kpi-row">
          {['primary', 'success', 'warning', 'danger'].map(tone => <div key={tone} className={`bone-kpi bone-${tone}`}>
            <Bone className="bone-kpi-body" /><Bone className="bone-kpi-footer" />
          </div>)}
        </div>
        <Table rows={4} />
      </div>
    </div>
  </Overlay>;
}

export function InlineSkeleton({ label }) {
  return <Overlay label={label} size="sm"><Table rows={3} /></Overlay>;
}
