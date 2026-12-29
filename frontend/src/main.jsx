import { demoData, appendDemo, initialDemoEntries } from './demo.js';
import { languages } from './languages.js';
import { uiText } from './i18n.js';
import React, { useState, useEffect, useCallback } from 'react';
import { createRoot } from 'react-dom/client';
import { format, labels, today } from './ledger.js';
import { api } from './api.js';
import Capture from './Capture.jsx';
import Insights from './Insights.jsx';
import Guide, { Welcome } from './Guide.jsx';
import './style.css';

const STATIC = import.meta.env.VITE_STATIC_DEMO === '1';
const SESSION_KEY = 'paisamitra_session';
const sections = [
  ['overview', 'overview', '⌂'],
  ['capture', 'capture', '＋'],
  ['history', 'history', '≡'],
  ['parties', 'parties', '↔'],
  ['insights', 'insights', '✳'],
  ['profile', 'profile', '◉'],
];

function readSavedSession() {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function SignIn({ onLogin, onDemo, uiLang, onToggleUiLang }) {
  const t = uiText(uiLang);
  const [register, setRegister] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [business, setBusiness] = useState('');
  const [language, setLanguage] = useState('te-IN');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const result = await api(register ? '/register' : '/login', {
        method: 'POST',
        body: { username, password, ...(register ? { business, language } : {}) },
      });
      onLogin(result);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="welcome">
      <div className="welcome-art">
        <div className="brand-bar">
          <div className="brand">
            <span className="brand-mark">P</span>Paisa<span>Mitra</span>
          </div>
          <button type="button" className="small-button lang-pill" onClick={onToggleUiLang}>
            {uiLang === 'te-IN' ? 'English UI' : 'తెలుగు UI'}
          </button>
        </div>
        <div className="art-orb">
          <i />
          <i />
          <i />
          <span>₹</span>
        </div>
        <div>
          <p className="eyebrow">{t.appTagline}</p>
          <h1>
            {t.heroLine1}
            <br />
            {t.heroLine2}
            <br />
            {t.heroLine3}
          </h1>
          <p>{t.heroDesc}</p>
        </div>
      </div>
      <section className="welcome-form">
        <div className="eyebrow">YOUR PRIVATE WORKSPACE</div>
        <h2>{register ? 'Create your business' : 'Welcome back'}</h2>
        <p>{register ? 'Create a local test account with synthetic data.' : 'Sign in to your local ledger.'}</p>
        {!STATIC && (
          <form onSubmit={save}>
            {register && (
              <>
                <label>
                  Business name
                  <input required maxLength={120} value={business} onChange={e => setBusiness(e.target.value)} />
                </label>
                <label>
                  Preferred language
                  <select value={language} onChange={e => setLanguage(e.target.value)}>
                    {languages.map(([code, label]) => (
                      <option key={code} value={code}>
                        {label}
                      </option>
                    ))}
                  </select>
                </label>
              </>
            )}
            <label>
              Username
              <input required autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} />
            </label>
            <label>
              Password
              <input
                required
                type="password"
                minLength={register ? 10 : 1}
                autoComplete={register ? 'new-password' : 'current-password'}
                value={password}
                onChange={e => setPassword(e.target.value)}
              />
            </label>
            <button className="primary" disabled={busy}>
              {busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}
            </button>
            <button type="button" className="text-button" onClick={() => setRegister(!register)}>
              {register ? 'Already registered? Sign in' : 'New business? Create an account'}
            </button>
          </form>
        )}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button className="secondary" onClick={onDemo}>
          Explore sample workspace
        </button>
        <small>Local prototype. Sample records are illustrative; do not enter real business information.</small>
      </section>
    </div>
  );
}

function Row({ e, onReverse, canReverse }) {
  return (
    <div className="activity-row">
      <span className={'activity-icon ' + (e.reverse_of ? 'reverse' : '')}>
        {e.reverse_of ? '↶' : e.kind.includes('sale') ? '↗' : e.kind.includes('payment') ? '↔' : '↘'}
      </span>
      <div>
        <strong>
          {e.kind.replaceAll('_', ' ')}
          {e.reverse_of ? ' · reversal' : ''}
        </strong>
        <small>{[e.party, e.note].filter(Boolean).join(' · ') || e.date}</small>
      </div>
      <div className="activity-amount">
        <strong>{format(e.amount_paise)}</strong>
        <small>{e.date}</small>
      </div>
      {canReverse && (
        <button className="small-button" onClick={() => onReverse(e)}>
          Reverse
        </button>
      )}
    </div>
  );
}

function Overview({ data, go, uiLang }) {
  const t = uiText(uiLang);
  const maxCash = Math.max(1, ...data.series.map(e => Math.abs(e.cash_change_paise)));
  const maxFlow = Math.max(1, ...data.series.map(e => Math.max(e.sales_paise || 0, e.expenses_paise || 0)));
  const surplus = data.operating_surplus_paise ?? data.totals.sales_paise - data.totals.expenses_paise;
  const weekly = data.weekly;

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">{t.businessOverview}</p>
          <h1>{t.moneyInFocus}</h1>
          <p>{data.entry_count} ledger entries · All-time totals</p>
        </div>
        <button className="primary" onClick={() => go('capture')}>
          {t.recordTx}
        </button>
      </div>

      <section className="money-hero">
        <div>
          <p>{t.netCashMovement}</p>
          <h2>{format(data.totals.cash_change_paise)}</h2>
          <span>Not bank balance or profit</span>
          <div className="hero-line">
            <div>
              <small>{t.sales}</small>
              <strong>{format(data.totals.sales_paise)}</strong>
            </div>
            <div>
              <small>{t.expenses}</small>
              <strong>{format(data.totals.expenses_paise)}</strong>
            </div>
            <div>
              <small>{t.operatingSurplus}</small>
              <strong>{format(surplus)}</strong>
            </div>
          </div>
        </div>
        <div className="orb-mini">
          <span>₹</span>
        </div>
      </section>

      <div className="metrics">
        <div>
          <span>{t.receivables}</span>
          <strong>{format(data.totals.receivables_change_paise)}</strong>
          <small>Customer payments due</small>
        </div>
        <div>
          <span>{t.payables}</span>
          <strong>{format(data.totals.payables_change_paise)}</strong>
          <small>Supplier amounts due</small>
        </div>
        <div>
          <span>{t.purchases}</span>
          <strong>{format(data.totals.purchases_paise)}</strong>
          <small>Cash and credit purchases</small>
        </div>
      </div>

      {weekly && (
        <section className="panel weekly-strip">
          <div className="section-head">
            <h2>{t.weeklySummary}</h2>
            <small>Last 7 calendar days</small>
          </div>
          <div className="weekly-grid">
            <div>
              <small>{t.sales}</small>
              <strong>{format(weekly.sales_paise)}</strong>
            </div>
            <div>
              <small>{t.expenses}</small>
              <strong>{format(weekly.expenses_paise)}</strong>
            </div>
            <div>
              <small>{t.purchases}</small>
              <strong>{format(weekly.purchases_paise)}</strong>
            </div>
            <div>
              <small>{t.netCashMovement}</small>
              <strong>{format(weekly.cash_change_paise)}</strong>
            </div>
          </div>
        </section>
      )}

      <div className="overview-grid">
        <section className="panel">
          <h2>{t.cashMovement7d}</h2>
          <p className="muted">Last 7 days · received minus paid</p>
          <div className="chart" role="img" aria-label="Seven day cash movement bar chart">
            {data.series.map(e => (
              <div key={e.date} className="chart-col">
                <small>{format(e.cash_change_paise)}</small>
                <div className="bar-well">
                  <i
                    className={e.cash_change_paise < 0 ? 'negative' : ''}
                    style={{ height: Math.max(2, (Math.abs(e.cash_change_paise) / maxCash) * 100) + '%' }}
                  />
                </div>
                <span>{e.date.slice(5)}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <h2>{t.incomeVsExpenses7d}</h2>
          <p className="muted">Indigo: Sales · Saffron: Expenses</p>
          <div className="chart" role="img" aria-label="Seven day income versus expenses chart">
            {data.series.map(e => (
              <div key={e.date} className="chart-col">
                <small>{format(e.sales_paise || 0)}</small>
                <div className="dual-bars">
                  <div className="bar-well">
                    <i style={{ height: Math.max(2, ((e.sales_paise || 0) / maxFlow) * 100) + '%' }} />
                  </div>
                  <div className="bar-well">
                    <i className="negative" style={{ height: Math.max(2, ((e.expenses_paise || 0) / maxFlow) * 100) + '%' }} />
                  </div>
                </div>
                <span>{e.date.slice(5)}</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="panel recent-full">
        <div className="section-head">
          <h2>{t.recentActivity}</h2>
          <button className="text-button" onClick={() => go('history')}>
            {t.viewAll}
          </button>
        </div>
        {data.recent.length ? (
          data.recent.map(e => <Row key={e.id} e={e} />)
        ) : (
          <p className="empty">No recorded activity. Start with your first transaction.</p>
        )}
      </section>
    </>
  );
}

function History({ entries, onReverse, onReverseAndReplace, demo, uiLang }) {
  const t = uiText(uiLang);
  const [filter, setFilter] = useState('');
  const [type, setType] = useState('all');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [selected, setSelected] = useState(null);
  const [reason, setReason] = useState('');
  const [replaceAfter, setReplaceAfter] = useState(false);

  const reversed = new Set(entries.filter(e => e.reverse_of).map(e => e.reverse_of));
  const categories = [...new Set(entries.map(e => (e.note || '').trim()).filter(Boolean))].sort();
  const shown = entries.filter(e => {
    if (type !== 'all' && e.kind !== type) return false;
    if (categoryFilter !== 'all' && (e.note || '').trim() !== categoryFilter) return false;
    if (dateFrom && e.date < dateFrom) return false;
    if (dateTo && e.date > dateTo) return false;
    return [e.kind, e.party, e.note, e.date].some(v => (v || '').toLowerCase().includes(filter.toLowerCase()));
  });

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">LEDGER HISTORY</p>
          <h1>{t.historyTitle}</h1>
          <p>{t.historySub}</p>
        </div>
      </div>
      <section className="panel">
        <div className="filters">
          <input aria-label="Search transactions" placeholder="Search party, note or date" value={filter} onChange={e => setFilter(e.target.value)} />
          <select aria-label="Transaction type" value={type} onChange={e => setType(e.target.value)}>
            <option value="all">All types</option>
            {[...new Set(entries.map(e => e.kind))].map(k => (
              <option key={k} value={k}>
                {k.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
          <select aria-label="Category or note" value={categoryFilter} onChange={e => setCategoryFilter(e.target.value)}>
            <option value="all">All categories/notes</option>
            {categories.map(c => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <input type="date" aria-label="From date" value={dateFrom} onChange={e => setDateFrom(e.target.value)} />
          <input type="date" aria-label="To date" value={dateTo} onChange={e => setDateTo(e.target.value)} />
        </div>

        {shown.length ? (
          shown.map(e => (
            <Row
              key={e.id}
              e={e}
              canReverse={!demo && !e.reverse_of && !reversed.has(e.id)}
              onReverse={entry => {
                setSelected(entry);
                setReason('');
                setReplaceAfter(false);
              }}
            />
          ))
        ) : (
          <p className="empty">No matching transactions.</p>
        )}

        {selected && (
          <form
            className="notice"
            onSubmit={async ev => {
              ev.preventDefault();
              if (await onReverse(selected, reason)) {
                const target = selected;
                setSelected(null);
                if (replaceAfter) onReverseAndReplace(target);
              }
            }}
          >
            <strong>
              Reverse {format(selected.amount_paise)} {selected.kind.replaceAll('_', ' ')}?
            </strong>
            <label>
              Reason
              <input required maxLength={300} value={reason} onChange={e => setReason(e.target.value)} />
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={replaceAfter} onChange={e => setReplaceAfter(e.target.checked)} />
              <span>Open corrected draft in Record transaction after reversing</span>
            </label>
            <div className="actions">
              <button className="primary">Confirm reversal</button>
              <button type="button" onClick={() => setSelected(null)}>
                Cancel
              </button>
            </div>
          </form>
        )}
      </section>
    </>
  );
}

function Parties({ data, token, demo, onPartySaved, onRecordPayment, uiLang }) {
  const t = uiText(uiLang);
  const [role, setRole] = useState('customer');
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function saveParty(e) {
    e.preventDefault();
    if (demo || !token) return;
    setBusy(true);
    setErr('');
    try {
      await api('/parties', { token, method: 'POST', body: { role, name: name.trim(), phone: phone.trim(), note: note.trim() } });
      setName('');
      setPhone('');
      setNote('');
      await onPartySaved();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">UDHAAR</p>
          <h1>{t.udhaarTitle}</h1>
          <p>Outstanding balances based on recorded credit and repayments.</p>
        </div>
      </div>

      {!demo && (
        <section className="panel party-add-panel">
          <h2>{t.addPartyTitle}</h2>
          <form className="goal-form" onSubmit={saveParty}>
            <select aria-label="Party type" value={role} onChange={e => setRole(e.target.value)}>
              <option value="customer">Customer</option>
              <option value="supplier">Supplier</option>
            </select>
            <input aria-label="Party name" required maxLength={120} value={name} onChange={e => setName(e.target.value)} placeholder="Name (e.g., Ramesh Traders)" />
            <input aria-label="Party phone (optional)" maxLength={24} value={phone} onChange={e => setPhone(e.target.value)} placeholder="Phone (optional)" />
            <input aria-label="Party note (optional)" maxLength={300} value={note} onChange={e => setNote(e.target.value)} placeholder="Note (optional)" />
            <button className="primary" disabled={busy}>
              Save party
            </button>
          </form>
          {err && (
            <p className="error" role="alert">
              {err}
            </p>
          )}
        </section>
      )}

      <div className="overview-grid">
        {['customer', 'supplier'].map(r => (
          <section className="panel" key={r}>
            <h2>{r === 'customer' ? t.customerReceivables : t.supplierPayables}</h2>
            {data.parties
              .filter(p => p.role === r)
              .map(p => (
                <div className="party-row" key={p.role + '|' + p.party}>
                  <span className="avatar">{p.party[0].toUpperCase()}</span>
                  <div>
                    <strong>{p.party}</strong>
                    <small>
                      {[p.last_activity ? `Last activity ${p.last_activity}` : 'Saved contact', p.phone, p.note].filter(Boolean).join(' · ')}
                    </small>
                  </div>
                  <div className="party-actions">
                    <strong>{format(p.balance_paise)}</strong>
                    {p.balance_paise > 0 && (
                      <button
                        type="button"
                        className="small-button secondary"
                        onClick={() => onRecordPayment(r === 'customer' ? 'customer_payment' : 'supplier_payment', p.party)}
                      >
                        {t.recordPayment}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            {!data.parties.some(p => p.role === r) && <p className="empty">No {r} accounts recorded.</p>}
          </section>
        ))}
      </div>
    </>
  );
}

function Profile({ account, token, demo, uiLang, onToggleUiLang, onUpdated }) {
  const [business, setBusiness] = useState(account?.business || '');
  const [language, setLanguage] = useState(account?.language || 'te-IN');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function save(e) {
    e.preventDefault();
    if (demo || !token) return;
    setBusy(true);
    setMsg('');
    setErr('');
    try {
      const updated = await api('/me', { token, method: 'PATCH', body: { business: business.trim(), language } });
      onUpdated(updated);
      setMsg('Business profile updated.');
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel">
      <h1>Business profile</h1>
      {demo ? (
        <p>Sample workspace (illustrative exploration only)</p>
      ) : (
        <>
          <p>Username: {account.username}</p>
          <form onSubmit={save}>
            <label>
              Business name
              <input required maxLength={120} value={business} onChange={e => setBusiness(e.target.value)} />
            </label>
            <label>
              Preferred language
              <select value={language} onChange={e => setLanguage(e.target.value)}>
                {languages.map(([code, label]) => (
                  <option key={code} value={code}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <div className="actions">
              <button className="primary" disabled={busy}>
                Save profile
              </button>
              <button type="button" className="secondary" onClick={onToggleUiLang}>
                Switch UI: {uiLang === 'te-IN' ? 'English' : 'తెలుగు'}
              </button>
            </div>
          </form>
          {msg && <p className="notice">{msg}</p>}
          {err && (
            <p className="error" role="alert">
              {err}
            </p>
          )}
        </>
      )}
      <p className="muted">Local test data only. Sign out when finished.</p>
    </section>
  );
}

function App() {
  const [demoEntries, setDemoEntries] = useState([]);
  const [session, setSession] = useState(readSavedSession);
  const [demo, setDemo] = useState(false);
  const [language, setLanguage] = useState(() => readSavedSession()?.account?.language || 'te-IN');
  const [showLogin, setShowLogin] = useState(false);
  const [guided, setGuided] = useState(true);
  const [page, setPage] = useState('overview');
  const [data, setData] = useState(null);
  const [entries, setEntries] = useState([]);
  const [error, setError] = useState('');
  const [uiLang, setUiLang] = useState(() => {
    const saved = readSavedSession()?.account?.language;
    return saved && saved !== 'te-IN' ? 'en-IN' : 'te-IN';
  });
  const [prefill, setPrefill] = useState(null);

  const token = session?.token;
  const account = session?.account;
  const t = uiText(uiLang);

  // Keep the document language in sync for screen readers and correct native script rendering.
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  // Verify persisted session token on startup
  useEffect(() => {
    const saved = readSavedSession();
    if (!saved?.token) return;
    api('/me', { token: saved.token })
      .then(acct => {
        const next = { token: saved.token, account: acct };
        setSession(next);
        sessionStorage.setItem(SESSION_KEY, JSON.stringify(next));
      })
      .catch(() => {
        sessionStorage.removeItem(SESSION_KEY);
        setSession(null);
      });
  }, []);

  const refresh = useCallback(async () => {
    if (demo) {
      setData(demoData(demoEntries));
      setEntries([...demoEntries].reverse());
      return;
    }
    if (!token) return;
    try {
      const [d, h] = await Promise.all([api('/dashboard', { token }), api('/entries', { token })]);
      setData(d);
      setEntries(h.entries);
      setError('');
    } catch (e) {
      setError(e.message);
    }
  }, [demo, token, demoEntries]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  function login(s) {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(s));
    setSession(s);
    setLanguage(s.account?.language || 'te-IN');
    setUiLang(s.account?.language === 'te-IN' ? 'te-IN' : 'en-IN');
    setDemo(false);
    setGuided(true);
    setShowLogin(false);
    setPage('overview');
    setData(null);
  }

  function startDemo() {
    setDemoEntries(initialDemoEntries());
    setDemo(true);
    setGuided(true);
    setPage('overview');
  }

  async function logout() {
    if (token) {
      try {
        await api('/logout', { token, method: 'POST' });
      } catch {}
    }
    sessionStorage.removeItem(SESSION_KEY);
    setSession(null);
    setDemo(false);
    setData(null);
    setEntries([]);
    setPrefill(null);
    setError('');
    setGuided(true);
    setShowLogin(false);
  }

  async function reverse(e, reason) {
    try {
      await api('/entries/' + e.id + '/reverse', { token, method: 'POST', body: { reason, batch_id: crypto.randomUUID() } });
      await refresh();
      return true;
    } catch (ex) {
      setError(ex.message);
      return false;
    }
  }

  function toggleUiLang() {
    setUiLang(prev => (prev === 'te-IN' ? 'en-IN' : 'te-IN'));
  }

  async function guidedSave(draft, batch_id) {
    if (demo) {
      setDemoEntries(previous => appendDemo(previous, draft));
      return;
    }
    await api('/api/v1/ledger/confirm', { token, method: 'POST', body: { draft, batch_id } });
    await refresh();
  }

  if (!token && !demo) {
    if (showLogin) {
      return (
        <>
          <button type="button" className="guide-secondary" onClick={() => setShowLogin(false)}>
            ← Choose language
          </button>
          <SignIn onLogin={login} uiLang={uiLang} onToggleUiLang={toggleUiLang} onDemo={startDemo} />
        </>
      );
    }
    return (
      <Welcome lang={language} onLang={setLanguage} onDemo={startDemo} onPrivate={() => setShowLogin(true)} />
    );
  }

  if (guided) {
    return (
      <Guide
        lang={language}
        onLang={setLanguage}
        token={token}
        demo={demo}
        entries={entries}
        data={data}
        onSave={guidedSave}
        onExit={logout}
        onAdvanced={() => setGuided(false)}
      />
    );
  }

  return (
    <div className="app-shell">
      <aside>
        <div className="brand">
          <span className="brand-mark">P</span>Paisa<span>Mitra</span>
        </div>
        <div className="workspace-label">
          <small>{t.workspace}</small>
          <strong>{demo ? 'Sample business' : account.business}</strong>
        </div>
        <nav>
          {sections.map(([id, key, icon]) => (
            <button key={id} aria-current={page === id ? 'page' : undefined} onClick={() => setPage(id)}>
              <span>{icon}</span>
              {t.nav[key]}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button type="button" className="small-button" onClick={toggleUiLang}>
            {uiLang === 'te-IN' ? 'Switch to English' : 'తెలుగులోకి మార్చండి'}
          </button>
          <small>{demo ? t.sampleNotSaved : t.localLedger}</small>
          <button onClick={logout}>{demo ? t.exitDemo : t.signOut}</button>
        </div>
      </aside>
      <main className="content">
        <header>
          <div>
            <small>{t.yourBusiness}</small>
            <strong>{demo ? 'Sample business' : account.business}</strong>
          </div>
          <button type="button" className="secondary" onClick={() => setGuided(true)}>
            ← Easy mode
          </button>
          <span className="status">{demo ? t.illustrativeDemo : t.localWorkspace}</span>
        </header>
        {demo && (
          <div className="notice">
            Sample values for exploration only. Entries stay only in this tab until you exit or reload. Use synthetic data.
          </div>
        )}
        {error && (
          <p role="alert" className="error">
            {error} <button onClick={refresh}>Retry</button>
          </p>
        )}
        {page === 'capture' ? (
          <Capture
            token={token}
            demo={demo}
            uiLang={uiLang}
            prefill={prefill}
            onClearPrefill={() => setPrefill(null)}
            onDemoConfirm={draft => setDemoEntries(appendDemo(demoEntries, draft))}
            onSaved={refresh}
            initialLanguage={account?.language}
          />
        ) : page === 'insights' ? (
          <Insights token={token} demo={demo} entries={entries} language={account?.language} uiLang={uiLang} />
        ) : page === 'history' ? (
          <History
            entries={entries}
            onReverse={reverse}
            onReverseAndReplace={entry => {
              setPrefill({
                kind: entry.kind,
                amount: (entry.amount_paise / 100).toFixed(2),
                date: entry.date,
                party: entry.party || '',
                note: entry.note || '',
              });
              setPage('capture');
            }}
            demo={demo}
            uiLang={uiLang}
          />
        ) : page === 'profile' ? (
          <Profile
            account={account}
            token={token}
            demo={demo}
            uiLang={uiLang}
            onToggleUiLang={toggleUiLang}
            onUpdated={acct => {
              const next = { token, account: acct };
              setSession(next);
              sessionStorage.setItem(SESSION_KEY, JSON.stringify(next));
              setUiLang(acct.language === 'te-IN' ? 'te-IN' : 'en-IN');
            }}
          />
        ) : !data ? (
          <p>Loading your ledger…</p>
        ) : page === 'parties' ? (
          <Parties
            data={data}
            token={token}
            demo={demo}
            uiLang={uiLang}
            onPartySaved={refresh}
            onRecordPayment={(kind, party) => {
              setPrefill({ kind, party, amount: '', date: today(), note: '' });
              setPage('capture');
            }}
          />
        ) : (
          <Overview data={data} go={setPage} uiLang={uiLang} />
        )}
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
