import { localPreview, labels, today } from './ledger.js';

function daysAgo(n) {
  const end = new Date(today() + 'T12:00:00Z');
  return new Date(end.getTime() - n * 86400000).toISOString().slice(0, 10);
}

export function initialDemoEntries() {
  return [
    { id: 'd1', kind: 'cash_sale', amount_paise: 62000, date: daysAgo(13), party: null, note: 'Morning counter' },
    { id: 'd2', kind: 'expense', amount_paise: 20000, date: daysAgo(10), party: null, note: 'Diesel' },
    { id: 'd3', kind: 'expense', amount_paise: 40000, date: daysAgo(7), party: null, note: 'Internet' },
    { id: 'd4', kind: 'expense', amount_paise: 20000, date: daysAgo(6), party: null, note: 'Diesel' },
    { id: 'd5', kind: 'cash_sale', amount_paise: 48000, date: daysAgo(5), party: null, note: 'Evening counter' },
    { id: 'd6', kind: 'credit_sale', amount_paise: 70000, date: daysAgo(4), party: 'Ramesh Traders', note: 'Rice bags' },
    { id: 'd7', kind: 'expense', amount_paise: 22000, date: daysAgo(3), party: null, note: 'Diesel' },
    { id: 'd8', kind: 'credit_purchase', amount_paise: 50000, date: daysAgo(2), party: 'Annapurna Wholesale', note: 'Oil tins' },
    { id: 'd9', kind: 'customer_payment', amount_paise: 30000, date: daysAgo(1), party: 'Ramesh Traders', note: 'Part settlement' },
    { id: 'd10', kind: 'supplier_payment', amount_paise: 35000, date: daysAgo(1), party: 'Annapurna Wholesale', note: 'Part paid' },
    { id: 'd11', kind: 'cash_sale', amount_paise: 50000, date: today(), party: null, note: 'Illustrative sale' },
    { id: 'd12', kind: 'expense', amount_paise: 45000, date: today(), party: null, note: 'Diesel' },
  ];
}

export function demoData(entries) {
  const zero = Object.fromEntries(Object.keys(labels).map(k => [k, 0]));
  const total = es => (es.length ? localPreview({ events: es, questions: [] }).totals : { ...zero });
  const parties = new Map();
  for (const e of entries) {
    const role = ['credit_sale', 'customer_payment'].includes(e.kind)
      ? 'customer'
      : ['credit_purchase', 'supplier_payment'].includes(e.kind)
      ? 'supplier'
      : null;
    if (!role) continue;
    const key = role + '|' + e.party.toLowerCase();
    const p = parties.get(key) || {
      role,
      party: e.party,
      balance_paise: 0,
      last_activity: e.date,
      phone: '',
      note: '',
    };
    p.balance_paise += e.amount_paise * (e.kind.endsWith('payment') ? -1 : 1);
    p.last_activity = e.date > p.last_activity ? e.date : p.last_activity;
    parties.set(key, p);
  }
  const date = today();
  const end = new Date(date + 'T12:00:00Z');
  const series = Array.from({ length: 7 }, (_, i) => {
    const day = new Date(end.getTime() - (6 - i) * 86400000).toISOString().slice(0, 10);
    return { date: day, ...total(entries.filter(e => e.date === day)) };
  });
  const weekStart = daysAgo(6);
  const totals = total(entries);
  return {
    totals,
    operating_surplus_paise: totals.sales_paise - totals.expenses_paise,
    today: { ...total(entries.filter(e => e.date === date)), date },
    weekly: total(entries.filter(e => e.date >= weekStart)),
    entry_count: entries.length,
    series,
    recent: [...entries].reverse().slice(0, 5),
    parties: [...parties.values()].filter(p => p.balance_paise !== 0),
  };
}

export function appendDemo(entries, draft) {
  if (draft.questions.length || !draft.events.length) throw Error('Resolve draft questions first.');
  localPreview(draft);
  const next = [...entries];
  for (const e of draft.events) {
    if (e.kind.endsWith('payment')) {
      const role = e.kind === 'customer_payment' ? 'customer' : 'supplier';
      const balance =
        demoData(next).parties.find(p => p.role === role && p.party.toLowerCase() === e.party.toLowerCase())?.balance_paise || 0;
      if (e.amount_paise > balance) throw Error('Payment exceeds recorded outstanding balance.');
    }
    next.push({ ...e, id: crypto.randomUUID() });
  }
  return next;
}
