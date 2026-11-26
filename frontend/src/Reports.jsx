import { useRef, useState } from 'react';
import { translate } from './operationCatalog.js';

export default function Reports({ names, office, token, language }) {
  const [selection, setName] = useState("");
  const name = names.includes(selection) ? selection : names[0];
  const [day, setDay] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const running = useRef(false);
  const t = key => translate(language, key);

  async function load(format) {
    if (running.current) return;
    running.current = true;
    setPending(true);
    setError(false);
    try {
      const query = new URLSearchParams({ day, language, output: format });
      const response = await fetch(`/api/v1/operations/${encodeURIComponent(office)}/reports/${name}?${query}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error();
      if (format === 'json') {
        setResult({ output: await response.json(), day, name, language });
      } else {
        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement('a');
        link.href = url;
        link.download = `${name}-${day}.csv`;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
    } catch {
      setError(true);
    } finally {
      running.current = false;
      setPending(false);
    }
  }
  const report = result?.name === name && result.day === day && result.language === language
    ? result.output : null;

  return <section className="report-workspace">
    <form onSubmit={event => { event.preventDefault(); load('json'); }}>
      <div className="ledger-controls">
        <label>{t('reports')}<select value={name} disabled={pending} onChange={event => setName(event.target.value)}>
          {names.map(item => <option key={item} value={item}>{t(item)}</option>)}
        </select></label>
        <label>{t('day')}<input type="date" required value={day} disabled={pending} onChange={event => setDay(event.target.value)} /></label>
        <button type="submit" disabled={pending}>{t('viewReport')}</button>
        <button type="button" disabled={!day || pending} onClick={() => load('csv')}>{t('download')}</button>
        <button type="button" disabled={!report} onClick={() => window.print()}>{t('printReport')}</button>
      </div>
    </form>
    {error && <p role="alert">{t('unavailable')}</p>}
    {report && <article className="print-report">
      <h2>{report.title}</h2>
      <p>{report.office} / {report.day}</p>
      {report.notice && <p className="role">{report.notice}</p>}
      {report.rows.length ? <div className="table-scroll"><table aria-label={report.title}>
        <thead><tr>{report.columns.map(column => <th scope="col" key={column}>{column}</th>)}</tr></thead>
        <tbody>{report.rows.map((row, line) => <tr key={JSON.stringify(row) + line}>
          {row.map((value, index) => <td key={report.columns[index]}>{value}</td>)}
        </tr>)}</tbody>
      </table></div> : <p>{t('empty')}</p>}
    </article>}
  </section>;
}
