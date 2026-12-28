import {money,partyKinds,kinds,today,localPreview} from './ledger.js';
export function manualDraft(kind,amount,party,note=''){
 if(!kinds.includes(kind))throw Error('Choose a transaction type');
 const draft={events:[{kind,amount_paise:money(amount),party:party.trim()||null,note:note.trim(),date:today()}],questions:[]};
 if(partyKinds.includes(kind)&&!draft.events[0].party)throw Error('A name is required.');
 return localPreview(draft);
}
export function keypad(value,key){
 if(key==='←')return value.slice(0,-1);if(key==='C')return '';
 if(key==='.'&&value.includes('.'))return value;
 if(value.length>=13||/\.\d{2}$/.test(value))return value;
 return key==='.'&&!value?'0.':value+key;
}
export function canConfirm(result){return !!result?.draft?.events?.length&&!result.draft.questions.length;}
