export const kinds=['cash_sale','credit_sale','cash_purchase','credit_purchase','expense','customer_payment','supplier_payment'];
export const partyKinds=['credit_sale','credit_purchase','customer_payment','supplier_payment'];
export const labels={sales_paise:'Sales',purchases_paise:'Purchases',expenses_paise:'Expenses',cash_change_paise:'Net cash movement',receivables_change_paise:'Change in receivables',payables_change_paise:'Change in payables'};
export const format=value=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(value/100);
export function money(value){
  if(!/^\d+(\.\d{1,2})?$/.test(value))throw Error('Enter rupees with at most two decimal places.');
  const [r,d='']=value.split('.'), p=Number(r)*100+Number(d.padEnd(2,'0'));
  if(!Number.isSafeInteger(p)||p<=0||p>100000000000)throw Error('Enter a positive amount within the supported range.');
  return p;
}
export const today=()=>{const p=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date()).map(x=>[x.type,x.value]));return p.year+'-'+p.month+'-'+p.day};
export function sampleDraft(){return {events:[{kind:'cash_sale',amount_paise:50000,date:today(),party:null,note:'Sample sale'},{kind:'expense',amount_paise:10000,date:today(),party:null,note:'Sample electricity'}],questions:[]}}
export function localPreview(draft){
  const t=Object.fromEntries(Object.keys(labels).map(k=>[k,0]));
  for(const e of draft.events){
    const a=e.amount_paise;if(!kinds.includes(e.kind)||!Number.isSafeInteger(a)||a<=0||a>100000000000||!/^\d{4}-\d{2}-\d{2}$/.test(e.date)||Number.isNaN(Date.parse(e.date))||new Date(e.date).toISOString().slice(0,10)!==e.date||(partyKinds.includes(e.kind)&&!e.party?.trim()))throw Error('Check transaction fields.');
    switch(e.kind){
    case 'cash_sale':t.sales_paise+=a;t.cash_change_paise+=a;break;
    case 'credit_sale':t.sales_paise+=a;t.receivables_change_paise+=a;break;
    case 'cash_purchase':t.purchases_paise+=a;t.cash_change_paise-=a;break;
    case 'credit_purchase':t.purchases_paise+=a;t.payables_change_paise+=a;break;
    case 'expense':t.expenses_paise+=a;t.cash_change_paise-=a;break;
    case 'customer_payment':t.cash_change_paise+=a;t.receivables_change_paise-=a;break;
    case 'supplier_payment':t.cash_change_paise-=a;t.payables_change_paise-=a;break;
    }
  }
  if(!draft.events.length&&!draft.questions.length)throw Error('Add a transaction.');
  return {status:draft.questions.length?'needs_clarification':'preview_only',saved:false,draft,totals:t};
}
export function summary(t,lang){
  const r=v=>(v/100).toFixed(2), s=r(t.sales_paise),e=r(t.expenses_paise),c=r(t.cash_change_paise);
  if(lang==='te-IN')return `ముసాయిదా అమ్మకాలు ${s} రూపాయలు. ఖర్చులు ${e} రూపాయలు. నగదు మార్పు ${c} రూపాయలు. ఇంకా సేవ్ చేయలేదు.`;
  if(lang==='hi-IN')return `ड्राफ्ट बिक्री ${s} रुपये। खर्च ${e} रुपये। नकद बदलाव ${c} रुपये। अभी सहेजा नहीं गया है।`;
  return `Draft sales ${s} rupees. Expenses ${e} rupees. Net cash change ${c} rupees. Not saved.`;
}
