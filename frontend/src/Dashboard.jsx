import { useEffect, useState } from 'react';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart,
  Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import {
  FaArrowCircleRight, FaExclamationTriangle, FaGavel, FaMoneyBillAlt, FaUniversity, FaUsers,
} from 'react-icons/fa';
import { DashboardSkeleton } from './Loading.jsx';
import { translate } from './operationCatalog.js';

const tiles = [
  ['proposed', 'pending_loans', FaUsers, 'primary'],
  ['approved', 'loans_to_disburse', FaGavel, 'success'],
  ['active', 'active_loans', FaMoneyBillAlt, 'warning'],
  ['arrears', 'loans_in_arrears', FaExclamationTriangle, 'danger'],
];
const productColors = ['#0b62a4', '#7a92a3', '#4da74d', '#afd8f8', '#edc240', '#cb4b4b'];
const donutColors = ['#00a65a', '#f56954', '#3c8dbc', '#f39c12', '#00c0ef', '#d2d6de'];
const axis = { stroke: '#aaa', fontSize: 12, fill: '#555' };

function today() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function lastMonths(day) {
  const [year, month] = day.split('-').map(Number);
  return Array.from({ length: 12 }, (_, index) => {
    const value = new Date(Date.UTC(year, month - 12 + index, 1));
    return value.toISOString().slice(0, 7);
  });
}

function Tile({ count, label, Icon, tone, t, onDetails }) {
  return <section className={`kpi kpi-${tone}`} aria-label={label}>
    <div className="kpi-body">
      <Icon className="kpi-icon" aria-hidden="true" />
      <div className="kpi-value">
        <strong>{count}</strong>
        <span>{label}</span>
      </div>
    </div>
    <button type="button" className="kpi-footer" onClick={onDetails}>
      <span>{t('details')}</span><FaArrowCircleRight aria-hidden="true" />
    </button>
  </section>;
}

function Chart({ title, children }) {
  return <figure className="chart">
    <figcaption>{title}</figcaption>
    <div className="chart-frame"><ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer></div>
  </figure>;
}

export default function Dashboard({ office, token, language, onOpen, children }) {
  const t = key => translate(language, key);
  const [result, setResult] = useState(null);
  const day = today();

  useEffect(() => {
    let ignore = false;
    const controller = new AbortController();
    fetch(`/api/v1/operations/${encodeURIComponent(office)}/dashboard?day=${day}`, {
      headers: { Authorization: `Bearer ${token}` }, signal: controller.signal,
    }).then(async response => {
      const next = response.ok ? { data: await response.json() }
        : { error: response.status === 403 ? 'dashboard_denied' : 'unavailable' };
      if (!ignore) setResult(next);
    }).catch(() => {
      if (!ignore) setResult({ error: 'unavailable' });
    });
    return () => { ignore = true; controller.abort(); };
  }, [office, token, day]);

  const locale = language === 'bn' ? 'bn-BD' : 'en-IN';
  const money = value => `৳${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(value)}`;
  const compact = value => `৳${new Intl.NumberFormat(locale, { notation: 'compact', maximumFractionDigits: 1 }).format(value)}`;

  if (!result) return <DashboardSkeleton label={t('loading_data')} />;
  if (result.error) return <>
    <p role="alert" className="notice">{t(result.error)}</p>
    {children}
  </>;

  const { data } = result;
  const months = lastMonths(data.day);
  const products = [...new Set(data.disbursed.map(row => row.product_code))];
  const disbursed = months.map(month => Object.fromEntries([['month', month], ...products.map(code => [code,
    Number(data.disbursed.find(row => row.month === month && row.product_code === code)?.principal ?? 0)])]));
  const flows = months.map((month, index) => {
    const paid = data.collected.find(row => row.month === month);
    return {
      month,
      disbursed: products.reduce((sum, code) => sum + disbursed[index][code], 0),
      collected: paid ? Number(paid.principal) + Number(paid.interest) : 0,
      principal: paid ? Number(paid.principal) : 0,
      interest: paid ? Number(paid.interest) : 0,
    };
  });
  const outstanding = data.outstanding.map(row => ({ name: row.product_code, value: Number(row.outstanding) }));
  const tooltip = { formatter: value => money(value), contentStyle: { borderRadius: 4, fontSize: 13 } };

  return <>
    <div className="kpi-row">
      {tiles.map(([key, label, Icon, tone]) => <Tile key={key} count={new Intl.NumberFormat(locale).format(data.counts[key])}
        label={t(label)} Icon={Icon} tone={tone} t={t} onDetails={() => onOpen('lending')} />)}
    </div>
    <h2 className="band"><FaUniversity aria-hidden="true" /> {t('branch_dashboard')}</h2>
    <p className="demo-note">{t('dashboard_note').replace('{day}', data.day)}</p>
    <div className="chart-grid">
      <Chart title={t('disbursed_by_product')}>
        <BarChart data={disbursed} margin={{ top: 10, right: 10, left: 10, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="#ddd" />
          <XAxis dataKey="month" tick={axis} tickLine={false} axisLine={{ stroke: '#aaa' }} />
          <YAxis tickFormatter={compact} tick={axis} tickLine={false} axisLine={false} width={72} />
          <Tooltip {...tooltip} />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          {products.map((code, index) => <Bar key={code} dataKey={code} stackId="product"
            fill={productColors[index % productColors.length]} isAnimationActive={false} />)}
        </BarChart>
      </Chart>
      <Chart title={t('disbursed_vs_collected')}>
        <AreaChart data={flows} margin={{ top: 10, right: 10, left: 10, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="#ddd" />
          <XAxis dataKey="month" tick={axis} tickLine={false} axisLine={{ stroke: '#aaa' }} />
          <YAxis tickFormatter={compact} tick={axis} tickLine={false} axisLine={false} width={72} />
          <Tooltip {...tooltip} />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          <Area type="monotone" dataKey="disbursed" name={t('disbursed')} stroke="#cb5d0e" strokeWidth={3}
            fill="#eebd8c" fillOpacity={1} dot={{ r: 4, fill: '#cb5d0e' }} isAnimationActive={false} />
          <Area type="monotone" dataKey="collected" name={t('collected')} stroke="#11968e" strokeWidth={3}
            fill="transparent" dot={{ r: 4, fill: '#11968e' }} isAnimationActive={false} />
        </AreaChart>
      </Chart>
      <Chart title={t('outstanding_by_product')}>
        {outstanding.length ? <PieChart>
          <Tooltip {...tooltip} />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          <Pie data={outstanding} dataKey="value" nameKey="name" innerRadius="58%" outerRadius="85%"
            stroke="#fff" strokeWidth={3} isAnimationActive={false}>
            {outstanding.map((row, index) => <Cell key={row.name} fill={donutColors[index % donutColors.length]} />)}
          </Pie>
        </PieChart> : <p className="chart-empty">{t('empty')}</p>}
      </Chart>
      <Chart title={t('total_collections')}>
        <LineChart data={flows} margin={{ top: 10, right: 10, left: 10, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="#ddd" />
          <XAxis dataKey="month" tick={axis} tickLine={false} axisLine={{ stroke: '#aaa' }} />
          <YAxis tickFormatter={compact} tick={axis} tickLine={false} axisLine={false} width={72} />
          <Tooltip {...tooltip} />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          <Line type="monotone" dataKey="principal" name={t('principal')} stroke="#3c8dbc" strokeWidth={3}
            dot={{ r: 4, fill: '#3c8dbc' }} isAnimationActive={false} />
          <Line type="monotone" dataKey="interest" name={t('interest')} stroke="#7a92a3" strokeWidth={3}
            dot={{ r: 4, fill: '#7a92a3' }} isAnimationActive={false} />
        </LineChart>
      </Chart>
    </div>
    {children}
  </>;
}
