import { languages } from './languages.js';
import { uiText } from './i18n.js';
import React, { useState, useEffect, useRef } from 'react';

import { kinds, partyKinds, labels, format, money, today, sampleDraft, localPreview, summary } from './ledger.js';
import { pcmWav } from './recording.js';
import './style.css';
const STATIC_DEMO = import.meta.env.VITE_STATIC_DEMO === '1';

export default function Capture({ token, onSaved, initialLanguage = 'te-IN', uiLang = 'en-IN', demo = false, onDemoConfirm, prefill = null, onClearPrefill }) {
  const t = uiText(uiLang);
  const [health, setHealth] = useState(null);
  const [language, setLanguage] = useState(initialLanguage);
  const [text, setText] = useState('');
  const [kind, setKind] = useState(prefill?.kind || 'cash_sale');
  const [amount, setAmount] = useState(prefill?.amount || '');
  const [party, setParty] = useState(prefill?.party || '');
  const [date, setDate] = useState(prefill?.date || today());
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState('manual');
  const [audio, setAudio] = useState(null);
  const [recording, setRecording] = useState(false);
  const [note, setNote] = useState(prefill?.note || '');
  const [saved, setSaved] = useState(false);
  const [access, setAccess] = useState('');
  const [speech, setSpeech] = useState('');
  const [editing, setEditing] = useState(null);
  const [receiptFile, setReceiptFile] = useState(null);
  const [translation, setTranslation] = useState('');
  const [category, setCategory] = useState(null);
  const batch = useRef(null), recorder = useRef(null), timer = useRef(null), stream = useRef(null), url = useRef(''), confirming = useRef(false);

  useEffect(() => {
    if (initialLanguage) setLanguage(initialLanguage);
  }, [initialLanguage]);

  useEffect(() => {
    if (prefill) {
      setMode('manual');
      setKind(prefill.kind || 'cash_sale');
      setAmount(prefill.amount || '');
      setParty(prefill.party || '');
      setDate(prefill.date || today());
      setNote(prefill.note || '');
      setResult(null);
      setSaved(false);
      setError('');
    }
  }, [prefill]);

  useEffect(() => {
    if (STATIC_DEMO || demo) {
      setHealth({ sarvam_configured: false });
      return;
    }
    fetch('/health')
      .then(r => { if (!r.ok) throw Error(); return r.json(); })
      .then(setHealth)
      .catch(() => setHealth(false));
    return () => {
      clearTimeout(timer.current);
      stream.current?.getTracks().forEach(tr => tr.stop());
      if (url.current) URL.revokeObjectURL(url.current);
    };
  }, [demo]);

  const aiReady = !demo && !STATIC_DEMO && health?.sarvam_configured && (!health.access_required || access.length >= 16);

  function clearSpeech() {
    if (url.current) URL.revokeObjectURL(url.current);
    url.current = '';
    setSpeech('');
  }

  function resetForm() {
    clearSpeech();
    setAmount('');
    setParty('');
    setNote('');
    setText('');
    setResult(null);
    setTranslation('');
    setCategory(null);
    setEditing(null);
    setSaved(false);
    setError('');
    onClearPrefill?.();
  }

  async function request(path, body, raw = false, wav = false) {
    setBusy(true);
    setError('');
    try {
      if ((STATIC_DEMO || demo) && path === '/api/v1/drafts/validate') return localPreview(body);
      const headers = raw ? {} : { 'Content-Type': 'application/json' };
      if (access) headers['X-Demo-Access'] = access;
      if (token) headers.Authorization = 'Bearer ' + token;
      const r = await fetch(path, { method: 'POST', headers, body: raw ? body : JSON.stringify(body) });
      if (!r.ok) {
        const j = await r.json().catch(() => ({}));
        throw Error(typeof j.detail === 'string' ? j.detail : 'Please check the inputs.');
      }
      return wav ? await r.blob() : await r.json();
    } catch (err) {
      setError(err.message);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function validate(draft) {
    clearSpeech();
    const j = await request('/api/v1/drafts/validate', draft);
    if (j) {
      setResult(j);
      setTranslation('');
      setEditing(null);
      setSaved(false);
      batch.current = crypto.randomUUID();
    }
  }

  async function manual(e) {
    e.preventDefault();
    try {
      await validate({
        events: [{ kind, amount_paise: money(amount), date, party: party.trim() || null, note: note.trim() }],
        questions: [],
      });
    } catch (err) {
      setError(err.message);
    }
  }

  async function ai(e) {
    e.preventDefault();
    clearSpeech();
    setEditing(null);
    const j = await request('/api/v1/ai/extract', { text, language, reference_date: today() });
    if (j) {
      setResult(j);
      setTranslation('');
      setSaved(false);
      batch.current = crypto.randomUUID();
    }
  }

  async function transcribe() {
    if (!audio) return;
    const f = new FormData();
    f.append('audio', audio);
    f.append('language', language);
    const j = await request('/api/v1/ai/transcribe', f, true);
    if (j) setText(j.transcript);
  }

  async function readReceipt() {
    if (!receiptFile) return;
    const f = new FormData();
    f.append('image', receiptFile);
    f.append('language', language);
    const j = await request('/api/v1/ai/receipt', f, true);
    if (j) {
      setText(j.text);
      setResult(null);
      setTranslation('');
      setCategory(null);
    }
  }

  async function translateDraft() {
    setTranslation('');
    const j = await request('/api/v1/ai/translate', { text: summary(result.totals, 'en-IN'), language });
    if (j) setTranslation(j.translation);
  }

  async function classifyNote() {
    setCategory(null);
    const j = await request('/api/v1/ai/classify', { text: note.trim() });
    if (j) setCategory(j);
  }

  async function record() {
    if (recording) {
      recorder.current?.stop();
      return;
    }
    try {
      setError('');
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
          setAudio(await pcmWav(new Blob(chunks, { type: mr.mimeType })));
        } catch (e) {
          setError(e.message);
        }
      };
      mr.start();
      setRecording(true);
      timer.current = setTimeout(() => {
        if (mr.state === 'recording') mr.stop();
      }, 29000);
    } catch (e) {
      stream.current?.getTracks().forEach(tr => tr.stop());
      setError('Microphone unavailable. Allow permission or upload an audio clip.');
    }
  }

  async function speak() {
    if (!result || result.draft.questions.length) return;
    clearSpeech();
    const b = await request('/api/v1/ai/speak', { text: summary(result.totals, language), language }, false, true);
    if (b) {
      url.current = URL.createObjectURL(b);
      setSpeech(url.current);
    }
  }

  function startEdit() {
    setEditing(result.draft.events.map(e => ({ ...e, note: e.note || '', amount: (e.amount_paise / 100).toFixed(2) })));
  }

  function change(i, k, v) {
    setEditing(old => old.map((e, j) => (i === j ? { ...e, [k]: v } : e)));
  }

  async function saveEdit(e) {
    e.preventDefault();
    try {
      await validate({
        events: editing.map(({ amount, ...ev }) => ({
          ...ev,
          amount_paise: money(amount),
          party: ev.party?.trim() || null,
          note: (ev.note || '').trim(),
        })),
        questions: result.draft.questions,
      });
    } catch (err) {
      setError(err.message);
    }
  }

  async function confirm() {
    if ((!token && !demo) || saved || !result || result.draft.questions.length || editing || confirming.current) return;
    confirming.current = true;
    try {
      if (demo) {
        try {
          onDemoConfirm?.(result.draft);
          setSaved(true);
          onClearPrefill?.();
        } catch (e) {
          setError(e.message);
        }
        return;
      }
      const j = await request('/api/v1/ledger/confirm', { batch_id: batch.current, draft: result.draft });
      if (j) {
        setSaved(true);
        onClearPrefill?.();
        onSaved?.();
      }
    } finally {
      confirming.current = false;
    }
  }

  return (
    <div className="capture-module">
      <div className="capture-intro">
        <div>
          <p className="eyebrow">{t.captureEyebrow}</p>
          <h2>{t.captureHeadline}</h2>
          <p>{t.captureSub}</p>
        </div>
        <button className="secondary" disabled={busy || recording} onClick={() => validate(sampleDraft())}>
          Try example
        </button>
      </div>
      {health?.access_required && health.sarvam_configured && (
        <label className="notice">
          Private demo access code
          <input type="password" autoComplete="off" value={access} onChange={e => setAccess(e.target.value)} />
        </label>
      )}
      <div className="workspace">
        <section className="panel">
          <div className="tabs">
            <button disabled={busy || recording} aria-pressed={mode === 'manual'} onClick={() => { setMode('manual'); setError(''); }}>
              {t.manualEntry}
            </button>
            <button disabled={busy || recording} aria-pressed={mode === 'voice'} onClick={() => { setMode('voice'); setError(''); }}>
              {t.voiceAndText}
            </button>
          </div>
          {mode === 'manual' ? (
            <form onSubmit={manual}>
              <label>
                Transaction
                <select value={kind} onChange={e => setKind(e.target.value)}>
                  {kinds.map(k => (
                    <option key={k} value={k}>
                      {k.replaceAll('_', ' ')}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Amount (₹)
                <input required inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} placeholder="250.00" />
              </label>
              <label>
                Date
                <input type="date" required value={date} onChange={e => setDate(e.target.value)} />
              </label>
              <label>
                Customer or supplier
                <input value={party} onChange={e => setParty(e.target.value)} required={partyKinds.includes(kind)} maxLength={120} />
              </label>
              <label>
                Note / category
                <input
                  value={note}
                  onChange={e => {
                    setNote(e.target.value);
                    setCategory(null);
                  }}
                  maxLength={300}
                  placeholder="Electricity, rent, stock…"
                />
              </label>
              {kind === 'expense' && (
                <>
                  <button type="button" disabled={busy || !aiReady || !note.trim()} onClick={classifyNote}>
                    Suggest expense category (Prism)
                  </button>
                  {category && (
                    <div className="notice">
                      Suggested: {category.category} · {(category.probability * 100).toFixed(0)}% model probability. Review before using.{' '}
                      <button
                        type="button"
                        onClick={() => {
                          setNote(category.category);
                          setCategory(null);
                        }}
                      >
                        Use category
                      </button>
                    </div>
                  )}
                </>
              )}
              <button className="primary" disabled={busy}>
                {t.previewTx}
              </button>
            </form>
          ) : (
            <form onSubmit={ai}>
              <label>
                Language
                <select
                  value={language}
                  onChange={e => {
                    setLanguage(e.target.value);
                    setTranslation('');
                    clearSpeech();
                  }}
                >
                  {languages.map(([code, label]) => (
                    <option key={code} value={code}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <button type="button" disabled={!aiReady || busy} onClick={record}>
                {recording ? 'Stop recording' : 'Record voice (30 sec)'}
              </button>
              <label>
                Or upload audio (up to 30 seconds)
                <input type="file" accept="audio/*" disabled={recording || !aiReady} onChange={e => setAudio(e.target.files[0])} />
              </label>
              {audio && <small>{audio.name}</small>}
              <button type="button" disabled={busy || recording || !audio || !aiReady} onClick={transcribe}>
                Transcribe clip
              </button>
              <label>
                Scan synthetic receipt (PNG/JPEG, max 2 MiB)
                <input
                  type="file"
                  accept="image/png,image/jpeg"
                  disabled={!aiReady || busy || recording}
                  onChange={e => setReceiptFile(e.target.files[0] || null)}
                />
              </label>
              <button type="button" disabled={!receiptFile || !aiReady || busy || recording} onClick={readReceipt}>
                Read receipt with Document AI
              </button>
              <small>Review extracted text and specify cash or credit and whether this is a sale, purchase or expense before extracting. Synthetic receipts only.</small>
              <label>
                Describe transactions
                <textarea
                  required
                  value={text}
                  maxLength={4000}
                  onChange={e => setText(e.target.value)}
                  placeholder="Sold goods for ₹250 in cash…"
                />
              </label>
              {result?.draft.questions.length > 0 && <small>Update your input with all requested clarification details and extract again.</small>}
              <button className="primary" disabled={busy || recording || !aiReady}>
                Extract draft
              </button>
              {!aiReady && <small>{STATIC_DEMO ? 'Live AI is disabled in this public sample preview.' : 'Local key or private access code required.'}</small>}
            </form>
          )}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
        </section>

        <section className="panel results" aria-live="polite">
          <h2>{t.reviewDraft}</h2>
          {busy ? (
            <p role="status">Working…</p>
          ) : result ? (
            <>
              <p className="draft">
                {saved
                  ? 'Recorded in this workspace'
                  : result.status === 'needs_clarification'
                  ? 'Clarification needed · not saved'
                  : 'Draft · not saved'}
              </p>
              {result.draft.questions.map((q, i) => (
                <p key={i}>{q}</p>
              ))}
              {editing ? (
                <form onSubmit={saveEdit}>
                  {editing.map((e, i) => (
                    <fieldset key={i}>
                      <label>
                        Transaction
                        <select value={e.kind} onChange={ev => change(i, 'kind', ev.target.value)}>
                          {kinds.map(k => (
                            <option key={k} value={k}>
                              {k.replaceAll('_', ' ')}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Amount (₹)
                        <input required inputMode="decimal" value={e.amount} onChange={ev => change(i, 'amount', ev.target.value)} />
                      </label>
                      <label>
                        Date
                        <input type="date" required value={e.date} onChange={ev => change(i, 'date', ev.target.value)} />
                      </label>
                      <label>
                        Party
                        <input value={e.party || ''} required={partyKinds.includes(e.kind)} onChange={ev => change(i, 'party', ev.target.value)} />
                      </label>
                      <label>
                        Note / category
                        <input value={e.note || ''} maxLength={300} onChange={ev => change(i, 'note', ev.target.value)} />
                      </label>
                    </fieldset>
                  ))}
                  <button className="primary">Recalculate preview</button>
                  <button type="button" onClick={() => setEditing(null)}>
                    Cancel
                  </button>
                </form>
              ) : (
                <>
                  {result.draft.events.map((e, i) => (
                    <div className="event" key={i}>
                      <span>
                        {e.kind.replaceAll('_', ' ')}
                        {e.party ? ' · ' + e.party : ''}
                        {e.note ? ' · ' + e.note : ''}
                        <small>{e.date}</small>
                      </span>
                      <strong>{format(e.amount_paise)}</strong>
                    </div>
                  ))}
                  <dl>
                    {Object.entries(result.totals).map(([k, v]) => (
                      <div key={k}>
                        <dt>{labels[k]}</dt>
                        <dd>{format(v)}</dd>
                      </div>
                    ))}
                  </dl>
                  <div className="actions">
                    <button disabled={saved || recording || !result.draft.events.length} onClick={startEdit}>
                      {t.editDraft}
                    </button>
                    <button disabled={recording || !aiReady || !!result.draft.questions.length} onClick={speak}>
                      Listen to summary
                    </button>
                    {(token || demo) && (
                      <button className="primary" disabled={saved || busy || recording || !!result.draft.questions.length} onClick={confirm}>
                        {saved ? t.recorded : t.confirmRecord}
                      </button>
                    )}
                    {saved && (
                      <button type="button" className="secondary" onClick={resetForm}>
                        {t.recordAnother}
                      </button>
                    )}
                  </div>
                  {speech && <audio controls src={speech} />}
                  <button
                    disabled={!aiReady || busy || recording || saved || language === 'en-IN' || !!result.draft.questions.length}
                    onClick={translateDraft}
                  >
                    Translate draft summary
                  </button>
                  {translation && (
                    <div className="notice">
                      <strong>AI translation · review amounts</strong>
                      <p>{translation}</p>
                    </div>
                  )}
                </>
              )}
            </>
          ) : (
            <p className="empty">Your draft will appear here. Review before confirming; no draft is saved automatically.</p>
          )}
        </section>
      </div>
    </div>
  );
}
