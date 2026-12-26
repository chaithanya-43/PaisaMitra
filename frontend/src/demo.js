import {localPreview,labels,today} from './ledger.js';
export function demoData(entries){
 const zero=Object.fromEntries(Object.keys(labels).map(k=>[k,0]));
 const total=es=>es.length?localPreview({events:es,questions:[]}).totals:{...zero};
 const parties=new Map();
 for(const e of entries){const role=['credit_sale','customer_payment'].includes(e.kind)?'customer':['credit_purchase','supplier_payment'].includes(e.kind)?'supplier':null;if(!role)continue;const key=role+'|'+e.party.toLowerCase();const p=parties.get(key)||{role,party:e.party,balance_paise:0,last_activity:e.date};p.balance_paise+=e.amount_paise*(e.kind.endsWith('payment')?-1:1);p.last_activity=e.date>p.last_activity?e.date:p.last_activity;parties.set(key,p);}
 const date=today(), end=new Date(date+'T12:00:00Z');
 const series=Array.from({length:7},(_,i)=>{const day=new Date(end.getTime()-(6-i)*86400000).toISOString().slice(0,10);return {date:day,cash_change_paise:total(entries.filter(e=>e.date===day)).cash_change_paise}});
 return {totals:total(entries),today:{...total(entries.filter(e=>e.date===date)),date},entry_count:entries.length,series,recent:[...entries].reverse().slice(0,5),parties:[...parties.values()].filter(p=>p.balance_paise!==0)};
}
export function appendDemo(entries,draft){
 if(draft.questions.length||!draft.events.length)throw Error('Resolve draft questions first.');
 localPreview(draft);
 const next=[...entries];for(const e of draft.events){if(e.kind.endsWith('payment')){const role=e.kind==='customer_payment'?'customer':'supplier';const balance=demoData(next).parties.find(p=>p.role===role&&p.party.toLowerCase()===e.party.toLowerCase())?.balance_paise||0;if(e.amount_paise>balance)throw Error('Payment exceeds recorded outstanding balance.');}next.push({...e,id:crypto.randomUUID()});}
 return next;
}
