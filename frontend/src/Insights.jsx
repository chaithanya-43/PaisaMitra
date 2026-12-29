import React, { useState, useEffect, useRef } from 'react';
import { format, labels, money } from './ledger.js';
import { pcmWav } from './recording.js';
import { uiText } from './i18n.js';
import { demoInsights } from './demo.js';

const intents = [
  ['briefing', 'Today’s briefing'],
  ['today_income', 'Today’s sales'],
  ['weekly_expenses', 'Weekly expenses'],
  ['monthly_categories', 'Monthly categories'],
  ['highest_category', 'Highest category'],
  ['operating_surplus', 'Operating surplus'],
  ['udhaar', 'Customer dues'],
  ['suppliers', 'Supplier payables'],
];

export default function Insights({ token, demo, entries = [], language = 'te-IN', uiLang = 'en-IN' }) {
  const t = uiText(uiLang);
  const [data, setData] = useState(null);
  const [goalsData, setGoalsData] = useState(null);
  const [answer, setAnswer] = useState(null);
  const [question, setQuestion] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [audio, setAudio] = useState('');
  const [access, setAccess] = useState('');
  const [health, setHealth] = useState(null);
  const [goalTitle, setGoalTitle] = useState('');
  const [goalPeriod, setGoalPeriod] = useState('weekly');
  const [goalTarget, setGoalTarget] = useState('');
  const [recording, setRecording] = useState(false);
  const url = useRef('');
  const recorder = useRef(null);
  const stream = useRef(null);
  const timer = useRef(null);

  const storyLang = uiLang === 'te-IN' || language === 'te-IN' ? 'te-IN' : 'en-IN';
  const aiReady = !demo && health?.sarvam_configured && (!health.access_required || access.length >= 16);
  const sampleInsights = demo ? demoInsights(entries) : null;
  const demoMaxCat = Math.max(1, ...(sampleInsights?.highest_expense_categories?.map(c => c.total_paise) || [1]));

  async function errorDetail(r, fallback) {
    const j = await r.json().catch(() => ({}));
    return Error(typeof j.detail === 'string' ? j.detail : fallback);
  }

  function loadInsights() {
    setErr('');
    if (demo || !token) return;
    Promise.all([
      fetch('/api/v1/insights', { headers: { Authorization: 'Bearer ' + token } }).then(async r => {
        if (!r.ok) throw Error('Insights unavailable');
        return r.json();
      }),
      fetch('/api/v1/insights/goals', { headers: { Authorization: 'Bearer ' + token } }).then(async r => {
        if (!r.ok) throw Error('Savings coach unavailable');
        return r.json();
      }),
    ])
      .then(([ins, gs]) => {
        setData(ins);
        setGoalsData(gs);
      })
      .catch(e => setErr(e.message));
  }

  useEffect(() => {
    if (!demo) {
      fetch('/health')
        .then(r => r.json())
        .then(setHealth)
        .catch(() => {});
      loadInsights();
    }
    return () => {
      clearTimeout(timer.current);
      stream.current?.getTracks().forEach(tr => tr.stop());
      if (url.current) URL.revokeObjectURL(url.current);
    };
  }, [token, demo]);

  async function askIntent(intent) {
    setBusy(true);
    setErr('');
    setAnswer(null);
    try {
      const r = await fetch('/api/v1/insights/query', {
        method: 'POST',
        headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
        body: JSON.stringify({ intent }),
      });
      if (!r.ok) throw Error('Query failed');
      setAnswer(await r.json());
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function askText(e, customQuestion = null) {
    e?.preventDefault();
    const q = (customQuestion ?? question).trim();
    if (!q) return;
    setBusy(true);
    setErr('');
    setAnswer(null);
    try {
      const r = await fetch('/api/v1/insights/ask', {
        method: 'POST',
        headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q, language: storyLang }),
      });
      if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        throw Error(typeof j.detail === 'string' ? j.detail : 'Question failed');
      }
      setAnswer(await r.json());
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function recordQuestion() {
    if (recording) {
      recorder.current?.stop();
      return;
    }
    try {
      setErr('');
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream.current);
      recorder.current = mr;
      const chunks = [];
      mr.ondataavailable = e => chunks.push(e.data);
      mr.onstop = async () => {
        clearTimeout(timer.current);
        stream.current?.getTracks().forEach(tr => tr.stop());
        setRecording(false);
        try {
          const wavFile = await pcmWav(new Blob(chunks, { type: mr.mimeType }));
          setBusy(true);
          const f = new FormData();
          f.append('audio', wavFile);
          f.append('language', storyLang);
          const headers = {};
          if (access) headers['X-Demo-Access'] = access;
          const r = await fetch('/api/v1/ai/transcribe', { method: 'POST', headers, body: f });
          if (!r.ok) throw Error('Voice transcription failed');
          const j = await r.json();
          setQuestion(j.transcript);
          await askText(null, j.transcript);
        } catch (ex) {
          setErr(ex.message);
        } finally {
          setBusy(false);
        }
      };
      mr.start();
      setRecording(true);
      timer.current = setTimeout(() => {
        if (mr.state === 'recording') mr.stop();
      }, 15000);
    } catch (e) {
      stream.current?.getTracks().forEach(tr => tr.stop());
      setErr('Microphone unavailable. Type your question below.');
    }
  }

  async function speakText(textToSpeak) {
    if (!textToSpeak) return;
    setBusy(true);
    setErr('');
    if (url.current) URL.revokeObjectURL(url.current);
    setAudio('');
    try {
      const r = await fetch('/api/v1/ai/speak', {
        method: 'POST',
        headers: {
          Authorization: 'Bearer ' + token,
          'Content-Type': 'application/json',
          ...(access ? { 'X-Demo-Access': access } : {}),
        },
        body: JSON.stringify({ text: textToSpeak.slice(0, 950), language: storyLang }),
      });
      if (!r.ok) throw Error('Speech unavailable. Check Sarvam settings.');
      url.current = URL.createObjectURL(await r.blob());
      setAudio(url.current);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function addGoal(e) {
    e.preventDefault();
    let targetPaise;
    try {
      targetPaise = money(goalTarget.trim());
    } catch (ex) {
      setErr(ex.message);
      return;
    }
    if (!goalTitle.trim()) {
      setErr('Enter a goal title.');
      return;
    }
    setBusy(true);
    setErr('');
    try {
      const r = await fetch('/api/v1/insights/goals', {
        method: 'POST',
        headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: goalTitle.trim(),
          period: goalPeriod,
          target_paise: targetPaise,
        }),
      });
      if (!r.ok) throw await errorDetail(r, 'Could not save goal.');
      setGoalsData(await r.json());
      setGoalTitle('');
      setGoalTarget('');
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  async function removeGoal(id) {
    setBusy(true);
    setErr('');
    try {
      const r = await fetch('/api/v1/insights/goals/' + id, {
        method: 'DELETE',
        headers: { Authorization: 'Bearer ' + token },
      });
      if (!r.ok) throw await errorDetail(r, 'Could not delete goal.');
      setGoalsData(await r.json());
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  const maxCat = Math.max(1, ...(data?.highest_expense_categories?.map(c => c.total_paise) || [1]));

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">{t.intelligenceEyebrow}</p>
          <h1>{t.intelligenceHeadline}</h1>
          <p>Explainable insights based only on confirmed ledger entries.</p>
        </div>
      </div>

      {demo ? (
        <div className="overview-grid insights-grid">
          <section className="panel">
            <h2>Expense signals</h2>
            {sampleInsights.expense_flags.length ? sampleInsights.expense_flags.map(flag => (
              <div className="signal" key={flag.entry_id}>
                <strong>{flag.category} · {format(flag.amount_paise)}</strong>
                <p>{flag.message}</p>
                <small>Earlier median {format(flag.baseline_paise)} · {flag.comparison_count} records</small>
              </div>
            )) : <p className="empty">No supported expense spikes detected.</p>}
          </section>
          <section className="panel">
            <h2>Potential recurring costs</h2>
            {sampleInsights.recurring_expenses.length ? sampleInsights.recurring_expenses.map(cost => (
              <div className="signal" key={cost.category}>
                <strong>{cost.category} · {format(cost.median_amount_paise)}</strong>
                <p>Pattern around every {cost.median_interval_days} days across {cost.observations} dates.</p>
                <small>{cost.message}</small>
              </div>
            )) : <p className="empty">No reliable pattern yet.</p>}
          </section>
          <section className="panel">
            <h2>Receivables to review</h2>
            {sampleInsights.recoverables.length ? sampleInsights.recoverables.map(party => (
              <div className="party-row" key={party.party}>
                <div><strong>{party.party}</strong><small>Outstanding, not guaranteed recovery</small></div>
                <strong>{format(party.balance_paise)}</strong>
              </div>
            )) : <p className="empty">No outstanding recorded customer receivables.</p>}
          </section>
          <section className="panel">
            <h2>Highest expense categories</h2>
            {sampleInsights.highest_expense_categories.length ? sampleInsights.highest_expense_categories.map(c => (
              <div className="cat-row" key={c.category}>
                <div className="cat-head">
                  <strong>{c.category}</strong>
                  <span>{format(c.total_paise)} ({c.share_percent}%)</span>
                </div>
                <div className="progress-track">
                  <div className="progress-fill" style={{ width: Math.max(4, (c.total_paise / demoMaxCat) * 100) + '%' }} />
                </div>
              </div>
            )) : <p className="empty">Record sample expenses with notes to see categories.</p>}
          </section>
          <section className="panel">
            <h2>7-day spending trends</h2>
            {sampleInsights.spending_trends.length ? sampleInsights.spending_trends.slice(0, 5).map(tr => (
              <div className="signal" key={tr.category}>
                <strong>{tr.category} · {tr.direction === 'up' ? '▲' : tr.direction === 'down' ? '▼' : '•'} {tr.change_percent}%</strong>
                <small>Last 7d: {format(tr.current_7d_paise)} · Prior 7d: {format(tr.previous_7d_paise)}</small>
              </div>
            )) : <p className="empty">No 14-day category comparison data yet.</p>}
          </section>
          <section className="panel">
            <h2>Daily money story</h2>
            <p>{sampleInsights.daily_story[storyLang] || sampleInsights.daily_story['en-IN']}</p>
            <hr className="divider" />
            <h2>7-day cash scenario</h2>
            {sampleInsights.forecast
              ? <><strong className="forecast-number">{format(sampleInsights.forecast.projected_7day_net_movement_paise)}</strong><p>{sampleInsights.forecast.assumption}</p><small>{sampleInsights.forecast.observed_days}/14 days with entries</small></>
              : <p className="empty">Record entries on at least 7 of the last 14 days to calculate a scenario.</p>}
            <small>{sampleInsights.limitations}</small>
          </section>
        </div>
      ) : (
        err && (
          <p className="error" role="alert">
            {err} <button type="button" onClick={loadInsights}>Retry</button>
          </p>
        )
      )}

      {data && (
        <>
          <section className="insight-hero">
            <div>
              <p className="eyebrow">{t.dailyStoryTitle}</p>
              <h2>{format(data.today.cash_change_paise)}</h2>
              <p>{data.daily_story?.[storyLang] || data.daily_story?.['en-IN']}</p>
            </div>
            <div className="story-actions">
              <button
                className="secondary"
                disabled={busy || !aiReady}
                onClick={() => speakText(data.daily_story?.[storyLang] || data.daily_story?.['en-IN'])}
              >
                Listen to story (Bulbul)
              </button>
              {health?.access_required && (
                <label>
                  Private access code
                  <input type="password" value={access} onChange={e => setAccess(e.target.value)} />
                </label>
              )}
              {audio && <audio controls src={audio} />}
            </div>
          </section>

          <section className="panel ask-panel">
            <h2>{t.askTitle}</h2>
            <p className="muted">Ask in Telugu or English (e.g. "ఈ రోజు అమ్మకాలు ఎంత?", "Weekly expenses?", "Ramesh due"), or tap a quick metric.</p>
            <form className="ask-form" onSubmit={askText}>
              <div className="filters">
                <input
                  aria-label="Ask a question about your ledger"
                  value={question}
                  onChange={e => setQuestion(e.target.value)}
                  placeholder={storyLang === 'te-IN' ? 'ఉదా: ఈ రోజు ఆదాయం ఎంత? లేదా వారపు ఖర్చులు?' : 'Ask about today’s income, weekly expenses, or customer dues…'}
                  maxLength={300}
                />
                <button type="submit" className="primary" disabled={busy || !question.trim()}>
                  Ask
                </button>
                <button type="button" className="secondary" disabled={busy || !aiReady} onClick={recordQuestion}>
                  {recording ? 'Stop voice' : 'Voice question'}
                </button>
              </div>
            </form>
            <div className="actions">
              {intents.map(([i, label]) => (
                <button key={i} type="button" disabled={busy} onClick={() => askIntent(i)}>
                  {label}
                </button>
              ))}
            </div>
            {answer && (
              <div className="notice">
                <strong>{answer.title}</strong>
                {answer.answer_text ? (
                  <p>{answer.answer_text}</p>
                ) : answer.items ? (
                  <ul>
                    {answer.items.length ? (
                      answer.items.map((it, idx) => (
                        <li key={idx}>
                          {it.category || it.party}: {format(it.total_paise ?? it.balance_paise)}
                        </li>
                      ))
                    ) : (
                      <li>No recorded entries in this scope.</li>
                    )}
                  </ul>
                ) : (
                  <p>
                    {answer.amount_paise !== undefined
                      ? format(answer.amount_paise)
                      : Object.entries(answer.totals)
                          .map(([k, v]) => labels[k] + ': ' + format(v))
                          .join(' · ')}
                  </p>
                )}
                <div className="actions">
                  <small>
                    {answer.scope} · {answer.source}
                  </small>
                  {answer.answer_text && (
                    <button type="button" className="small-button" disabled={busy || !aiReady} onClick={() => speakText(answer.answer_text)}>
                      Listen (Bulbul)
                    </button>
                  )}
                </div>
              </div>
            )}
          </section>

          <div className="overview-grid insights-grid">
            <section className="panel">
              <h2>{t.profitLeakTitle}</h2>
              {data.profit_leaks?.length ? (
                data.profit_leaks.map((f, idx) => (
                  <div className="signal" key={idx}>
                    <strong>
                      {f.category} · {format(f.amount_paise)}
                    </strong>
                    <p>{f.message}</p>
                    {f.baseline_paise !== undefined && <small>Baseline: {format(f.baseline_paise)}</small>}
                  </div>
                ))
              ) : (
                <p className="empty">No profit leaks, expense spikes, or recurring alerts detected yet.</p>
              )}
            </section>

            <section className="panel">
              <h2>{t.topCategoriesTitle}</h2>
              {data.highest_expense_categories?.length ? (
                data.highest_expense_categories.map(c => (
                  <div className="cat-row" key={c.category}>
                    <div className="cat-head">
                      <strong>{c.category}</strong>
                      <span>
                        {format(c.total_paise)} ({c.share_percent}%)
                      </span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: Math.max(4, (c.total_paise / maxCat) * 100) + '%' }} />
                    </div>
                  </div>
                ))
              ) : (
                <p className="empty">Record expenses with notes/categories to see top categories.</p>
              )}
            </section>

            <section className="panel">
              <h2>{t.spendingTrendsTitle}</h2>
              {data.spending_trends?.length ? (
                data.spending_trends.slice(0, 5).map(tr => (
                  <div className="signal" key={tr.category}>
                    <strong>
                      {tr.category} · {tr.direction === 'up' ? '▲' : tr.direction === 'down' ? '▼' : '•'} {tr.change_percent}%
                    </strong>
                    <small>
                      Last 7d: {format(tr.current_7d_paise)} · Prior 7d: {format(tr.previous_7d_paise)}
                    </small>
                  </div>
                ))
              ) : (
                <p className="empty">No 14-day category comparison data yet.</p>
              )}
            </section>

            <section className="panel">
              <h2>Receivables &amp; 7-day scenario</h2>
              {data.recoverables.length ? (
                data.recoverables.map(p => (
                  <div className="party-row" key={p.party}>
                    <div>
                      <strong>{p.party}</strong>
                      <small>Outstanding receivable</small>
                    </div>
                    <strong>{format(p.balance_paise)}</strong>
                  </div>
                ))
              ) : (
                <p className="empty">No outstanding customer receivables.</p>
              )}
              <hr className="divider" />
              {data.forecast ? (
                <>
                  <strong className="forecast-number">{format(data.forecast.projected_7day_net_movement_paise)}</strong>
                  <p>{data.forecast.assumption}</p>
                  <small>{data.forecast.observed_days}/14 days with entries</small>
                </>
              ) : (
                <p className="empty">
                  Record entries on at least 7 of the last 14 days for a 7-day cash scenario ({data.history_days_with_entries}/7 days).
                </p>
              )}
            </section>
          </div>

          <section className="panel">
            <h2>{t.savingsCoachTitle}</h2>
            <p className="muted">Create weekly or monthly savings goals tracked automatically against recorded net cash movement.</p>
            <form className="goal-form" onSubmit={addGoal}>
              <input
                required
                aria-label="Savings goal title"
                maxLength={120}
                value={goalTitle}
                onChange={e => setGoalTitle(e.target.value)}
                placeholder="Goal title (e.g., Shop emergency fund)"
              />
              <select aria-label="Savings goal period" value={goalPeriod} onChange={e => setGoalPeriod(e.target.value)}>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
              </select>
              <input
                required
                aria-label="Savings goal target in rupees"
                inputMode="decimal"
                value={goalTarget}
                onChange={e => setGoalTarget(e.target.value)}
                placeholder="Target ₹ (e.g., 2000)"
              />
              <button type="submit" className="primary" disabled={busy}>
                Save goal
              </button>
            </form>

            {goalsData?.goals?.length ? (
              <div className="goals-list">
                {goalsData.goals.map(g => (
                  <div className="goal-card" key={g.id}>
                    <div className="cat-head">
                      <strong>
                        {g.title} ({g.period})
                      </strong>
                      <span>
                        {format(g.actual_cash_paise)} / {format(g.target_paise)} ({g.percent}%)
                      </span>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: Math.max(2, g.percent) + '%' }} />
                    </div>
                    <div className="actions">
                      <small>
                        {g.status === 'achieved'
                          ? 'Target achieved!'
                          : g.status === 'negative_cash'
                          ? 'Net cash is currently negative this period'
                          : `${format(g.remaining_paise)} remaining`}
                      </small>
                      <button type="button" className="small-button" disabled={busy} onClick={() => removeGoal(g.id)}>
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="empty">No active savings goals yet. Set a weekly or monthly target above.</p>
            )}

            {goalsData?.suggestions?.length > 0 && (
              <div className="notice">
                <strong>Data-based coaching suggestions</strong>
                <ul>
                  {goalsData.suggestions.map((s, idx) => (
                    <li key={idx}>{storyLang === 'te-IN' ? s.te : s.en}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          <small>{data.limitations}</small>
        </>
      )}
    </>
  );
}
