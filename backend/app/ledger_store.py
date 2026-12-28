"""Local checkpoint ledger, private-by-default, with owner scoped queries."""
import hashlib
import json
import os
import secrets
import sqlite3
import time
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import Field, model_validator
from .contracts import StrictModel, Draft, Event, Language, summarize

import threading

router = APIRouter(prefix="/api/v1/ledger", tags=["private ledger"])
_AUTH_LOCK = threading.Lock()
_FAILED_LOGINS: dict[str, list[float]] = {}
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, salt TEXT NOT NULL,password_hash TEXT NOT NULL,business TEXT NOT NULL,language TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS entries(id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),batch_id TEXT NOT NULL, item_index INTEGER NOT NULL,kind TEXT NOT NULL,amount_paise INTEGER NOT NULL CHECK(amount_paise>0),date TEXT NOT NULL,party TEXT,note TEXT NOT NULL,reverse_of TEXT REFERENCES entries(id),created INTEGER NOT NULL,UNIQUE(account_id,batch_id,item_index),UNIQUE(reverse_of));
CREATE TABLE IF NOT EXISTS batches(account_id TEXT NOT NULL REFERENCES accounts(id),batch_id TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(account_id,batch_id));
CREATE TABLE IF NOT EXISTS parties(id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),role TEXT NOT NULL CHECK(role IN ('customer','supplier')),name TEXT NOT NULL,name_key TEXT NOT NULL,phone TEXT NOT NULL DEFAULT '',note TEXT NOT NULL DEFAULT '',created INTEGER NOT NULL,UNIQUE(account_id,role,name_key));
CREATE TABLE IF NOT EXISTS savings_goals(id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),title TEXT NOT NULL,period TEXT NOT NULL CHECK(period IN ('weekly','monthly')),target_paise INTEGER NOT NULL CHECK(target_paise>0),created_date TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1);
CREATE INDEX IF NOT EXISTS entries_owner_date ON entries(account_id,date);
"""
def ist_today(): return datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
def persistent_enabled(): return os.getenv("PAISAMITRA_PUBLIC","")!="1" or os.getenv("PAISAMITRA_PERSISTENCE_APPROVED","")=="1"
def available():
    if not persistent_enabled(): raise HTTPException(503,"Private ledger disabled on public preview.")
@contextmanager
def db():
    available()
    path=Path(os.getenv("PAISAMITRA_DB_PATH",str(Path(__file__).resolve().parents[1]/"data"/"paisa.sqlite3")))
    path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=10)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(SCHEMA)
    try:
        yield c
        c.commit()
    except:
        c.rollback()
        raise
    finally:c.close()

class Register(StrictModel):
    username:str=Field(min_length=3,max_length=60,pattern=r"^[a-zA-Z0-9_.-]+$")
    password:str=Field(min_length=10,max_length=128)
    business:str=Field(min_length=1,max_length=120)
    language:Language=Language.TELUGU
class Login(StrictModel):
    username:str=Field(min_length=3,max_length=60)
    password:str=Field(min_length=1,max_length=128)
class Confirm(StrictModel):
    batch_id:str=Field(min_length=16,max_length=80,pattern=r"^[a-zA-Z0-9_-]+$")
    draft:Draft
    @model_validator(mode="after")
    def ready(self):
        if self.draft.questions or not self.draft.events:raise ValueError("Resolve all clarification questions before confirmation")
        if any(e.date>ist_today() for e in self.draft.events):raise ValueError("Future dated transactions are not allowed")
        return self
class Reverse(StrictModel):
    batch_id:str=Field(min_length=16,max_length=80,pattern=r"^[a-zA-Z0-9_-]+$")
    reason:str=Field(min_length=1,max_length=300)

def digest_token(t):return hashlib.sha256(t.encode()).hexdigest()
def password_hash(password,salt):return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1,dklen=32).hex()
def new_session(c,uid):
    token=secrets.token_urlsafe(32)
    c.execute("INSERT INTO sessions VALUES(?,?,?)",(digest_token(token),uid,int(time.time())+86400))
    c.execute("DELETE FROM sessions WHERE expires<=?",(int(time.time()),))
    return token
def account_view(row):return {k:row[k] for k in ("id","username","business","language")}
def owner(authorization:str|None=Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):raise HTTPException(401,"Sign in required")
    t=authorization[7:]
    with db() as c:
        r=c.execute("SELECT a.* FROM sessions s JOIN accounts a ON a.id=s.account_id WHERE token_hash=? AND expires>?",(digest_token(t),int(time.time()))).fetchone()
        if r is None:raise HTTPException(401,"Session expired or invalid")
        return account_view(r)
class ProfileUpdate(StrictModel):
    business: str = Field(min_length=1, max_length=120)
    language: Language


class PartyCreate(StrictModel):
    role: str = Field(pattern=r"^(customer|supplier)$")
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(default="", max_length=24)
    note: str = Field(default="", max_length=300)


def _check_login_rate(username_key: str) -> None:
    now = time.monotonic()
    with _AUTH_LOCK:
        attempts = [t for t in _FAILED_LOGINS.get(username_key, []) if now - t < 300]
        _FAILED_LOGINS[username_key] = attempts
        if len(attempts) >= 15:
            raise HTTPException(429, "Too many failed login attempts. Please try again later.")


def _record_login_failure(username_key: str) -> None:
    now = time.monotonic()
    with _AUTH_LOCK:
        attempts = [t for t in _FAILED_LOGINS.get(username_key, []) if now - t < 300]
        attempts.append(now)
        _FAILED_LOGINS[username_key] = attempts


def _clear_login_failures(username_key: str) -> None:
    with _AUTH_LOCK:
        _FAILED_LOGINS.pop(username_key, None)


@router.post("/register",status_code=201)
def register(req:Register):
    uid,salt=secrets.token_hex(16),secrets.token_hex(16)
    h=password_hash(req.password,salt)
    with db() as c:
        try:c.execute("INSERT INTO accounts VALUES(?,?,?,?,?,?)",(uid,req.username.casefold(),salt,h,req.business,req.language.value))
        except sqlite3.IntegrityError:raise HTTPException(409,"Username unavailable")
        return {"token":new_session(c,uid),"account":account_view(c.execute("SELECT * FROM accounts WHERE id=?",(uid,)).fetchone())}
@router.post("/login")
def login(req:Login):
    uname = req.username.casefold()
    _check_login_rate(uname)
    with db() as c:
        r=c.execute("SELECT * FROM accounts WHERE username=?",(uname,)).fetchone()
        h=password_hash(req.password,r["salt"] if r else "00"*16)
        if r is None or not secrets.compare_digest(h,r["password_hash"]):
            _record_login_failure(uname)
            raise HTTPException(401,"Invalid username or password")
        _clear_login_failures(uname)
        return {"token":new_session(c,r["id"]),"account":account_view(r)}
@router.post("/logout")
def logout(a=Depends(owner),authorization:str|None=Header(default=None)):
    with db() as c:c.execute("DELETE FROM sessions WHERE token_hash=? AND account_id=?",(digest_token(authorization[7:]),a["id"]))
    return {"ok":True}
@router.get("/me")
def me(a=Depends(owner)):return a
@router.patch("/me")
def update_me(req:ProfileUpdate,a=Depends(owner)):
    with db() as c:
        c.execute("UPDATE accounts SET business=?, language=? WHERE id=?",(req.business,req.language.value,a["id"]))
        r=c.execute("SELECT * FROM accounts WHERE id=?",(a["id"],)).fetchone()
        return account_view(r)
def rows(c,uid):
    return [dict(r) for r in c.execute("SELECT id,batch_id,kind,amount_paise,date,party,note,reverse_of,created FROM entries WHERE account_id=? ORDER BY date DESC,created DESC,id DESC",(uid,))]
def event(row):
    return Event.model_validate({k:row[k] for k in ("kind","amount_paise","date","party","note")})
def signed_totals(entries):
    t={k:0 for k in ("sales_paise","purchases_paise","expenses_paise","cash_change_paise","receivables_change_paise","payables_change_paise")}
    for r in entries:
        sign=-1 if r.get("reverse_of") else 1
        for k,v in summarize(Draft(events=[event(r)])).model_dump().items():t[k]+=sign*v
    return t
def balances(entries):
    b={}
    for r in reversed(entries):
        if r["kind"] not in {"credit_sale","credit_purchase","customer_payment","supplier_payment"}:continue
        role="customer" if r["kind"] in {"credit_sale","customer_payment"} else "supplier"
        key=(role,r["party"].strip().casefold())
        if key not in b:b[key]={"role":role,"party":r["party"],"balance_paise":0,"last_activity":r["date"]}
        sign=-1 if r.get("reverse_of") else 1
        delta=r["amount_paise"]*sign*(1 if r["kind"].startswith("credit_") else -1)
        b[key]["balance_paise"]+=delta
        b[key]["last_activity"]=max(b[key]["last_activity"],r["date"])
    return sorted(b.values(),key=lambda p:(p["role"],p["party"].casefold()))
def ensure_nonnegative(c,uid):
    if any(p["balance_paise"]<0 for p in balances(rows(c,uid))):raise HTTPException(409,"Settlement or reversal would create a negative party balance")
def batch(c,uid,bid,body):
    digest=hashlib.sha256(json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
    r=c.execute("SELECT digest FROM batches WHERE account_id=? AND batch_id=?",(uid,bid)).fetchone()
    if r:
        if r["digest"]!=digest:raise HTTPException(409,"Batch ID already used for a different request")
        return True
    c.execute("INSERT INTO batches VALUES(?,?,?)",(uid,bid,digest));return False
def insert(c,uid,bid,i,e,reverse=None):
    c.execute("INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?)",(secrets.token_hex(16),uid,bid,i,e.kind.value,e.amount_paise,e.date.isoformat(),e.party,e.note,reverse,int(time.time())))
@router.post("/confirm")
def confirm(req:Confirm,a=Depends(owner)):
    uid=a["id"]
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        repeated=batch(c,uid,req.batch_id,req.model_dump(mode="json"))
        if not repeated:
            for i,e in enumerate(req.draft.events):insert(c,uid,req.batch_id,i,e)
            ensure_nonnegative(c,uid)
        return {"saved":True,"repeated":repeated,"batch_id":req.batch_id,"events":[r for r in rows(c,uid) if r["batch_id"]==req.batch_id]}
@router.post("/entries/{entry_id}/reverse")
def reverse(entry_id:str,req:Reverse,a=Depends(owner)):
    uid=a["id"]
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        r=c.execute("SELECT * FROM entries WHERE id=? AND account_id=?",(entry_id,uid)).fetchone()
        if r is None:raise HTTPException(404,"Entry not found")
        repeated=batch(c,uid,req.batch_id,{"entry_id":entry_id,**req.model_dump(mode="json")})
        if not repeated:
            if r["reverse_of"] or c.execute("SELECT 1 FROM entries WHERE reverse_of=?",(entry_id,)).fetchone():raise HTTPException(409,"Entry already reversed or is a reversal")
            e=event(dict(r)).model_copy(update={"date":ist_today(),"note":req.reason})
            insert(c,uid,req.batch_id,0,e,entry_id)
            ensure_nonnegative(c,uid)
        return {"saved":True,"repeated":repeated}
@router.get("/entries")
def entries(a=Depends(owner)):
    with db() as c:return {"entries":rows(c,a["id"])}
def active_rows(entries):
    reversed_ids={r["reverse_of"] for r in entries if r["reverse_of"]}
    return [r for r in entries if not r["reverse_of"] and r["id"] not in reversed_ids]
def party_directory(c,uid,entries):
    computed=balances(entries)
    by_key={(p["role"],p["party"].strip().casefold()):{**p,"phone":"","note":"","saved":False} for p in computed}
    saved=c.execute("SELECT id,role,name,name_key,phone,note,created FROM parties WHERE account_id=? ORDER BY role,name COLLATE NOCASE",(uid,)).fetchall()
    for s in saved:
        key=(s["role"],s["name_key"])
        if key in by_key:
            by_key[key]["id"]=s["id"]
            by_key[key]["phone"]=s["phone"]
            by_key[key]["note"]=s["note"]
            by_key[key]["saved"]=True
        else:
            by_key[key]={"id":s["id"],"role":s["role"],"party":s["name"],"balance_paise":0,"last_activity":"","phone":s["phone"],"note":s["note"],"saved":True}
    return sorted(by_key.values(),key=lambda p:(p["role"],p["party"].casefold()))
@router.get("/parties")
def parties(a=Depends(owner)):
    with db() as c:
        rs=rows(c,a["id"])
        return {"parties":party_directory(c,a["id"],rs)}
@router.post("/parties",status_code=201)
def upsert_party(req:PartyCreate,a=Depends(owner)):
    uid=a["id"]
    name_key=req.name.strip().casefold()
    with db() as c:
        existing=c.execute("SELECT id FROM parties WHERE account_id=? AND role=? AND name_key=?",(uid,req.role,name_key)).fetchone()
        if existing:
            c.execute("UPDATE parties SET name=?,phone=?,note=? WHERE id=? AND account_id=?",(req.name,req.phone,req.note,existing["id"],uid))
            pid=existing["id"]
        else:
            pid=secrets.token_hex(16)
            c.execute("INSERT INTO parties VALUES(?,?,?,?,?,?,?,?)",(pid,uid,req.role,req.name,name_key,req.phone,req.note,int(time.time())))
        rs=rows(c,uid)
        party_item=next((p for p in party_directory(c,uid,rs) if p["role"]==req.role and p["party"].strip().casefold()==name_key),None)
        return {"party":party_item,"id":pid}
@router.get("/dashboard")
def dashboard(a=Depends(owner)):
    with db() as c:
        rs=rows(c,a["id"])
        parties_list=party_directory(c,a["id"],rs)
    act=active_rows(rs)
    end=ist_today()
    series=[]
    for i in range(6,-1,-1):
        day=(end-timedelta(days=i)).isoformat()
        series.append({"date":day,**signed_totals([r for r in act if r["date"]==day])})
    totals=signed_totals(rs)
    week_start=(end-timedelta(days=6)).isoformat()
    weekly=signed_totals([r for r in act if r["date"]>=week_start])
    return {"totals":totals,"operating_surplus_paise":totals["sales_paise"]-totals["expenses_paise"],"today":series[-1],"weekly":weekly,"series":series,"entry_count":len(rs),"recent":rs[:5],"parties":parties_list}
