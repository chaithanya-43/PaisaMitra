"""Deterministic, explainable insights. No financial advice or model guesses."""
from collections import defaultdict
from datetime import timedelta
from statistics import median
from fastapi import APIRouter, Depends
from pydantic import Field
from .contracts import StrictModel
from .ledger_store import owner,db,rows,balances,signed_totals,ist_today

router=APIRouter(prefix="/api/v1/insights",tags=["financial intelligence"])
def analyse(rs,now):
    # Exclude original entries that have an appended reversal and reversal entries.
    reversed_ids={r["reverse_of"] for r in rs if r["reverse_of"]}
    active=[r for r in rs if not r["reverse_of"] and r["id"] not in reversed_ids]
    expenses=[r for r in active if r["kind"]=="expense"]
    groups=defaultdict(list)
    for r in expenses:
        category=r["note"].strip().casefold()
        if category:groups[category].append(r)
    flags=[]; recurring=[]
    for k,items in groups.items():
        sorted_items=sorted(items,key=lambda r:(r["date"],r["created"],r["id"]))
        latest=sorted_items[-1]; prior=[i["amount_paise"] for i in sorted_items[:-1] if i["date"]<latest["date"]]
        if len(prior)>=3:
            typical=int(median(prior))
            if latest["amount_paise"]>=typical*2 and latest["amount_paise"]-typical>=10000:
                flags.append({"type":"expense_spike","category":k,"entry_id":latest["id"],"date":latest["date"],"amount_paise":latest["amount_paise"],"baseline_paise":typical,"comparison_count":len(prior),"message":"Expense at least twice its earlier same-note median; review whether expected."})
        dates=sorted({i["date"] for i in items})
        if len(dates)>=3:
            from datetime import date
            gaps=[(date.fromisoformat(b)-date.fromisoformat(a)).days for a,b in zip(dates,dates[1:])]
            interval=int(median(gaps))
            if interval>0 and all(abs(x-interval)<=max(2,interval*.25) for x in gaps):
                recurring.append({"category":k,"observations":len(dates),"median_interval_days":interval,"median_amount_paise":int(median([i["amount_paise"] for i in items])),"message":"Repeated expense pattern; confirm whether it is recurring."})
    parties=balances(rs)
    recoverables=sorted([p for p in parties if p["role"]=="customer" and p["balance_paise"]>0],key=lambda x:-x["balance_paise"])
    days=[]
    for i in range(13,-1,-1):
        d=(now-timedelta(days=i)).isoformat()
        subset=[r for r in rs if r["date"]==d]
        days.append({"date":d,"net":signed_totals(subset)["cash_change_paise"],"observed":bool(subset)})
    observed=sum(x["observed"] for x in days)
    forecast=None
    if observed>=7:
        # All calendar days included, observed or blank; blanks exclude actual unknown activity.
        average=round(sum(x["net"] for x in days)/14)
        forecast={"window_days":14,"observed_days":observed,"daily_average_paise":average,"projected_7day_net_movement_paise":average*7,"assumption":"Recorded 14-day cash movement average continues for seven calendar days. Blank days are treated as zero recorded movement. Not a bank balance or guaranteed prediction."}
    return {"expense_flags":flags,"recurring_expenses":recurring,"recoverables":recoverables,"forecast":forecast,"history_days_with_entries":observed,"totals":signed_totals(rs),"today":signed_totals([r for r in rs if r["date"]==now.isoformat()]),"limitations":"Depends on recorded entries; no bank feeds, automatic collections, profit or guaranteed savings."}
@router.get("")
def insights(a=Depends(owner)):
    with db() as c:rs=rows(c,a["id"])
    return analyse(rs,ist_today())
class Query(StrictModel):
    intent:str=Field(pattern=r"^(sales|cash|expenses|udhaar|suppliers|briefing)$")
@router.post("/query")
def query(req:Query,a=Depends(owner)):
    with db() as c:rs=rows(c,a["id"])
    report=analyse(rs,ist_today());t=report["totals"]
    values={"sales":("Recorded sales",t["sales_paise"]),"cash":("Net recorded cash movement",t["cash_change_paise"]),"expenses":("Recorded expenses",t["expenses_paise"]),"udhaar":("Outstanding customer receivables",t["receivables_change_paise"]),"suppliers":("Outstanding supplier payables",t["payables_change_paise"])}
    if req.intent=="briefing":
        return {"title":"Today's ledger briefing","totals":report["today"],"scope":"today","source":"Confirmed entries including reversals"}
    label,value=values[req.intent]
    return {"title":label,"amount_paise":value,"scope":"all time","source":"Confirmed entries including reversals"}
