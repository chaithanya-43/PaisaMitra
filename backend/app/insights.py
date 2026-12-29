"""Deterministic, explainable insights, Ask PaisaMitra, and Smart Savings Coach.
No financial advice or fabricated model numbers."""
from collections import defaultdict
from datetime import date, timedelta
import os
import secrets
from statistics import median
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import Field
from .contracts import Language, StrictModel
from .ledger_store import owner, db, rows, balances, signed_totals, ist_today, active_rows
from .sarvam import Sarvam, ProviderError

router = APIRouter(prefix="/api/v1/insights", tags=["financial intelligence"])


def _fmt_inr(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    rupees = abs(paise) / 100
    return f"{sign}₹{rupees:,.2f}"


def _category_breakdown(expenses: list[dict]) -> list[dict]:
    totals: dict[str, dict] = {}
    grand = sum(e["amount_paise"] for e in expenses)
    for e in expenses:
        raw = (e.get("note") or "").strip()
        label = raw if raw else "Uncategorized"
        key = label.casefold()
        if key not in totals:
            totals[key] = {"category": label, "total_paise": 0, "count": 0}
        totals[key]["total_paise"] += e["amount_paise"]
        totals[key]["count"] += 1
    items = sorted(totals.values(), key=lambda x: (-x["total_paise"], x["category"].casefold()))
    for item in items:
        item["share_percent"] = round((item["total_paise"] / grand) * 100, 1) if grand > 0 else 0.0
    return items


def _build_daily_story(today_totals: dict, weekly_totals: dict, recoverables: list[dict], leaks: list[dict], lang: str) -> str:
    sales = _fmt_inr(today_totals["sales_paise"])
    expenses = _fmt_inr(today_totals["expenses_paise"])
    cash = _fmt_inr(today_totals["cash_change_paise"])
    if lang == "te-IN":
        parts = [f"ఈ రోజు మీ వ్యాపారంలో నమోదైన అమ్మకాలు {sales}, ఖర్చులు {expenses}, నికర నగదు మార్పు {cash}."]
        if recoverables:
            top = recoverables[0]
            parts.append(f"రావలసిన ఉధార్ లో {top['party']} నుండి {_fmt_inr(top['balance_paise'])} అత్యధికంగా ఉంది.")
        else:
            parts.append("ప్రస్తుతం కస్టమర్ల నుండి రావలసిన ఉధార్ బాకీలు లేవు.")
        if leaks:
            parts.append(f"గమనిక: '{leaks[0]['category']}' ఖర్చులో అసాధారణ మార్పు కనిపించింది.")
        return " ".join(parts)
    parts = [f"Today you recorded {sales} in sales, {expenses} in expenses, and {cash} in net cash movement."]
    if recoverables:
        top = recoverables[0]
        parts.append(f"Highest customer due is {_fmt_inr(top['balance_paise'])} from {top['party']}.")
    else:
        parts.append("No customer udhaar dues are currently outstanding.")
    if leaks:
        parts.append(f"Attention: '{leaks[0]['category']}' shows an unusual spending pattern.")
    return " ".join(parts)


def analyse(rs, now):
    # Exclude original entries that have an appended reversal and reversal entries.
    active = active_rows(rs)
    expenses = [r for r in active if r["kind"] == "expense"]
    groups = defaultdict(list)
    for r in expenses:
        category = (r.get("note") or "").strip().casefold()
        if category:
            groups[category].append(r)

    flags = []
    recurring = []
    for k, items in groups.items():
        sorted_items = sorted(items, key=lambda r: (r["date"], r["created"], r["id"]))
        latest = sorted_items[-1]
        prior = [i["amount_paise"] for i in sorted_items[:-1] if i["date"] < latest["date"]]
        if len(prior) >= 3:
            typical = int(median(prior))
            if latest["amount_paise"] >= typical * 2 and latest["amount_paise"] - typical >= 10000:
                flags.append({
                    "type": "expense_spike",
                    "category": k,
                    "entry_id": latest["id"],
                    "date": latest["date"],
                    "amount_paise": latest["amount_paise"],
                    "baseline_paise": typical,
                    "comparison_count": len(prior),
                    "message": "Expense at least twice its earlier same-note median; review whether expected.",
                })
        dates = sorted({i["date"] for i in items})
        if len(dates) >= 3:
            gaps = [(date.fromisoformat(b) - date.fromisoformat(a)).days for a, b in zip(dates, dates[1:])]
            interval = int(median(gaps))
            if interval > 0 and all(abs(x - interval) <= max(2, interval * 0.25) for x in gaps):
                recurring.append({
                    "category": k,
                    "observations": len(dates),
                    "median_interval_days": interval,
                    "median_amount_paise": int(median([i["amount_paise"] for i in items])),
                    "message": "Repeated expense pattern; confirm whether it is recurring.",
                })

    parties = balances(rs)
    recoverables = sorted([p for p in parties if p["role"] == "customer" and p["balance_paise"] > 0], key=lambda x: -x["balance_paise"])
    payables = sorted([p for p in parties if p["role"] == "supplier" and p["balance_paise"] > 0], key=lambda x: -x["balance_paise"])

    days = []
    for i in range(13, -1, -1):
        d = (now - timedelta(days=i)).isoformat()
        subset = [r for r in active if r["date"] == d]
        days.append({"date": d, "net": signed_totals(subset)["cash_change_paise"], "observed": bool(subset)})
    observed = sum(x["observed"] for x in days)
    forecast = None
    if observed >= 7:
        # All calendar days included, observed or blank; blanks exclude actual unknown activity.
        average = round(sum(x["net"] for x in days) / 14)
        forecast = {
            "window_days": 14,
            "observed_days": observed,
            "daily_average_paise": average,
            "projected_7day_net_movement_paise": average * 7,
            "assumption": "Recorded 14-day cash movement average continues for seven calendar days. Blank days are treated as zero recorded movement. Not a bank balance or guaranteed prediction.",
        }

    # Weekly & monthly category analytics
    week_start = (now - timedelta(days=6)).isoformat()
    prev_week_start = (now - timedelta(days=13)).isoformat()
    prev_week_end = (now - timedelta(days=7)).isoformat()
    month_start = now.replace(day=1).isoformat()

    today_totals = signed_totals([r for r in active if r["date"] == now.isoformat()])
    weekly_totals = signed_totals([r for r in active if r["date"] >= week_start])
    monthly_expenses = [e for e in expenses if e["date"] >= month_start]
    all_categories = _category_breakdown(expenses)
    monthly_categories = _category_breakdown(monthly_expenses)

    # Week-over-week category comparison
    cur_7d: dict[str, int] = defaultdict(int)
    prev_7d: dict[str, int] = defaultdict(int)
    display_names: dict[str, str] = {}
    for e in expenses:
        lbl = (e.get("note") or "").strip() or "Uncategorized"
        key = lbl.casefold()
        display_names.setdefault(key, lbl)
        if e["date"] >= week_start:
            cur_7d[key] += e["amount_paise"]
        elif prev_week_start <= e["date"] <= prev_week_end:
            prev_7d[key] += e["amount_paise"]

    spending_trends = []
    surges = []
    for key in sorted(set(cur_7d) | set(prev_7d)):
        cur_val = cur_7d[key]
        prev_val = prev_7d[key]
        diff = cur_val - prev_val
        pct = round((diff / prev_val) * 100, 1) if prev_val > 0 else (100.0 if cur_val > 0 else 0.0)
        direction = "up" if diff > 0 else ("down" if diff < 0 else "flat")
        spending_trends.append({
            "category": display_names[key],
            "current_7d_paise": cur_val,
            "previous_7d_paise": prev_val,
            "change_paise": diff,
            "change_percent": pct,
            "direction": direction,
        })
        if prev_val > 0 and diff >= 10000 and cur_val >= prev_val * 1.25:
            surges.append({
                "type": "category_surge",
                "category": display_names[key],
                "amount_paise": cur_val,
                "baseline_paise": prev_val,
                "change_percent": pct,
                "message": f"7-day spending rose by {pct}% compared to the prior week.",
            })
    spending_trends.sort(key=lambda x: (-abs(x["change_paise"]), -x["current_7d_paise"]))

    profit_leaks = list(flags) + surges + [
        {
            "type": "recurring_cost",
            "category": r["category"],
            "amount_paise": r["median_amount_paise"],
            "baseline_paise": r["median_amount_paise"],
            "message": f"Recurring ~every {r['median_interval_days']} days across {r['observations']} dates.",
        }
        for r in recurring
    ]

    totals = signed_totals(rs)
    return {
        "expense_flags": flags,
        "recurring_expenses": recurring,
        "profit_leaks": profit_leaks,
        "spending_trends": spending_trends,
        "highest_expense_categories": all_categories[:5],
        "monthly_categories": monthly_categories,
        "recoverables": recoverables,
        "payables": payables,
        "forecast": forecast,
        "history_days_with_entries": observed,
        "totals": totals,
        "operating_surplus_paise": totals["sales_paise"] - totals["expenses_paise"],
        "today": today_totals,
        "weekly": weekly_totals,
        "daily_story": {
            "te-IN": _build_daily_story(today_totals, weekly_totals, recoverables, profit_leaks, "te-IN"),
            "en-IN": _build_daily_story(today_totals, weekly_totals, recoverables, profit_leaks, "en-IN"),
        },
        "limitations": "Depends on recorded entries; no bank feeds, automatic collections, profit or guaranteed savings.",
    }


@router.get("")
def insights(a=Depends(owner)):
    with db() as c:
        rs = rows(c, a["id"])
    return analyse(rs, ist_today())


class Query(StrictModel):
    intent: str = Field(pattern=r"^(sales|cash|expenses|udhaar|suppliers|briefing|today_income|weekly_expenses|highest_category|monthly_categories|operating_surplus)$")


@router.post("/query")
def query(req: Query, a=Depends(owner)):
    with db() as c:
        rs = rows(c, a["id"])
    report = analyse(rs, ist_today())
    t = report["totals"]
    values = {
        "sales": ("Recorded sales", t["sales_paise"], "all time"),
        "cash": ("Net recorded cash movement", t["cash_change_paise"], "all time"),
        "expenses": ("Recorded expenses", t["expenses_paise"], "all time"),
        "udhaar": ("Outstanding customer receivables", t["receivables_change_paise"], "all time"),
        "suppliers": ("Outstanding supplier payables", t["payables_change_paise"], "all time"),
        "today_income": ("Today's recorded sales", report["today"]["sales_paise"], "today"),
        "weekly_expenses": ("Last 7 days expenses", report["weekly"]["expenses_paise"], "last 7 days"),
        "operating_surplus": ("Operating surplus (sales minus expenses)", report["operating_surplus_paise"], "all time"),
    }
    if req.intent == "briefing":
        return {"title": "Today's ledger briefing", "totals": report["today"], "scope": "today", "source": "Confirmed entries"}
    if req.intent == "highest_category":
        top = report["highest_expense_categories"][:3]
        return {"title": "Highest expense categories", "items": top, "scope": "all time", "source": "Confirmed expenses"}
    if req.intent == "monthly_categories":
        return {"title": "This month's category expenses", "items": report["monthly_categories"], "scope": "this month", "source": "Confirmed expenses"}
    label, value, scope = values[req.intent]
    return {"title": label, "amount_paise": value, "scope": scope, "source": "Confirmed entries including reversals"}


class AskRequest(StrictModel):
    question: str = Field(min_length=1, max_length=300)
    language: Language = Language.TELUGU


def _match_question(question: str, report: dict) -> tuple[str, dict | None]:
    q = question.casefold()
    # Check specific customer/supplier name match first
    for p in report["recoverables"] + report["payables"]:
        if p["party"].strip().casefold() in q:
            return ("party_due", p)

    # Bilingual deterministic keyword rules (Telugu + English)
    if any(w in q for w in ("today", "daily", "ఈ రోజు", "ఈరోజు", "నేడు", "దినసరి")):
        if any(w in q for w in ("expense", "spent", "ఖర్చు", "ఖర్చులు")):
            return ("today_expenses", None)
        if any(w in q for w in ("story", "briefing", "summary", "కథ", "సారాంశం", "వివరాలు")):
            return ("briefing", None)
        return ("today_income", None)
    if any(w in q for w in ("week", "7 day", "వారం", "వారపు")):
        if any(w in q for w in ("sale", "income", "అమ్మక", "ఆదాయం")):
            return ("weekly_sales", None)
        return ("weekly_expenses", None)
    if any(w in q for w in ("month", "నెల", "ఈ నెల")):
        return ("monthly_categories", None)
    if any(w in q for w in ("highest", "top", "most", "maximum", "ఎక్కువ", "గరిష్ట")):
        return ("highest_category", None)
    if any(w in q for w in ("udhaar", "due", "owe", "receivable", "customer", "అప్పు", "బాకీ", "కస్టమర్", "రావలసిన")):
        return ("udhaar", None)
    if any(w in q for w in ("supplier", "payable", "vendor", "సప్లయర్", "చెల్లించాల్సిన")):
        return ("suppliers", None)
    if any(w in q for w in ("surplus", "profit", "margin", "మిగులు", "లాభం")):
        return ("operating_surplus", None)
    if any(w in q for w in ("cash", "balance", "నగదు")):
        return ("cash", None)
    if any(w in q for w in ("expense", "spend", "ఖర్చు")):
        return ("expenses", None)
    if any(w in q for w in ("sale", "income", "revenue", "అమ్మక", "ఆదాయం")):
        return ("sales", None)
    if any(w in q for w in ("story", "briefing", "summary", "కథ", "సారాంశం")):
        return ("briefing", None)
    return ("unknown", None)


def _ai_fallback_allowed(x_demo_access: str | None) -> bool:
    """Allow the optional AI intent fallback locally, or publicly only with the private demo access code."""
    if os.getenv("PAISAMITRA_PUBLIC", "") != "1":
        return True
    code = os.getenv("PAISAMITRA_DEMO_ACCESS", "")
    return len(code) >= 16 and bool(x_demo_access) and secrets.compare_digest(code.encode(), x_demo_access.encode())


@router.post("/ask")
def ask_paisamitra(req: AskRequest, a=Depends(owner), x_demo_access: str | None = Header(default=None)):
    with db() as c:
        rs = rows(c, a["id"])
    now = ist_today()
    report = analyse(rs, now)
    lang = req.language.value
    intent, matched_party = _match_question(req.question, report)
    if intent == "unknown":
        ai = Sarvam()
        if ai.key and _ai_fallback_allowed(x_demo_access):
            try:
                all_parties = report["recoverables"] + report["payables"]
                ai_intent, ai_party = ai.classify_question(req.question, [p["party"] for p in all_parties])
                if ai_intent == "party_due" and ai_party:
                    found = next((p for p in all_parties if p["party"].strip().casefold() == ai_party.strip().casefold()), None)
                    if found:
                        intent, matched_party = "party_due", found
                elif ai_intent != "unknown":
                    intent = ai_intent
            except ProviderError:
                pass

    if intent == "party_due" and matched_party:
        amt = _fmt_inr(matched_party["balance_paise"])
        role_te = "కస్టమర్" if matched_party["role"] == "customer" else "సప్లయర్"
        text = (
            f"{matched_party['party']} ({role_te}) బాకీ మొత్తం {amt}."
            if lang == "te-IN"
            else f"{matched_party['party']} ({matched_party['role']}) has an outstanding balance of {amt}."
        )
        return {"matched_intent": intent, "title": matched_party["party"], "answer_text": text, "amount_paise": matched_party["balance_paise"], "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "today_income":
        amt = report["today"]["sales_paise"]
        text = f"ఈ రోజు నమోదైన అమ్మకాలు {_fmt_inr(amt)}." if lang == "te-IN" else f"Today's recorded sales total {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Today's sales", "answer_text": text, "amount_paise": amt, "scope": "today", "source": "Confirmed ledger entries"}

    if intent == "today_expenses":
        amt = report["today"]["expenses_paise"]
        text = f"ఈ రోజు నమోదైన ఖర్చులు {_fmt_inr(amt)}." if lang == "te-IN" else f"Today's recorded expenses total {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Today's expenses", "answer_text": text, "amount_paise": amt, "scope": "today", "source": "Confirmed ledger entries"}

    if intent == "weekly_expenses":
        amt = report["weekly"]["expenses_paise"]
        text = f"గత 7 రోజులలో నమోదైన ఖర్చులు {_fmt_inr(amt)}." if lang == "te-IN" else f"Expenses over the last 7 days total {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Last 7 days expenses", "answer_text": text, "amount_paise": amt, "scope": "last 7 days", "source": "Confirmed ledger entries"}

    if intent == "weekly_sales":
        amt = report["weekly"]["sales_paise"]
        text = f"గత 7 రోజులలో నమోదైన అమ్మకాలు {_fmt_inr(amt)}." if lang == "te-IN" else f"Sales over the last 7 days total {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Last 7 days sales", "answer_text": text, "amount_paise": amt, "scope": "last 7 days", "source": "Confirmed ledger entries"}

    if intent == "monthly_categories":
        cats = report["monthly_categories"]
        if not cats:
            text = "ఈ నెలలో ఇంకా ఖర్చులు నమోదు కాలేదు." if lang == "te-IN" else "No expenses have been recorded this month yet."
        else:
            joined = ", ".join(f"{c['category']}: {_fmt_inr(c['total_paise'])}" for c in cats[:5])
            text = f"ఈ నెల వర్గాల వారీగా ఖర్చులు — {joined}." if lang == "te-IN" else f"This month's expenses by category: {joined}."
        return {"matched_intent": intent, "title": "Monthly category expenses", "answer_text": text, "items": cats, "scope": "this month", "source": "Confirmed expenses"}

    if intent == "highest_category":
        cats = report["highest_expense_categories"]
        if not cats:
            text = "ఇంకా ఖర్చుల వివరాలు నమోదు కాలేదు." if lang == "te-IN" else "No expense categories recorded yet."
        else:
            top = cats[0]
            text = (
                f"అత్యధిక ఖర్చు వర్గం '{top['category']}' ({_fmt_inr(top['total_paise'])}, మొత్తం ఖర్చులలో {top['share_percent']}%)."
                if lang == "te-IN"
                else f"Highest expense category is '{top['category']}' at {_fmt_inr(top['total_paise'])} ({top['share_percent']}% of expenses)."
            )
        return {"matched_intent": intent, "title": "Highest expense category", "answer_text": text, "items": cats[:3], "scope": "all time", "source": "Confirmed expenses"}

    if intent == "udhaar":
        amt = report["totals"]["receivables_change_paise"]
        top = report["recoverables"][:3]
        if lang == "te-IN":
            extra = " (" + ", ".join(f"{p['party']}: {_fmt_inr(p['balance_paise'])}" for p in top) + ")" if top else ""
            text = f"కస్టమర్ల నుండి రావలసిన మొత్తం ఉధార్ {_fmt_inr(amt)}{extra}."
        else:
            extra = " (" + ", ".join(f"{p['party']}: {_fmt_inr(p['balance_paise'])}" for p in top) + ")" if top else ""
            text = f"Total customer dues outstanding: {_fmt_inr(amt)}{extra}."
        return {"matched_intent": intent, "title": "Customer dues", "answer_text": text, "amount_paise": amt, "items": top, "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "suppliers":
        amt = report["totals"]["payables_change_paise"]
        text = f"సప్లయర్లకు చెల్లించాల్సిన మొత్తం {_fmt_inr(amt)}." if lang == "te-IN" else f"Total supplier payables outstanding: {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Supplier payables", "answer_text": text, "amount_paise": amt, "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "operating_surplus":
        amt = report["operating_surplus_paise"]
        text = f"మొత్తం ఆపరేటింగ్ మిగులు (అమ్మకాలు − ఖర్చులు) {_fmt_inr(amt)}." if lang == "te-IN" else f"Operating surplus (sales minus recorded expenses) is {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Operating surplus", "answer_text": text, "amount_paise": amt, "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "cash":
        amt = report["totals"]["cash_change_paise"]
        text = f"మొత్తం నికర నగదు మార్పు {_fmt_inr(amt)}." if lang == "te-IN" else f"Net recorded cash movement is {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Net cash movement", "answer_text": text, "amount_paise": amt, "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "expenses":
        amt = report["totals"]["expenses_paise"]
        text = f"మొత్తం నమోదైన ఖర్చులు {_fmt_inr(amt)}." if lang == "te-IN" else f"Total recorded expenses are {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Total expenses", "answer_text": text, "amount_paise": amt, "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "sales":
        amt = report["totals"]["sales_paise"]
        text = f"మొత్తం నమోదైన అమ్మకాలు {_fmt_inr(amt)}." if lang == "te-IN" else f"Total recorded sales are {_fmt_inr(amt)}."
        return {"matched_intent": intent, "title": "Total sales", "answer_text": text, "amount_paise": amt, "scope": "all time", "source": "Confirmed ledger entries"}

    if intent == "briefing":
        key = "te-IN" if lang == "te-IN" else "en-IN"
        return {"matched_intent": intent, "title": "Daily Money Story", "answer_text": report["daily_story"][key], "totals": report["today"], "scope": "today", "source": "Confirmed ledger entries"}

    help_text = (
        "ఈ ప్రశ్నను స్పష్టంగా అర్థం చేసుకోలేకపోయాను. 'ఈ రోజు ఆదాయం', 'వారపు ఖర్చులు', 'నెలవారీ ఖర్చులు', 'అత్యధిక ఖర్చు వర్గం', లేదా 'కస్టమర్ బాకీలు' గురించి అడగండి."
        if lang == "te-IN"
        else "I couldn't map that question to a supported ledger metric. Try asking about today's income, weekly expenses, monthly category expenses, highest expense category, or customer dues."
    )
    return {"matched_intent": "unknown", "title": "Try a ledger question", "answer_text": help_text, "scope": "none", "source": "Deterministic query matcher"}


# --- Smart Savings Coach ---
class GoalCreate(StrictModel):
    title: str = Field(min_length=1, max_length=120)
    period: str = Field(pattern=r"^(weekly|monthly)$")
    target_paise: int = Field(strict=True, gt=0, le=100_000_000_000)


def _coach_suggestions(report: dict) -> list[dict]:
    suggestions = []
    for trend in report["spending_trends"]:
        if trend["direction"] == "up" and trend["change_paise"] >= 5000:
            suggestions.append({
                "category": trend["category"],
                "te": f"గత వారంతో పోలిస్తే '{trend['category']}' ఖర్చు {_fmt_inr(trend['change_paise'])} పెరిగింది. ఈ వర్గాన్ని పరిశీలించండి.",
                "en": f"'{trend['category']}' rose by {_fmt_inr(trend['change_paise'])} vs. the prior 7 days; review discretionary items here.",
            })
    if not suggestions and report["highest_expense_categories"]:
        top = report["highest_expense_categories"][0]
        ten_pct = max(100, round(top["total_paise"] * 0.1))
        suggestions.append({
            "category": top["category"],
            "te": f"మీ అత్యధిక ఖర్చు '{top['category']}' ({_fmt_inr(top['total_paise'])}). ఇందులో 10% తగ్గిస్తే సుమారు {_fmt_inr(ten_pct)} ఆదా చేయవచ్చు.",
            "en": f"Your largest expense is '{top['category']}' ({_fmt_inr(top['total_paise'])}). Trimming 10% would free about {_fmt_inr(ten_pct)}.",
        })
    if report["recoverables"]:
        top_due = report["recoverables"][0]
        suggestions.append({
            "category": "Udhaar recovery",
            "te": f"{top_due['party']} నుండి {_fmt_inr(top_due['balance_paise'])} వసూలు చేయడం వల్ల మీ పొదుపు లక్ష్యం త్వరగా చేరుకోవచ్చు.",
            "en": f"Collecting {_fmt_inr(top_due['balance_paise'])} due from {top_due['party']} directly boosts your cash towards your goal.",
        })
    return suggestions[:4]


def _goals_view(c, uid: str, rs: list[dict], now: date) -> dict:
    active = active_rows(rs)
    week_start = (now - timedelta(days=6)).isoformat()
    month_start = now.replace(day=1).isoformat()
    weekly_cash = signed_totals([r for r in active if r["date"] >= week_start])["cash_change_paise"]
    monthly_cash = signed_totals([r for r in active if r["date"] >= month_start])["cash_change_paise"]
    report = analyse(rs, now)

    goal_rows = c.execute(
        "SELECT id,title,period,target_paise,created_date FROM savings_goals WHERE account_id=? AND active=1 ORDER BY created_date DESC, id DESC",
        (uid,),
    ).fetchall()
    goals = []
    for g in goal_rows:
        actual = weekly_cash if g["period"] == "weekly" else monthly_cash
        pct = round(max(0.0, min(100.0, (actual / g["target_paise"]) * 100)), 1)
        remaining = max(0, g["target_paise"] - max(0, actual))
        status = "achieved" if actual >= g["target_paise"] else ("negative_cash" if actual < 0 else "in_progress")
        goals.append({
            "id": g["id"],
            "title": g["title"],
            "period": g["period"],
            "target_paise": g["target_paise"],
            "actual_cash_paise": actual,
            "remaining_paise": remaining,
            "percent": pct,
            "status": status,
            "created_date": g["created_date"],
        })
    return {"goals": goals, "suggestions": _coach_suggestions(report), "weekly_cash_paise": weekly_cash, "monthly_cash_paise": monthly_cash}


@router.get("/goals")
def list_goals(a=Depends(owner)):
    with db() as c:
        rs = rows(c, a["id"])
        return _goals_view(c, a["id"], rs, ist_today())


@router.post("/goals", status_code=201)
def create_goal(req: GoalCreate, a=Depends(owner)):
    gid = secrets.token_hex(16)
    now = ist_today()
    with db() as c:
        c.execute(
            "INSERT INTO savings_goals VALUES(?,?,?,?,?,?,1)",
            (gid, a["id"], req.title, req.period, req.target_paise, now.isoformat()),
        )
        rs = rows(c, a["id"])
        return _goals_view(c, a["id"], rs, now)


@router.delete("/goals/{goal_id}")
def delete_goal(goal_id: str, a=Depends(owner)):
    with db() as c:
        cur = c.execute("DELETE FROM savings_goals WHERE id=? AND account_id=?", (goal_id, a["id"]))
        if cur.rowcount == 0:
            raise HTTPException(404, "Savings goal not found")
        rs = rows(c, a["id"])
        return _goals_view(c, a["id"], rs, ist_today())
