import tempfile, unittest, os
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.ledger_store import ist_today
class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"PAISAMITRA_DB_PATH":self.dir.name+"/db.sqlite3","PAISAMITRA_PUBLIC":"0"})
        self.env.start();self.c=TestClient(app)
        self.a=self.register("alice");self.b=self.register("bob")
    def tearDown(self):self.env.stop();self.dir.cleanup()
    def register(self,name):
        r=self.c.post("/api/v1/ledger/register",json={"username":name,"password":"a-long-test-password","business":name})
        self.assertEqual(r.status_code,201);return {"Authorization":"Bearer "+r.json()["token"]}
    def ev(self,kind="cash_sale",amt=10000,party=None):
        return {"kind":kind,"amount_paise":amt,"party":party,"date":str(ist_today())}
    def confirm(self,ev,batch="test-batch-00000001",auth=None,q=None):
        return self.c.post("/api/v1/ledger/confirm",json={"batch_id":batch,"draft":{"events":ev,"questions":q or []}},headers=auth or self.a)
    def test_auth_and_isolation(self):
        self.assertEqual(self.c.get("/api/v1/ledger/entries").status_code,401)
        self.assertEqual(self.confirm([self.ev()]).status_code,200)
        self.assertEqual(self.c.get("/api/v1/ledger/entries",headers=self.b).json()["entries"],[])
        self.assertEqual(self.c.get("/api/v1/ledger/dashboard",headers=self.a).json()["totals"]["sales_paise"],10000)
    def test_idempotency(self):
        self.assertFalse(self.confirm([self.ev()]).json()["repeated"])
        self.assertTrue(self.confirm([self.ev()]).json()["repeated"])
        self.assertEqual(self.confirm([self.ev(amt=200)]).status_code,409)
    def test_unresolved(self):self.assertEqual(self.confirm([self.ev()],q=["cash?"]).status_code,422)
    def test_credit_and_settlement(self):
        self.assertEqual(self.confirm([self.ev("credit_sale",10000,"A"),self.ev("customer_payment",5000,"a")]).status_code,200)
        j=self.c.get("/api/v1/ledger/dashboard",headers=self.a).json()
        self.assertEqual(j["totals"]["sales_paise"],10000);self.assertEqual(j["totals"]["cash_change_paise"],5000)
        self.assertEqual(j["parties"][0]["balance_paise"],5000)
    def test_overpayment_rollback(self):
        self.assertEqual(self.confirm([self.ev("customer_payment",6000,"A")]).status_code,409)
        self.assertEqual(self.c.get("/api/v1/ledger/entries",headers=self.a).json()["entries"],[])
    def test_reversal(self):
        e=self.confirm([self.ev()]).json()["events"][0]["id"]
        data={"batch_id":"test-reverse-000001","reason":"duplicate"}
        self.assertEqual(self.c.post(f"/api/v1/ledger/entries/{e}/reverse",headers=self.b,json=data).status_code,404)
        self.assertEqual(self.c.post(f"/api/v1/ledger/entries/{e}/reverse",headers=self.a,json=data).status_code,200)
        self.assertEqual(self.c.get("/api/v1/ledger/dashboard",headers=self.a).json()["totals"]["sales_paise"],0)
        self.assertTrue(self.c.post(f"/api/v1/ledger/entries/{e}/reverse",headers=self.a,json=data).json()["repeated"])
    def test_wrong_password_logout(self):
        self.assertEqual(self.c.post("/api/v1/ledger/login",json={"username":"alice","password":"wrong"}).status_code,401)
        self.assertEqual(self.c.post("/api/v1/ledger/logout",headers=self.a).status_code,200)
        self.assertEqual(self.c.get("/api/v1/ledger/me",headers=self.a).status_code,401)
    def test_public_disabled(self):
        with patch.dict(os.environ,{"PAISAMITRA_PUBLIC":"1","PAISAMITRA_PERSISTENCE_APPROVED":"0"}):
            self.assertEqual(self.c.get("/api/v1/ledger/me",headers=self.a).status_code,503)

    def test_insights_api_isolation(self):
        self.assertEqual(self.c.get("/api/v1/insights").status_code,401)
        self.assertEqual(self.confirm([self.ev()]).status_code,200)
        self.assertEqual(self.c.get("/api/v1/insights",headers=self.b).json()["totals"]["sales_paise"],0)
        r=self.c.post("/api/v1/insights/query",headers=self.a,json={"intent":"sales"})
        self.assertEqual(r.json()["amount_paise"],10000)
        self.assertEqual(self.c.post("/api/v1/insights/query",headers=self.a,json={"intent":"unknown"}).status_code,422)
