import {test} from 'node:test';
import assert from 'node:assert/strict';
import {money,localPreview,sampleDraft,summary} from './ledger.js';
test('decimal money exact to paise',()=>{assert.equal(money('250.50'),25050);assert.equal(money('0.01'),1)});
test('reject bad or excessive amount',()=>{for(const v of ['0','-1','2.123','1e3','999999999999999999']) assert.throws(()=>money(v))});
test('sample totals',()=>{const x=localPreview(sampleDraft());assert.equal(x.totals.cash_change_paise,40000);assert.equal(x.saved,false)});
test('credit collection not revenue',()=>{const d=sampleDraft();d.events=[{...d.events[0],kind:'credit_sale',party:'A'},{...d.events[0],kind:'customer_payment',party:'A'}];const x=localPreview(d);assert.equal(x.totals.sales_paise,50000);assert.equal(x.totals.receivables_change_paise,0)});
test('invalid party and invalid date',()=>{const d=sampleDraft();d.events[0].kind='credit_sale';assert.throws(()=>localPreview(d));d.events[0].party='A';d.events[0].date='2026-02-30';assert.throws(()=>localPreview(d))});
test('spoken summary uses calculated amounts and no saved claim',()=>{assert.match(summary(localPreview(sampleDraft()).totals,'en-IN'),/400.00 rupees. Not saved/);});
