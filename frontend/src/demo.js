import {localPreview,labels,today} from './ledger.js';
export function demoData(entries){
 const zero=Object.fromEntries(Object.keys(labels).map(k=>[k,0]));
 const total=es=>es.length?localPreview({events:es,questions:[]}).totals:{...zero};
 const parties=new Map();
 for(const e of entries){const role=['credit_sale','customer_payment'].includes(e.kind)?'customer':['credit_purchase','supplier_payment'].includes(e.kind)?'supplier':null;if(!role)continue;const key=role+'|'+e.party.trim().toLowerCase();const p=parties.get(key)||{role,party:e.party,balance_paise:0,last_activity:e.date};p.balance_paise+=e.amount_paise*(e.kind.endsWith('payment')?-1:1);p.last_activity=e.date>p.last_activity?e.date:p.last_activity;parties.set(key,p);}
 const date=today(), end=new Date(date+'T12:00:00Z');
 const series=Array.from({length:7},(_,i)=>{const day=new Date(end.getTime()-(6-i)*86400000).toISOString().slice(0,10);return {date:day,cash_change_paise:total(entries.filter(e=>e.date===day)).cash_change_paise}});
 return {totals:total(entries),today:{...total(entries.filter(e=>e.date===date)),date},entry_count:entries.length,series,recent:[...entries].reverse().slice(0,5),parties:[...parties.values()].filter(p=>p.balance_paise!==0)};
}
export function appendDemo(entries,draft){
 if(draft.questions.length||!draft.events.length)throw Error('Resolve draft questions first.');
 localPreview(draft);
 if(draft.events.some(e=>e.date>today()))throw Error("Future transactions are not allowed.");
 const next=[...entries];for(const e of draft.events){if(e.kind.endsWith('payment')){const role=e.kind==='customer_payment'?'customer':'supplier';const balance=demoData(next).parties.find(p=>p.role===role&&p.party.trim().toLowerCase()===e.party.trim().toLowerCase())?.balance_paise||0;if(e.amount_paise>balance)throw Error('Payment exceeds recorded outstanding balance.');}next.push({...e,id:crypto.randomUUID()});}
 return next;
}

export function seedDemo(){
 const now=new Date(today()+'T12:00:00Z');
 const date=i=>new Date(now.getTime()-i*86400000).toISOString().slice(0,10);
 const base=Array.from({length:10},(_,i)=>({id:'sample-sale-'+i,kind:'cash_sale',amount_paise:(250+i*25)*100,date:date(i),party:null,note:'Illustrative sale'}));
 const costs=[0,3,6,9].map((i,j)=>({id:'sample-expense-'+i,kind:'expense',amount_paise:(j===0?350:100)*100,date:date(i),party:null,note:'electricity'}));
 return [...base.reverse(),...costs.reverse(),{id:'sample-credit',kind:'credit_sale',amount_paise:40000,date:date(1),party:'Sample customer',note:'Synthetic credit'}];
}
export function demoInsights(entries){
 const d=demoData(entries),groups=new Map();
 for(const e of entries.filter(x=>x.kind==='expense'&&x.note.trim())){const k=e.note.trim().toLowerCase();groups.set(k,[...(groups.get(k)||[]),e]);}
 const median=arr=>{const a=[...arr].sort((x,y)=>x-y);return a.length%2?a[(a.length-1)/2]:Math.floor((a[a.length/2-1]+a[a.length/2])/2)};
 const expense_flags=[],recurring_expenses=[];
 for(const [category,items] of groups){const sorted=[...items].sort((a,b)=>a.date.localeCompare(b.date));const latest=sorted.at(-1),prior=sorted.filter(e=>e.date<latest.date).map(e=>e.amount_paise);
 if(prior.length>=3){const typical=median(prior);if(latest.amount_paise>=2*typical&&latest.amount_paise-typical>=10000)expense_flags.push({category,entry_id:latest.id,amount_paise:latest.amount_paise,baseline_paise:typical,comparison_count:prior.length,message:'Synthetic sample: review this expense against earlier same-note records.'});}
 const dates=[...new Set(sorted.map(e=>e.date))];if(dates.length>=3){const gaps=dates.slice(1).map((v,i)=>(Date.parse(v)-Date.parse(dates[i]))/86400000);const interval=median(gaps);if(interval>0&&gaps.every(x=>Math.abs(x-interval)<=Math.max(2,interval*.25)))recurring_expenses.push({category,observations:dates.length,median_interval_days:interval,median_amount_paise:median(sorted.map(e=>e.amount_paise)),message:'Synthetic sample: repeated expense pattern; confirm recurrence.'});}}
 const end=new Date(today()+'T12:00:00Z'),days=Array.from({length:14},(_,i)=>new Date(end.getTime()-i*86400000).toISOString().slice(0,10));
 const subset=entries.filter(e=>days.includes(e.date)),observed=new Set(subset.map(e=>e.date)).size;
 const net=subset.length?localPreview({events:subset,questions:[]}).totals.cash_change_paise:0;
 return {today:d.today,totals:d.totals,expense_flags,recurring_expenses,recoverables:d.parties.filter(p=>p.role==='customer'&&p.balance_paise>0),history_days_with_entries:observed,forecast:observed>=7?{projected_7day_net_movement_paise:Math.round(net/14)*7,observed_days:observed,assumption:'Illustrative recorded 14-day average continued for 7 days; not a guarantee.'}:null,limitations:'Synthetic data and your temporary entries; no real forecasts or automatic actions.'};
}
