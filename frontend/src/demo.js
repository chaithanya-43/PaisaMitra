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
          type: 'expense_spike',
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

  const expenses = entries.filter(e => e.kind === 'expense');
  const breakdown = list => {
    const map = new Map();
    const grand = list.reduce((sum, e) => sum + e.amount_paise, 0);
    for (const e of list) {
      const label = (e.note || '').trim() || 'Uncategorized';
      const key = label.toLowerCase();
      const row = map.get(key) || { category: label, total_paise: 0, count: 0 };
      row.total_paise += e.amount_paise;
      row.count += 1;
      map.set(key, row);
    }
    return [...map.values()]
      .map(r => ({ ...r, share_percent: grand > 0 ? Math.round((r.total_paise / grand) * 1000) / 10 : 0 }))
      .sort((a, b) => b.total_paise - a.total_paise || a.category.localeCompare(b.category));
  };
  const highest_expense_categories = breakdown(expenses).slice(0, 5);
  const monthly_categories = breakdown(expenses.filter(e => e.date >= today().slice(0, 8) + '01'));
  const weekStart = daysAgo(6), prevStart = daysAgo(13), prevEnd = daysAgo(7);
  const cur = new Map(), prev = new Map(), names = new Map();
  for (const e of expenses) {
    const label = (e.note || '').trim() || 'Uncategorized';
    const key = label.toLowerCase();
    names.set(key, label);
    if (e.date >= weekStart) cur.set(key, (cur.get(key) || 0) + e.amount_paise);
    else if (e.date >= prevStart && e.date <= prevEnd) prev.set(key, (prev.get(key) || 0) + e.amount_paise);
  }
  const spending_trends = [...new Set([...cur.keys(), ...prev.keys()])]
    .map(key => {
      const current = cur.get(key) || 0, previous = prev.get(key) || 0, diff = current - previous;
      const pct = previous > 0 ? Math.round((diff / previous) * 1000) / 10 : current > 0 ? 100 : 0;
      return {
        category: names.get(key),
        current_7d_paise: current,
        previous_7d_paise: previous,
        change_paise: diff,
        change_percent: pct,
        direction: diff > 0 ? 'up' : diff < 0 ? 'down' : 'flat',
      };
    })
    .sort((a, b) => Math.abs(b.change_paise) - Math.abs(a.change_paise) || b.current_7d_paise - a.current_7d_paise);
  const surges = spending_trends
    .filter(t => t.previous_7d_paise > 0 && t.change_paise >= 10000 && t.current_7d_paise >= t.previous_7d_paise * 1.25)
    .map(t => ({
      type: 'category_surge',
      category: t.category,
      amount_paise: t.current_7d_paise,
      baseline_paise: t.previous_7d_paise,
      change_percent: t.change_percent,
      message: `7-day spending rose by ${t.change_percent}% compared to the prior week.`,
    }));
  const profit_leaks = [
    ...expense_flags,
    ...surges,
    ...recurring_expenses.map(r => ({
      type: 'recurring_cost',
      category: r.category,
      amount_paise: r.median_amount_paise,
      baseline_paise: r.median_amount_paise,
      message: `Recurring ~every ${r.median_interval_days} days across ${r.observations} dates.`,
    })),
  ];
  const fmt = paise => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(paise / 100);
  const recoverables = data.parties.filter(p => p.role === 'customer' && p.balance_paise > 0);
  const payables = data.parties.filter(p => p.role === 'supplier' && p.balance_paise > 0);
  const story = lang => {
    const parts = lang === 'te-IN'
      ? [`ఈ రోజు మీ వ్యాపారంలో నమోదైన అమ్మకాలు ${fmt(data.today.sales_paise)}, ఖర్చులు ${fmt(data.today.expenses_paise)}, నికర నగదు మార్పు ${fmt(data.today.cash_change_paise)}.`]
      : [`Today you recorded ${fmt(data.today.sales_paise)} in sales, ${fmt(data.today.expenses_paise)} in expenses, and ${fmt(data.today.cash_change_paise)} in net cash movement.`];
    if (recoverables.length) {
      const top = recoverables[0];
      parts.push(lang === 'te-IN'
        ? `రావలసిన ఉధార్ లో ${top.party} నుండి ${fmt(top.balance_paise)} అత్యధికంగా ఉంది.`
        : `Highest customer due is ${fmt(top.balance_paise)} from ${top.party}.`);
    } else {
      parts.push(lang === 'te-IN'
        ? 'ప్రస్తుతం కస్టమర్ల నుండి రావలసిన ఉధార్ బాకీలు లేవు.'
        : 'No customer udhaar dues are currently outstanding.');
    }
    if (profit_leaks.length) {
      parts.push(lang === 'te-IN'
        ? `గమనిక: '${profit_leaks[0].category}' ఖర్చులో అసాధారణ మార్పు కనిపించింది.`
        : `Attention: '${profit_leaks[0].category}' shows an unusual spending pattern.`);
    }
    return parts.join(' ');
  };

  return {
    today: data.today,
    totals: data.totals,
    weekly: data.weekly,
    operating_surplus_paise: data.totals.sales_paise - data.totals.expenses_paise,
    expense_flags,
    recurring_expenses,
    profit_leaks,
    spending_trends,
    highest_expense_categories,
    monthly_categories,
    recoverables,
    payables,
    history_days_with_entries: observed,
    forecast: observed >= 7
      ? {
          projected_7day_net_movement_paise: Math.round(net / 14) * 7,
          observed_days: observed,
          assumption: 'Illustrative recorded 14-day average continued for 7 days; not a guarantee.',
        }
      : null,
    daily_story: { 'te-IN': story('te-IN'), 'en-IN': story('en-IN') },
    limitations: 'Synthetic data and your temporary entries; no real forecasts or automatic actions.',
  };
}
