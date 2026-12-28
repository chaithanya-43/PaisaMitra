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
  if (draft.events.some(e => e.date > today())) throw Error('Future transactions are not allowed.');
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

export function seedDemo() {
  const date = i => daysAgo(i);
  const sales = Array.from({ length: 10 }, (_, i) => ({
    id: 'sample-sale-' + i,
    kind: 'cash_sale',
    amount_paise: (250 + i * 25) * 100,
    date: date(i),
    party: null,
    note: 'Illustrative sale',
  }));
  const expenses = [0, 3, 6, 9].map((i, index) => ({
    id: 'sample-expense-' + i,
    kind: 'expense',
    amount_paise: (index === 0 ? 350 : 100) * 100,
    date: date(i),
    party: null,
    note: 'electricity',
  }));
  return [
    ...sales.reverse(),
    ...expenses.reverse(),
    {
      id: 'sample-credit',
      kind: 'credit_sale',
      amount_paise: 40000,
      date: date(1),
      party: 'Sample customer',
      note: 'Synthetic credit',
    },
  ];
}

export function demoInsights(entries) {
  const data = demoData(entries);
  const groups = new Map();
  for (const entry of entries.filter(e => e.kind === 'expense' && e.note.trim())) {
    const category = entry.note.trim().toLowerCase();
    groups.set(category, [...(groups.get(category) || []), entry]);
  }
  const median = values => {
    const sorted = [...values].sort((a, b) => a - b);
    const middle = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[middle] : Math.floor((sorted[middle - 1] + sorted[middle]) / 2);
  };
  const expense_flags = [];
  const recurring_expenses = [];
  for (const [category, items] of groups) {
    const sorted = [...items].sort((a, b) => a.date.localeCompare(b.date));
    const latest = sorted.at(-1);
    const prior = sorted.filter(e => e.date < latest.date).map(e => e.amount_paise);
    if (prior.length >= 3) {
      const typical = median(prior);
      if (latest.amount_paise >= 2 * typical && latest.amount_paise - typical >= 10000) {
        expense_flags.push({
          category,
          entry_id: latest.id,
          amount_paise: latest.amount_paise,
          baseline_paise: typical,
          comparison_count: prior.length,
          message: 'Synthetic sample: review this expense against earlier same-note records.',
        });
      }
    }
    const dates = [...new Set(sorted.map(e => e.date))];
    if (dates.length >= 3) {
      const gaps = dates.slice(1).map((value, i) => (Date.parse(value) - Date.parse(dates[i])) / 86400000);
      const interval = median(gaps);
      if (interval > 0 && gaps.every(gap => Math.abs(gap - interval) <= Math.max(2, interval * 0.25))) {
        recurring_expenses.push({
          category,
          observations: dates.length,
          median_interval_days: interval,
          median_amount_paise: median(sorted.map(e => e.amount_paise)),
          message: 'Synthetic sample: repeated expense pattern; confirm recurrence.',
        });
      }
    }
  }
  const recentDates = Array.from({ length: 14 }, (_, i) => daysAgo(i));
  const subset = entries.filter(e => recentDates.includes(e.date));
  const observed = new Set(subset.map(e => e.date)).size;
  const net = subset.length ? localPreview({ events: subset, questions: [] }).totals.cash_change_paise : 0;
  return {
    today: data.today,
    totals: data.totals,
    expense_flags,
    recurring_expenses,
    recoverables: data.parties.filter(p => p.role === 'customer' && p.balance_paise > 0),
    history_days_with_entries: observed,
    forecast: observed >= 7
      ? {
          projected_7day_net_movement_paise: Math.round(net / 14) * 7,
          observed_days: observed,
          assumption: 'Illustrative recorded 14-day average continued for 7 days; not a guarantee.',
        }
      : null,
    limitations: 'Synthetic data and your temporary entries; no real forecasts or automatic actions.',
  };
}
