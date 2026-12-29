import os
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.ledger_store import ist_today
from app.main import app
from app.sarvam import Sarvam


class ReleaseUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.env = patch.dict(
            os.environ,
            {"PAISAMITRA_DB_PATH": self.dir.name + "/db.sqlite3", "PAISAMITRA_PUBLIC": "0"},
        )
        self.env.start()
        self.c = TestClient(app)
        self.a = self._register("shop_a", "Sri Lakshmi", "te-IN")
        self.b = self._register("shop_b", "Other Shop", "en-IN")

    def tearDown(self):
        app.dependency_overrides.clear()
        self.env.stop()
        self.dir.cleanup()

    def _register(self, username, business, language):
        r = self.c.post(
            "/api/v1/ledger/register",
            json={"username": username, "password": "a-long-test-password", "business": business, "language": language},
        )
        self.assertEqual(r.status_code, 201)
        return {"Authorization": "Bearer " + r.json()["token"]}

    def _confirm(self, events, batch, auth=None):
        return self.c.post(
            "/api/v1/ledger/confirm",
            json={"batch_id": batch, "draft": {"events": events, "questions": []}},
            headers=auth or self.a,
        )

    def _event(self, kind="cash_sale", amount=10000, party=None, note="", day=None):
        return {
            "kind": kind,
            "amount_paise": amount,
            "party": party,
            "note": note,
            "date": day or str(ist_today()),
        }

    # --- Authentication ---
    def test_register_duplicate_and_case_insensitive_username(self):
        r = self.c.post(
            "/api/v1/ledger/register",
            json={"username": "SHOP_A", "password": "a-long-test-password", "business": "Dup"},
        )
        self.assertEqual(r.status_code, 409)

    def test_register_rejects_short_password(self):
        r = self.c.post(
            "/api/v1/ledger/register",
            json={"username": "short_pw", "password": "short", "business": "Shop"},
        )
        self.assertEqual(r.status_code, 422)

    def test_profile_requires_auth(self):
        self.assertEqual(self.c.patch("/api/v1/ledger/me", json={"business": "X", "language": "en-IN"}).status_code, 401)

    # --- Transaction validation boundaries ---
    def test_amount_boundaries(self):
        today = str(ist_today())
        self.assertEqual(self._confirm([self._event(amount=100_000_000_000)], "batch-amount-max-001").status_code, 200)
        self.assertEqual(self._confirm([self._event(amount=100_000_000_001)], "batch-amount-max-002").status_code, 422)
        self.assertEqual(self._confirm([self._event(amount=10.5)], "batch-amount-float-3").status_code, 422)

    def test_note_and_event_count_boundaries(self):
        self.assertEqual(self._confirm([self._event(note="x" * 300)], "batch-note-max-0001").status_code, 200)
        self.assertEqual(self._confirm([self._event(note="x" * 301)], "batch-note-max-0002").status_code, 422)
        events = [self._event(amount=100) for _ in range(20)]
        self.assertEqual(self._confirm(events, "batch-count-max-001").status_code, 200)
        events = [self._event(amount=100) for _ in range(21)]
        self.assertEqual(self._confirm(events, "batch-count-max-002").status_code, 422)

    def test_future_dated_transaction_rejected(self):
        future = (ist_today() + timedelta(days=1)).isoformat()
        self.assertEqual(self._confirm([self._event(day=future)], "batch-future-000001").status_code, 422)

    # --- Edit by reversal + replacement ---
    def test_reversal_edit_flow_preserves_audit_trail(self):
        r = self._confirm(
            [
                self._event("credit_sale", 80000, "Ramesh", "Rice"),
                self._event("customer_payment", 30000, "Ramesh", "Part"),
            ],
            "batch-edit-flow-001",
        )
        self.assertEqual(r.status_code, 200)
        sale = next(e for e in r.json()["events"] if e["kind"] == "credit_sale")

        # Reversing the credit sale would leave a negative customer balance, so it must be blocked.
        blocked = self.c.post(
            f"/api/v1/ledger/entries/{sale['id']}/reverse",
            headers=self.a,
            json={"batch_id": "batch-edit-rev-0001", "reason": "wrong amount"},
        )
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(self.c.get("/api/v1/ledger/entries", headers=self.a).json()["entries"].__len__(), 2)

        # Reversing the payment first keeps the balance non-negative and then the sale can be reversed.
        payment = next(e for e in r.json()["events"] if e["kind"] == "customer_payment")
        rev_payment = self.c.post(
            f"/api/v1/ledger/entries/{payment['id']}/reverse",
            headers=self.a,
            json={"batch_id": "batch-edit-rev-0002", "reason": "correct entry"},
        )
        self.assertEqual(rev_payment.status_code, 200)
        rev_sale = self.c.post(
            f"/api/v1/ledger/entries/{sale['id']}/reverse",
            headers=self.a,
            json={"batch_id": "batch-edit-rev-0003", "reason": "wrong amount"},
        )
        self.assertEqual(rev_sale.status_code, 200)

        dash = self.c.get("/api/v1/ledger/dashboard", headers=self.a).json()
        self.assertEqual(dash["totals"]["sales_paise"], 0)
        self.assertEqual(dash["totals"]["cash_change_paise"], 0)
        self.assertEqual(dash["totals"]["receivables_change_paise"], 0)
        self.assertEqual(dash["entry_count"], 4)  # originals stay visible plus reversals

        # Replacement entry is added as a new confirmed batch, not by overwriting history.
        self.assertEqual(self._confirm([self._event("cash_sale", 50000, note="Corrected")], "batch-edit-new-0004").status_code, 200)
        dash = self.c.get("/api/v1/ledger/dashboard", headers=self.a).json()
        self.assertEqual(dash["totals"]["sales_paise"], 50000)
        self.assertEqual(dash["totals"]["cash_change_paise"], 50000)

    def test_reversal_cannot_be_reversed(self):
        r = self._confirm([self._event("cash_sale", 1000)], "batch-rev-chain-001")
        original = r.json()["events"][0]["id"]
        self.assertEqual(
            self.c.post(f"/api/v1/ledger/entries/{original}/reverse", headers=self.a,
                        json={"batch_id": "batch-rev-chain-002", "reason": "fix"}).status_code,
            200,
        )
        entries = self.c.get("/api/v1/ledger/entries", headers=self.a).json()["entries"]
        reversal = next(e for e in entries if e["reverse_of"])
        second = self.c.post(
            f"/api/v1/ledger/entries/{reversal['id']}/reverse",
            headers=self.a,
            json={"batch_id": "batch-rev-chain-003", "reason": "again"},
        )
        self.assertEqual(second.status_code, 409)

    # --- Udhaar / payables ---
    def test_udhaar_and_payables_balances(self):
        today = str(ist_today())
        self.assertEqual(
            self._confirm(
                [
                    self._event("credit_sale", 50000, "Ramesh", day=today),
                    self._event("customer_payment", 20000, "ramesh", day=today),
                    self._event("credit_purchase", 40000, "Annapurna", day=today),
                    self._event("supplier_payment", 15000, "Annapurna", day=today),
                ],
                "batch-udhaar-000001",
            ).status_code,
            200,
        )
        dash = self.c.get("/api/v1/ledger/dashboard", headers=self.a).json()
        parties = {(p["role"], p["party"].lower()): p["balance_paise"] for p in dash["parties"]}
        self.assertEqual(parties[("customer", "ramesh")], 30000)
        self.assertEqual(parties[("supplier", "annapurna")], 25000)
        self.assertEqual(dash["totals"]["receivables_change_paise"], 30000)
        self.assertEqual(dash["totals"]["payables_change_paise"], 25000)

    # --- Insights analytics ---
    def test_weekly_trends_categories_and_story(self):
        now = ist_today()
        old = (now - timedelta(days=9)).isoformat()
        today = now.isoformat()
        self.assertEqual(
            self._confirm(
                [
                    self._event("expense", 10000, note="Diesel", day=old),
                    self._event("expense", 30000, note="Diesel", day=today),
                    self._event("expense", 5000, note="Rent", day=today),
                    self._event("cash_sale", 90000, day=today),
                    self._event("credit_sale", 20000, "Suresh", day=today),
                    self._event("credit_purchase", 15000, "Supplier", day=today),
                ],
                "batch-insights-trend-1",
            ).status_code,
            200,
        )
        rep = self.c.get("/api/v1/insights", headers=self.a).json()
        diesel = next(t for t in rep["spending_trends"] if t["category"] == "Diesel")
        self.assertEqual(diesel["direction"], "up")
        self.assertEqual(diesel["current_7d_paise"], 30000)
        self.assertEqual(diesel["previous_7d_paise"], 10000)
        self.assertTrue(any(leak["category"] == "Diesel" for leak in rep["profit_leaks"]))
        self.assertEqual(rep["highest_expense_categories"][0]["category"], "Diesel")
        self.assertEqual(rep["highest_expense_categories"][0]["total_paise"], 40000)
        self.assertEqual(rep["monthly_categories"][0]["category"], "Diesel")
        self.assertEqual(rep["operating_surplus_paise"], 110000 - 45000)
        self.assertEqual(rep["recoverables"][0]["party"], "Suresh")
        self.assertEqual(rep["payables"][0]["balance_paise"], 15000)
        self.assertIn("Today you recorded", rep["daily_story"]["en-IN"])
        self.assertIn("ఈ రోజు", rep["daily_story"]["te-IN"])
        self.assertIsNone(rep["forecast"])
        self.assertIn("no bank feeds", rep["limitations"])

    def test_ask_ai_fallback_gate(self):
        with patch.dict(
            os.environ,
            {
                "SARVAM_API_KEY": "fake-key-for-gate-test",
                "PAISAMITRA_PUBLIC": "1",
                "PAISAMITRA_PERSISTENCE_APPROVED": "1",
                "PAISAMITRA_DEMO_ACCESS": "b" * 20,
            },
        ), patch.object(Sarvam, "classify_question", return_value=("sales", None)) as classify:
            # Hosted without the private code: deterministic answer only, no paid AI call.
            r = self.c.post("/api/v1/insights/ask", headers=self.a,
                            json={"question": "What is Bitcoin price?", "language": "en-IN"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["matched_intent"], "unknown")
            classify.assert_not_called()

            # Hosted with a wrong code: still blocked.
            r = self.c.post("/api/v1/insights/ask", headers={**self.a, "X-Demo-Access": "c" * 20},
                            json={"question": "What is Bitcoin price?", "language": "en-IN"})
            self.assertEqual(r.json()["matched_intent"], "unknown")
            classify.assert_not_called()

            # Hosted with the correct code: AI fallback is allowed.
            r = self.c.post("/api/v1/insights/ask", headers={**self.a, "X-Demo-Access": "b" * 20},
                            json={"question": "What is Bitcoin price?", "language": "en-IN"})
            self.assertEqual(r.json()["matched_intent"], "sales")
            classify.assert_called_once()

    # --- Savings goals validation ---
    def test_goal_validation(self):
        for body in [
            {"title": "Goal", "period": "weekly", "target_paise": 0},
            {"title": "Goal", "period": "weekly", "target_paise": -100},
            {"title": "Goal", "period": "weekly", "target_paise": 100.5},
            {"title": "Goal", "period": "yearly", "target_paise": 10000},
            {"title": "   ", "period": "weekly", "target_paise": 10000},
        ]:
            with self.subTest(body=body):
                self.assertEqual(
                    self.c.post("/api/v1/insights/goals", headers=self.a, json=body).status_code, 422
                )

    # --- Security headers and caching ---
    def test_security_headers_and_no_store(self):
        health = self.c.get("/health")
        self.assertEqual(health.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(health.headers.get("x-frame-options"), "DENY")
        self.assertEqual(health.headers.get("referrer-policy"), "no-referrer")
        entries = self.c.get("/api/v1/ledger/entries", headers=self.a)
        self.assertEqual(entries.headers.get("cache-control"), "no-store")


if __name__ == "__main__":
    unittest.main()
