import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import {
  FaBolt, FaCheckCircle, FaExchangeAlt, FaFileImport, FaHandHoldingUsd, FaLock, FaMoneyBillWave,
  FaPlusCircle, FaSave, FaSpinner, FaTimesCircle, FaUndo, FaUserPlus,
  FaAngleLeft, FaBuilding, FaCogs, FaCubes, FaDollarSign, FaEdit, FaPaperPlane, FaPiggyBank,
  FaSearch, FaShieldAlt, FaSitemap, FaTable, FaTachometerAlt, FaUsers,
} from 'react-icons/fa';
import { DashboardSkeleton, InlineSkeleton, SectionSkeleton } from './Loading.jsx';
import Reports from './Reports.jsx';
import { fields, sections, tables, translate } from './operationCatalog.js';

const dates = new Set(['business_date', 'day', 'joined_on', 'issued_on']);
const money = new Set(['amount', 'principal', 'rate', 'received', 'premium',
  'benefit_limit', 'cost', 'proceeds', 'gross', 'deductions', 'target']);
const integers = new Set(['installments', 'term_months', 'useful_months']);
const selectors = {
  savings_id: ['savings_accounts', row => `${row.member_name} · ${row.product_code}`],
  policy_id: ['insurance_policies', row => `${row.member_name} · ${row.product_code}`],
  claim_id: ['insurance_claims', row => `${row.member_name} · ${row.claim_date} · ${row.amount}`],
  asset_id: ['assets', row => `${row.code} · ${row.name}`],
  payroll_id: ['payroll_runs', row => `${row.display_name} · ${row.month}`],
  target_id: ['officer_targets', row => `${row.display_name} · ${row.month}`],
};
const weekdays = [
  ['Monday', 'সোমবার'], ['Tuesday', 'মঙ্গলবার'], ['Wednesday', 'বুধবার'],
  ['Thursday', 'বৃহস্পতিবার'], ['Friday', 'শুক্রবার'], ['Saturday', 'শনিবার'],
  ['Sunday', 'রবিবার'],
];

async function request(path, token, config = {}) {
  const response = await fetch(`/api/v1/${path}`, {
    ...config, headers: { Authorization: `Bearer ${token}`, ...config.headers },
  });
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'failed');
  return body;
}

function choices(field, data, action, language) {
  const codes = rows => rows?.map(row => [row.code, `${row.code} · ${row.name}`]) ?? [];
  if (selectors[field]) {
    const [key, label] = selectors[field];
    return data[key]?.map(row => [row.id, `${label(row)} · ${row.id.slice(0, 8)}`]) ?? [];
  }
  const translated = values => values.map(value => [value, translate(language, value)]);
  switch (field) {
    case 'meeting_day': return weekdays.map((day, index) => [index + 1, day[language === 'bn' ? 1 : 0]]);
    case 'kind': return translated(action === 'create-savings-product'
      ? ['ordinary', 'special'] : ['asset', 'liability', 'equity', 'income', 'expense']);
    case 'staff_id': return data.branch_staff?.map(row => [row.user_id, row.display_name]) ?? [];
    case 'role': return translated(['credit_officer', 'supervisor', 'cashier', 'accountant', 'specialist']);
    case 'active': return [['true', translate(language, 'active')], ['false', translate(language, 'inactive')]];
    case 'outcome': return translated(['confirmed', 'declined']);
    case 'direction': return translated(['increase', 'decrease']);
    case 'category': return [['loan', translate(language, 'loan')], ['savings', translate(language, 'savings_accounts')]];
    case 'employee_id': return data.employees?.map(row => [row.user_id, row.display_name]) ?? [];
    case 'destination': return data.destination_branches?.map(row => [row.code, row[`name_${language}`]]) ?? [];
    case 'group_id': return data.groups.filter(row => row.active || action === 'record-handover').map(row => [row.id, row.name]);
    case 'destination_group': return data.destination_groups?.map(row => [row.id, `${row.office_code} · ${row.name}`]) ?? [];
    case 'officer_id': return data.officers.map(row => [row.user_id, row.display_name]);
    case 'member_id': return data.members.map(row => [row.id, row.name]);
    case 'project_code':
    case 'consolidated_code': return codes(data.projects);
    case 'product_code': return codes(action === 'open-savings' ? data.savings_products
      : action === 'open-policy' ? data.insurance_products : data.products);
    case 'account_code': return codes(data.accounts);
    case 'loan_id': return data.loans?.map(row => [row.id, `${row.member_name} · ${row.product_code} · ${row.status} · ${row.id.slice(0, 8)}`]) ?? [];
    case 'voucher_id': return (action === 'correct-loan' ? data.loan_vouchers : data.vouchers)
      ?.map(row => [row.id, `${row.business_date} · ${row.source} · ${row.memo} · ${row.id.slice(0, 8)}`]) ?? [];
    default: return null;
  }
}

function Select({ name, options, ...props }) {
  return <select name={name} required {...props}>
    <option value="">—</option>
    {options.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
  </select>;
}

function CommandForm({ action, office, data, token, language, onSaved }) {
  const t = key => translate(language, key);
  const [lines, setLines] = useState([0, 1]);
  const nextLine = useRef(2);
  const retry = useRef(null);
  const [state, setState] = useState({ pending: false });

  async function submit(event) {
    event.preventDefault();
    if (state.pending) return;
    const form = new FormData(event.currentTarget);
    const payload = { office };
    for (const field of fields[action]) {
      if (field === 'lines') {
        payload.lines = lines.map(id => Object.fromEntries(['account_code', 'debit', 'credit']
          .map(key => [key, form.get(`${id}-${key}`)])));
      } else if (field !== 'destination_group' && (field !== 'nominee' || form.get(field))) {
        payload[field] = form.get(field);
      }
    }
    if (action === 'transfer-member') {
      const group = data.destination_groups.find(item => item.id === form.get('destination_group'));
      if (!group) {
        setState({ pending: false, error: 'unavailable' });
        return;
      }
      payload.group_id = group.id;
      payload.destination = group.office_code;
    }
    const body = JSON.stringify(payload);
    if (retry.current?.body !== body) retry.current = { body, key: crypto.randomUUID() };
    setState({ pending: true });
    try {
      await request(`commands/${action}`, token, {
        method: 'POST', body,
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': retry.current.key },
      });
      retry.current = null;
      setState({ pending: false, saved: true });
      onSaved();
    } catch (error) {
      setState({ pending: false, error: error.message });
    }
  }

  return <form onSubmit={submit} className="command-form">
    <fieldset disabled={state.pending}>
      {fields[action].map(field => {
        if (field === 'lines') return <div key={field} className="journal-lines">
          {lines.map(id => <div className="journal-line" key={id}>
            <label>{t('account_code')}<Select name={`${id}-account_code`} options={choices('account_code', data, action, language)} /></label>
            {['debit', 'credit'].map(side => <label key={side}>{t(side)}
              <input name={`${id}-${side}`} type="number" min="0" step=".01" defaultValue="0" required />
            </label>)}
            {lines.length > 2 && <button type="button" onClick={() => setLines(lines.filter(line => line !== id))}>{t('removeLine')}</button>}
          </div>)}
          {lines.length < 100 && <button type="button" onClick={() => setLines([...lines, nextLine.current++])}>{t('addLine')}</button>}
        </div>;
        if (field === 'content') return <label key={field}>{t(field)}
          <small>{t(action === 'import-members' ? 'memberCsv' : 'handheldCsv')}</small>
          <textarea name="content" rows={7} maxLength={120000} required />
        </label>;
        const options = choices(field, data, action, language);
        return <label key={field}>{t(field)}
          {options ? <Select name={field} options={options} />
            : <input name={field} type={dates.has(field) ? 'date' : money.has(field) || integers.has(field) ? 'number' : 'text'}
              min={money.has(field) && field !== 'received' ? 0 : undefined} step={money.has(field) ? '.01' : undefined} required={!['phone', 'nominee'].includes(field)} />}
        </label>;
      })}
      <button type="submit" className="submit-button">
        {state.pending ? <FaSpinner className="spin" aria-hidden="true" /> : <FaSave aria-hidden="true" />} {t('submit')}
      </button>
    </fieldset>
    {state.saved && <p role="status">{t('saved')}</p>}
    {state.error && <p role="alert">{t('failed')} <small>{t(state.error)}</small></p>}
  </form>;
}

function Records({ title, columns, rows, t, onDetail, display }) {
  return <section>
    <h3>{t(title)}</h3>
    {rows.length ? <div className="table-scroll"><table aria-label={t(title)}>
      <thead><tr>{columns.map(key => <th key={key} scope="col">{t(key)}</th>)}{onDetail && <th scope="col">{t('details')}</th>}</tr></thead>
      <tbody>{rows.map(row => <tr key={row.id ?? row.code ?? row.number ?? row.month ?? row.day ?? row.position ?? row.voucher_id ?? row.business_date ?? row.row_number ?? row.user_id}>
        {columns.map(key => <td key={key}>{display?.(key, row[key]) ?? (row[key] == null ? '—' : String(row[key]))}</td>)}
        {onDetail && <td><button type="button" onClick={() => onDetail(row.id)}>{t('details')}</button></td>}
      </tr>)}</tbody>
    </table></div> : <p>{t('empty')}</p>}
  </section>;
}

function Detail({ detail, t, language }) {
  if (!detail) return null;
  if (detail.loading) return <InlineSkeleton label={t('loading_data')} />;
  if (detail.error) return <p role="alert">{t('unavailable')}</p>;
  if (detail.entries) return <>
    <Records title="trial_balance" rows={detail.trial_balance} columns={['code', 'name', 'debit', 'credit']} t={t} />
    <Records title="entries" rows={detail.entries.map(({ id, position, ...row }) => ({ ...row, id: `${id}-${position}` }))}
      columns={['business_date', 'account_code', 'memo', 'debit', 'credit']} t={t} />
  </>;
  if (detail.savings_statement) return <Records title="savings_statement" rows={detail.savings_statement}
    columns={['business_date', 'source', 'memo', 'amount']} t={t} />;
  if (detail.collection_sheet) return <>
    <Records title="collection_sheet" rows={detail.collection_sheet.map(row => ({
      ...row, id: `${row.group_id}/${row.category}`, reconciled: t(row.reconciled ? 'reconciled' : 'unreconciled'),
    }))} columns={['name', 'category', 'expected', 'received', 'reconciled', 'version']} t={t} />
    <Records title="handover_history" rows={detail.handover_history}
      columns={['name', 'display_name', 'category', 'version', 'expected', 'received', 'reason']} t={t} />
  </>;
  if (detail.branches) return <>
    <Records title="branches" rows={detail.branches.map(row => ({
      ...row, name: row[`name_${language}`], status: t(row.status),
    }))} columns={['code', 'name', 'status']} t={t} />
    <Records title="snapshots" rows={detail.snapshots.map(row => ({
      ...row, id: `${row.office_code}/${row.project_code}/${row.account_code}`,
    }))} columns={['office_code', 'project_code', 'account_code', 'debit', 'credit']} t={t} />
    <Records title="consolidated" rows={detail.consolidated.map(row => ({
      ...row, id: `${row.project_code}/${row.account_code}`,
    }))} columns={['project_code', 'account_code', 'debit', 'credit']} t={t} />
  </>;
  if (detail.import_rows) return <Records title="import_rows" rows={detail.import_rows}
    columns={['row_number', 'status', 'reason']} t={t}
    display={(key, value) => key === 'status' ? t(value) : undefined} />;
  if (detail.lines) return <Records title="vouchers" rows={detail.lines} columns={['account_code', 'debit', 'credit']} t={t} />;
  return <>
    {detail.balance && <Records title="balance" rows={[{ ...detail.balance, id: detail.loan.id }]} columns={['principal', 'interest']} t={t} />}
    <Records title="schedule" rows={detail.schedule} columns={['number', 'due_date', 'principal', 'interest']} t={t} />
    <Records title="history" rows={detail.history} columns={['business_date', 'source', 'principal', 'interest']} t={t} />
  </>;
}

function OfficeOperations({ office, section, token, language }) {
  const t = key => translate(language, key);
  const [load, setLoad] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [action, setAction] = useState('');
  const [detail, setDetail] = useState(null);
  const [through, setThrough] = useState('');
  const detailVersion = useRef(0);
  const path = `operations/${encodeURIComponent(office)}`;

  useEffect(() => {
    let ignore = false;
    const controller = new AbortController();
    request(path, token, { signal: controller.signal }).then(data => {
      if (!ignore) setLoad({ data });
    }).catch(() => {
      if (!ignore) setLoad({ error: true });
    });
    return () => { ignore = true; controller.abort(); };
  }, [path, token, attempt]);

  async function show(suffix) {
    const version = ++detailVersion.current;
    setDetail({ loading: true });
    try {
      const value = await request(`${path}/${suffix}`, token);
      if (version === detailVersion.current) setDetail(value);
    } catch {
      if (version === detailVersion.current) setDetail({ error: true });
    }
  }

  if (!load) return <SectionSkeleton label={t('loading_data')} />;
  if (load.error) return <p role="alert">{t('unavailable')}</p>;
  const { data } = load;
  const allowed = new Set(data.commands);
  const actions = sections[section].filter(name => allowed.has(name));
  const groupNames = new Map(data.groups.map(group => [group.id, group.name]));
  const officerNames = new Map(data.officers.map(officer => [officer.user_id, officer.display_name]));
  const display = (key, value) => {
    if (key === 'group_id') return groupNames.get(value);
    if (key === 'officer_id') return officerNames.get(value);
    if (key === 'meeting_day') return weekdays[value - 1]?.[language === 'bn' ? 1 : 0];
    if (['active', 'previous_active', 'new_active'].includes(key)) return t(value ? 'active' : 'inactive');
    if (['kind', 'status', 'source', 'role', 'previous_role', 'new_role', 'channel'].includes(key) && value) return t(value);
    return undefined;
  };

  if (section === 'reports') return data.report_names
    ? <Reports names={data.report_names} office={office} token={token} language={language} />
    : <p>{t('empty')}</p>;
  return <>
    {section === 'integrations' && data.simulation_enabled && <p className="role">{t('simulation')}</p>}
    {['lending', 'savings', 'insurance', 'fixed_assets', 'payroll'].includes(section)
      && <p className="role">{t('operational_demo')}</p>}
    {actions.length > 0 && <section className="quick-actions" aria-labelledby="quick-actions-title">
      <h2 id="quick-actions-title" className="panel-heading"><FaBolt aria-hidden="true" /> {t('quick_actions')}</h2>
      <p className="quick-actions-hint">{t(action ? 'action_selected' : 'action_hint')}</p>
      <div className="action-grid">
        {actions.map(name => {
          const [Icon, tone] = actionStyle(name);
          return <button type="button" key={name} className={`action-button action-${tone}`}
            aria-pressed={action === name} aria-controls="action-form"
            onClick={() => {
              setAction(action === name ? '' : name);
              requestAnimationFrame(() => document.getElementById('action-form')
                ?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }));
            }}>
            <Icon className="action-icon" aria-hidden="true" /><span>{t(name)}</span>
          </button>;
        })}
      </div>
      {actions.includes(action) && <div id="action-form" className={`action-form action-${actionStyle(action)[1]}`}>
        <h3>{t(action)}</h3>
        <CommandForm key={action} action={action} office={office} data={data}
          token={token} language={language} onSaved={() => {
            detailVersion.current++;
            setDetail(null);
            setAttempt(attempt + 1);
          }} />
      </div>}
    </section>}
    {Object.entries(tables[section]).filter(([key]) => data[key]).map(([key, columns]) =>
      <Records key={key} title={key} columns={columns} rows={data[key]} t={t} display={display}
        onDetail={key === 'savings_accounts' ? id => show(`savings/${id}`)
          : ['vouchers', 'loans', 'imports'].includes(key) ? id => show(`${key}/${id}`) : undefined} />)}
    {section === 'accounting' && data.accounts && <div className="ledger-controls">
      <label>{t('through')}<input type="date" value={through} onChange={event => setThrough(event.target.value)} /></label>
      <button type="button" onClick={() => show(through ? `ledger?through=${through}` : 'ledger')}>{t('ledger')}</button>
    </div>}
    {((section === 'savings' && data.savings_accounts) || (section === 'consolidation' && data.periods))
      && <div className="ledger-controls">
        <label>{t(section === 'savings' ? 'day' : 'month')}
          <input type={section === 'savings' ? 'date' : 'month'} value={through}
            onChange={event => setThrough(event.target.value)} />
        </label>
        <button type="button" disabled={!through} onClick={() => show(section === 'savings'
          ? `collection-sheet?day=${through}` : `consolidation?day=${through}-01`)}>
          {t(section === 'savings' ? 'collection_sheet' : 'consolidated')}
        </button>
      </div>}
    {section === 'integrations' && data.simulation_enabled && actions.includes('import-members')
      && <Records title="groups" rows={data.groups} columns={['name', 'id']} t={t} />}
    {section === 'integrations' && data.simulation_enabled && actions.includes('import-handheld')
      && <Records title="loans" rows={data.loans ?? []} columns={['member_name', 'id', 'status']} t={t} display={display} />}
    <Detail detail={detail} t={t} language={language} />
  </>;
}

function actionStyle(name) {
  if (/^(reject|deactivate|write-off|waive|dispose)/.test(name)) return [FaTimesCircle, 'danger'];
  if (/^(approve|post|review|receive|confirm)/.test(name)) return [FaCheckCircle, 'success'];
  if (/^(disburse|pay|withdraw|refund)/.test(name)) return [FaMoneyBillWave, 'warning'];
  if (/^(repay|deposit|collect|credit|record)/.test(name)) return [FaHandHoldingUsd, 'success'];
  if (/^(reverse|correct|adjust)/.test(name)) return [FaUndo, 'danger'];
  if (/^(transfer|map|change|assign|submit)/.test(name)) return [FaExchangeAlt, 'info'];
  if (/^(close)/.test(name)) return [FaLock, 'dark'];
  if (/^(import|simulate)/.test(name)) return [FaFileImport, 'info'];
  if (/^(enroll|readmit)/.test(name)) return [FaUserPlus, 'primary'];
  return [FaPlusCircle, 'primary'];
}

const Dashboard = lazy(() => import('./Dashboard.jsx'));

const icons = {
  dashboard: FaTachometerAlt, field: FaUsers, lending: FaTable, accounting: FaCubes,
  savings: FaPiggyBank, consolidation: FaSitemap, insurance: FaShieldAlt, fixed_assets: FaBuilding,
  payroll: FaDollarSign, reports: FaEdit, integrations: FaPaperPlane, administration: FaCogs,
};

export default function Operations({ workspace, token, language, children }) {
  const t = key => translate(language, key);
  const branches = workspace.offices.filter(office => office.kind === 'branch');
  const [selectedOffice, setOffice] = useState('');
  const office = branches.some(branch => branch.code === selectedOffice) ? selectedOffice : branches[0]?.code;
  const [section, setSection] = useState('dashboard');
  const [query, setQuery] = useState('');
  const items = ['dashboard', ...Object.keys(sections)
    .filter(key => key !== 'administration' || workspace.role === 'administrator')];
  const needle = query.trim().toLocaleLowerCase();
  const visible = items.filter(key => !needle || t(key).toLocaleLowerCase().includes(needle));

  return <div className="shell">
    <aside className="sidebar">
      <form role="search" className="sidebar-search" onSubmit={event => {
        event.preventDefault();
        if (visible[0]) setSection(visible[0]);
      }}>
        <input type="search" aria-label={t('search_menu')} placeholder={t('search')} value={query}
          onChange={event => setQuery(event.target.value)} />
        <button type="submit" aria-label={t('search_menu')}><FaSearch aria-hidden="true" /></button>
      </form>
      <nav aria-label="Operations">
        <ul>{visible.map(key => {
          const Icon = icons[key] ?? FaTable;
          return <li key={key}>
            <button type="button" aria-current={section === key ? 'page' : undefined} onClick={() => setSection(key)}>
              <Icon className="nav-icon" aria-hidden="true" /><span>{t(key)}</span>
              {key !== 'dashboard' && <FaAngleLeft className="nav-chevron" aria-hidden="true" />}
            </button>
          </li>;
        })}</ul>
      </nav>
    </aside>
    <div className="content">
      <div className="page-header">
        <h1>{t(section)}</h1>
        {office && <label className="branch-select">{t('branch')}<Select name="branch" value={office}
          options={branches.map(branch => [branch.code, branch[`name_${language}`]])}
          onChange={event => setOffice(event.target.value)} /></label>}
      </div>
      {!office ? children
        : section === 'dashboard'
          ? <Suspense fallback={<DashboardSkeleton label={t('loading_data')} />}>
            <Dashboard key={office} office={office} token={token} language={language} onOpen={setSection}>{children}</Dashboard>
          </Suspense>
          : <section className="operations">
            <OfficeOperations key={`${office}/${section}`} office={office} section={section} token={token} language={language} />
          </section>}
    </div>
  </div>;
}
