import test from 'node:test';
import assert from 'node:assert/strict';
import { webcrypto } from 'node:crypto';
import { demoData, appendDemo, demoInsights, initialDemoEntries, seedDemo } from './demo.js';
import { localPreview, money } from './ledger.js';
import { uiStrings, uiText } from './i18n.js';
import { languages } from './languages.js';

globalThis.crypto ??= webcrypto;

test('sample insights include explainable analytics parity fields', () => {
  const entries = initialDemoEntries();
  const report = demoInsights(entries);
  assert.ok(report.expense_flags.length >= 1);
  assert.ok(report.recurring_expenses.length >= 1);
  assert.ok(report.profit_leaks.some(leak => leak.type === 'expense_spike'));
  assert.ok(report.profit_leaks.some(leak => leak.type === 'recurring_cost'));
  assert.ok(report.profit_leaks.some(leak => leak.type === 'category_surge'));
  assert.equal(report.highest_expense_categories[0].category.toLowerCase(), 'diesel');
  const totalShare = report.highest_expense_categories.reduce((sum, c) => sum + c.share_percent, 0);
  assert.ok(totalShare <= 100.1 && totalShare >= 99.9, 'category shares add to 100%');
  const diesel = report.spending_trends.find(t => t.category.toLowerCase() === 'diesel');
  assert.equal(diesel.direction, 'up');
  assert.ok(diesel.current_7d_paise > diesel.previous_7d_paise);
  assert.ok(report.monthly_categories.length >= 1);
  assert.equal(report.operating_surplus_paise, report.totals.sales_paise - report.totals.expenses_paise);
  assert.match(report.daily_story['en-IN'], /Today you recorded/);
  assert.match(report.daily_story['te-IN'], /ఈ రోజు/);
  assert.equal(report.recoverables[0].party, 'Ramesh Traders');
  assert.equal(report.payables[0].party, 'Annapurna Wholesale');
});

test('sample data keeps supplier payables and receivables separate', () => {
  const data = demoData(initialDemoEntries());
  const ramesh = data.parties.find(p => p.party === 'Ramesh Traders');
  const annapurna = data.parties.find(p => p.party === 'Annapurna Wholesale');
  assert.equal(ramesh.balance_paise, 40000);
  assert.equal(annapurna.balance_paise, 15000);
});

test('sample mode blocks future dates and overpayments', () => {
  const future = '2999-01-01';
  assert.throws(() => appendDemo([], { events: [{ kind: 'cash_sale', amount_paise: 100, date: future, party: null, note: '' }], questions: [] }));
  assert.throws(() => appendDemo([], { events: [{ kind: 'customer_payment', amount_paise: 100, date: '2026-12-26', party: 'A', note: '' }], questions: [] }));
  assert.throws(() => appendDemo([], { events: [{ kind: 'cash_sale', amount_paise: 100, date: '2026-12-26', party: null, note: '' }], questions: ['Cash or credit?'] }));
});

test('seed demo is deterministic and supports analytics checks', () => {
  const first = seedDemo();
  const second = seedDemo();
  assert.deepEqual(first, second);
  const report = demoInsights(first);
  assert.equal(report.recoverables[0].balance_paise, 40000);
  assert.ok(report.spending_trends.length >= 1);
});

test('money parser rejects invalid savings targets and accepts paise precision', () => {
  assert.equal(money('2000'), 200000);
  assert.equal(money('0.01'), 1);
  for (const bad of ['0', '-5', '1e3', '12.345', '', 'abc']) assert.throws(() => money(bad));
});

test('all 11 languages are selectable and UI copy has English/Telugu parity', () => {
  assert.equal(languages.length, 11);
  const codes = languages.map(([code]) => code);
  assert.ok(codes.includes('te-IN') && codes.includes('en-IN'));
  const teKeys = Object.keys(uiStrings['te-IN']).sort();
  const enKeys = Object.keys(uiStrings['en-IN']).sort();
  assert.deepEqual(teKeys, enKeys);
  for (const key of teKeys) {
    if (key === 'nav') {
      assert.deepEqual(Object.keys(uiStrings['te-IN'].nav).sort(), Object.keys(uiStrings['en-IN'].nav).sort());
    } else {
      assert.ok(uiStrings['te-IN'][key].trim().length > 0, key);
      assert.ok(uiStrings['en-IN'][key].trim().length > 0, key);
    }
  }
  assert.equal(uiText('unknown-code'), uiStrings['en-IN']);
});

test('ledger preview totals handle all seven event kinds', () => {
  const draft = {
    events: [
      { kind: 'cash_sale', amount_paise: 1000, date: '2026-12-26', party: null, note: '' },
      { kind: 'credit_sale', amount_paise: 2000, date: '2026-12-26', party: 'A', note: '' },
      { kind: 'cash_purchase', amount_paise: 300, date: '2026-12-26', party: null, note: '' },
      { kind: 'credit_purchase', amount_paise: 400, date: '2026-12-26', party: 'B', note: '' },
      { kind: 'expense', amount_paise: 50, date: '2026-12-26', party: null, note: 'x' },
      { kind: 'customer_payment', amount_paise: 500, date: '2026-12-26', party: 'A', note: '' },
      { kind: 'supplier_payment', amount_paise: 100, date: '2026-12-26', party: 'B', note: '' },
    ],
    questions: [],
  };
  assert.deepEqual(localPreview(draft).totals, {
    sales_paise: 3000,
    purchases_paise: 700,
    expenses_paise: 50,
    cash_change_paise: 1050,
    receivables_change_paise: 1500,
    payables_change_paise: 300,
  });
});
