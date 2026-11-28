import { createClient } from '@supabase/supabase-js';
import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { FaGlobe, FaSignOutAlt, FaUser } from 'react-icons/fa';
import { messages } from './messages';
import { WorkspaceSkeleton } from './Loading.jsx';
import Operations from './Operations.jsx';
import './style.css';

const { VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY } = import.meta.env;
const auth = VITE_SUPABASE_URL && VITE_SUPABASE_PUBLISHABLE_KEY
  ? createClient(VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY).auth
  : null;

function SignIn({ copy }) {
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setPending(true);
    setFailed(false);
    try {
      const { error } = await auth.signInWithPassword({
        email: data.get('email'), password: data.get('password'),
      });
      setFailed(Boolean(error));
    } catch {
      setFailed(true);
    } finally {
      setPending(false);
    }
  }
  return (
    <section className="sign-in">
      <h1>{copy.signIn}</h1>
      <form onSubmit={submit}>
        <label>{copy.email}<input name="email" type="email" autoComplete="username" required /></label>
        <label>{copy.password}<input name="password" type="password" autoComplete="current-password" required /></label>
        {failed && <p role="alert">{copy.invalid}</p>}
        <button type="submit" disabled={pending}>{pending ? copy.loading : copy.submit}</button>
      </form>
    </section>
  );
}

function Workspace({ token, copy, language }) {
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let ignore = false;
    async function load() {
      try {
        const response = await fetch('/api/v1/workspace', {
          headers: { Authorization: `Bearer ${token}` }, signal: controller.signal,
        });
        const next = response.ok
          ? { workspace: await response.json() }
          : { error: response.status === 403 ? 'denied' : 'unavailable' };
        if (!ignore) setResult(next);
      } catch {
        if (!ignore) setResult({ error: 'unavailable' });
      }
    }
    load();
    return () => {
      ignore = true;
      controller.abort();
    };
  }, [token, attempt]);

  if (!result) return <WorkspaceSkeleton label={copy.loading} />;
  if (result.error) return (
    <>
      <p role="alert">{copy[result.error]}</p>
      <button type="button" onClick={() => { setResult(null); setAttempt(attempt + 1); }}>{copy.retry}</button>
    </>
  );
  const { workspace } = result;
  return (
    <Operations workspace={workspace} token={token} language={language}>
      <section className="offices panel">
        <h2 className="panel-heading">{workspace.display_name} · {copy[workspace.role]}</h2>
        <div className="table-scroll"><table aria-label={copy.offices}>
          <caption>{copy.offices}</caption>
          <thead><tr><th scope="col">{copy.office}</th><th scope="col">{copy.code}</th><th scope="col">{copy.type}</th></tr></thead>
          <tbody>
            {workspace.offices.map(office => (
              <tr key={office.code}>
                <th scope="row">{office[`name_${language}`]}
                  {office.code === workspace.office_code && <small>{copy.assigned}</small>}
                </th>
                <td>{office.code}</td><td>{copy[office.kind]}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      </section>
    </Operations>
  );
}

function App() {
  const [language, setLanguage] = useState(() => localStorage.getItem('mf-orm-language') === 'bn' ? 'bn' : 'en');
  const [session, setSession] = useState(undefined);
  const [signOutFailed, setSignOutFailed] = useState(false);
  const copy = messages[language];

  useEffect(() => {
    if (!auth) return;
    const { data } = auth.onAuthStateChange((_event, nextSession) => setSession(nextSession));
    return () => data.subscription.unsubscribe();
  }, []);
  useEffect(() => {
    document.documentElement.lang = language;
    localStorage.setItem('mf-orm-language', language);
  }, [language]);

  async function signOut() {
    setSignOutFailed(false);
    try {
      const { error } = await auth.signOut({ scope: 'local' });
      setSignOutFailed(Boolean(error));
    } catch {
      setSignOutFailed(true);
    }
  }

  return (
    <>
      <header className="topbar">
        <strong className="brand">MF-ORM <span>Microfinance</span></strong>
        <div className="controls">
          <label className="topbar-language"><FaGlobe aria-hidden="true" />
            <select aria-label={copy.language} value={language} onChange={event => setLanguage(event.target.value)}>
              <option value="en" lang="en">English</option><option value="bn" lang="bn">বাংলা</option>
            </select>
          </label>
          {session && <span className="topbar-user"><FaUser aria-hidden="true" /> {session.user.email}</span>}
          {session && <button type="button" className="topbar-action" onClick={signOut}>
            <FaSignOutAlt aria-hidden="true" /> {copy.signOut}</button>}
        </div>
      </header>
      <main className={auth && session !== null ? 'app' : 'page'}>
        {signOutFailed && session && <p role="alert">{copy.signOutError}</p>}
        {!auth ? <p role="alert">{copy.setup}</p>
          : session === undefined ? <WorkspaceSkeleton label={copy.loading} />
            : session ? <Workspace key={session.user.id} token={session.access_token} copy={copy} language={language} />
              : <SignIn copy={copy} />}
      </main>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);
