from datetime import date
from enum import Enum
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class Language(str, Enum):
    TELUGU = "te-IN"
    HINDI = "hi-IN"
    TAMIL = "ta-IN"
    KANNADA = "kn-IN"
    MALAYALAM = "ml-IN"
    BENGALI = "bn-IN"
    MARATHI = "mr-IN"
    GUJARATI = "gu-IN"
    ODIA = "od-IN"
    PUNJABI = "pa-IN"
    ENGLISH = "en-IN"

class Kind(str, Enum):
    CASH_SALE = "cash_sale"
    CREDIT_SALE = "credit_sale"
    CASH_PURCHASE = "cash_purchase"
    CREDIT_PURCHASE = "credit_purchase"
    EXPENSE = "expense"
    CUSTOMER_PAYMENT = "customer_payment"
    SUPPLIER_PAYMENT = "supplier_payment"

Money = Annotated[int, Field(strict=True, gt=0, le=100_000_000_000)]
Party = Annotated[str, Field(min_length=1, max_length=120)]

class Event(StrictModel):
    kind: Kind
    amount_paise: Money
    date: date
    party: Party | None = None
    note: Annotated[str, Field(max_length=300)] = ""

    @model_validator(mode="after")
    def require_party(self):
        if self.kind in {Kind.CREDIT_SALE, Kind.CREDIT_PURCHASE, Kind.CUSTOMER_PAYMENT, Kind.SUPPLIER_PAYMENT} and not self.party:
            raise ValueError("Party is required for credit and settlement")
        return self

class Draft(StrictModel):
    events: list[Event] = Field(default_factory=list, max_length=20)
    questions: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def nonempty(self):
        if not self.events and not self.questions:
            raise ValueError("At least one event or clarification is required")
        return self

class ExtractRequest(StrictModel):
    text: Annotated[str, Field(min_length=1, max_length=4000)]
    language: Language = Language.TELUGU
    reference_date: date

class SpeakRequest(StrictModel):
    text: Annotated[str, Field(min_length=1, max_length=1000)]
    language: Language = Language.TELUGU

class Totals(StrictModel):
    sales_paise: int = 0
    purchases_paise: int = 0
    expenses_paise: int = 0
    cash_change_paise: int = 0
    receivables_change_paise: int = 0
    payables_change_paise: int = 0

def summarize(draft: Draft) -> Totals:
    t = Totals()
    for e in draft.events:
        a, k = e.amount_paise, e.kind
        if k == Kind.CASH_SALE:
            t.sales_paise += a
            t.cash_change_paise += a
        elif k == Kind.CREDIT_SALE:
            t.sales_paise += a
            t.receivables_change_paise += a
        elif k == Kind.CASH_PURCHASE:
            t.purchases_paise += a
            t.cash_change_paise -= a
        elif k == Kind.CREDIT_PURCHASE:
            t.purchases_paise += a
            t.payables_change_paise += a
        elif k == Kind.EXPENSE:
            t.expenses_paise += a
            t.cash_change_paise -= a
        elif k == Kind.CUSTOMER_PAYMENT:
            t.cash_change_paise += a
            t.receivables_change_paise -= a
        elif k == Kind.SUPPLIER_PAYMENT:
            t.cash_change_paise -= a
            t.payables_change_paise -= a
    return t

def preview(draft: Draft) -> dict:
    return {"status": "needs_clarification" if draft.questions else "preview_only", "saved": False,
            "draft": draft.model_dump(mode="json"), "totals": summarize(draft).model_dump()}
