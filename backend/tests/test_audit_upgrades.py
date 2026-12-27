import json
import os
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient

from app.insights import analyse
from app.ledger_store import ist_today
from app.main import app, provider
from app.sarvam import Sarvam


class AuditUpgradeTests(unittest.TestCase):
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

    def test_fenced_json_extraction_from_105b(self):
        fenced = '```json\n{"events":[{"kind":"cash_sale","amount_paise":25000,"date":"2026-12-26","party":null,"note":"rice"}],"questions":[]}\n```'
        app.dependency_overrides[provider] = lambda: Sarvam(
            "fake-key",
            httpx.MockTransport(lambda _: httpx.Response(200, json={"choices": [{"message": {"content": fenced}}]})),
        )
        r = self.c.post("/api/v1/ai/extract", json={"text": "Sold rice 250", "language": "te-IN", "reference_date": "2026-12-26"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["totals"]["sales_paise"], 25000)

    def test_profile_update_and_login_rate_limit(self):
        r = self.c.patch("/api/v1/ledger/me", headers=self.a, json={"business": "Lakshmi Stores", "language": "en-IN"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["business"], "Lakshmi Stores")
        self.assertEqual(r.json()["language"], "en-IN")

        for _ in range(15):
            bad = self.c.post("/api/v1/ledger/login", json={"username": "rate_target", "password": "wrong"})
            self.assertEqual(bad.status_code, 401)
        blocked = self.c.post("/api/v1/ledger/login", json={"username": "rate_target", "password": "wrong"})
        self.assertEqual(blocked.status_code, 429)

    def test_party_directory_and_dashboard_surplus(self):
        p = self.c.post(
            "/api/v1/ledger/parties",
            headers=self.a,
            json={"role": "customer", "name": "Ramesh Traders", "phone": "9876543210", "note": "Kirana buyer"},
        )
        self.assertEqual(p.status_code, 201)
        today_str = str(ist_today())
        self.assertEqual(
            self._confirm(
                [
                    {"kind": "credit_sale", "amount_paise": 80000, "date": today_str, "party": "Ramesh Traders", "note": "Rice"},
                    {"kind": "customer_payment", "amount_paise": 30000, "date": today_str, "party": "Ramesh Traders", "note": "Part"},
                    {"kind": "expense", "amount_paise": 20000, "date": today_str, "party": None, "note": "Diesel"},
                ],
                "batch-dashboard-0001",
            ).status_code,
            200,
        )
        dash = self.c.get("/api/v1/ledger/dashboard", headers=self.a).json()
        self.assertEqual(dash["operating_surplus_paise"], 60000)
        self.assertEqual(dash["weekly"]["sales_paise"], 80000)
        ramesh = next(x for x in dash["parties"] if x["party"] == "Ramesh Traders")
        self.assertEqual(ramesh["balance_paise"], 50000)
        self.assertEqual(ramesh["phone"], "9876543210")

        # User B must not see User A's parties
        self.assertEqual(self.c.get("/api/v1/ledger/parties", headers=self.b).json()["parties"], [])

    def test_reversal_excluded_from_forecast_days(self):
        now = ist_today()
        old = (now - timedelta(days=20)).isoformat()
        rs = [
            {"id": "1", "kind": "cash_sale", "amount_paise": 50000, "date": old, "party": None, "note": "", "created": 1, "reverse_of": None},
            {"id": "2", "kind": "cash_sale", "amount_paise": 50000, "date": now.isoformat(), "party": None, "note": "err", "created": 2, "reverse_of": "1"},
        ]
        rep = analyse(rs, now)
        self.assertEqual(rep["history_days_with_entries"], 0)
        self.assertEqual(rep["today"]["cash_change_paise"], 0)

    def test_ask_paisamitra_bilingual_and_isolation(self):
        today = ist_today()
        prev_week = (today - timedelta(days=8)).isoformat()
        self.assertEqual(
            self._confirm(
                [
                    {"kind": "cash_sale", "amount_paise": 50000, "date": str(today), "party": None, "note": "Counter"},
                    {"kind": "credit_sale", "amount_paise": 40000, "date": str(today), "party": "Suresh", "note": "Oil"},
                    {"kind": "expense", "amount_paise": 10000, "date": prev_week, "party": None, "note": "Diesel"},
                    {"kind": "expense", "amount_paise": 35000, "date": str(today), "party": None, "note": "Diesel"},
                ],
                "batch-ask-000000001",
            ).status_code,
            200,
        )

        # Telugu today's income
        r_te = self.c.post("/api/v1/insights/ask", headers=self.a, json={"question": "ఈ రోజు అమ్మకాలు ఎంత?", "language": "te-IN"})
        self.assertEqual(r_te.status_code, 200)
        self.assertEqual(r_te.json()["matched_intent"], "today_income")
        self.assertEqual(r_te.json()["amount_paise"], 90000)
        self.assertIn("900.00", r_te.json()["answer_text"])

        # Party specific lookup
        r_party = self.c.post("/api/v1/insights/ask", headers=self.a, json={"question": "How much does Suresh owe?", "language": "en-IN"})
        self.assertEqual(r_party.status_code, 200)
        self.assertEqual(r_party.json()["amount_paise"], 40000)

        # Highest expense category
        r_top = self.c.post("/api/v1/insights/ask", headers=self.a, json={"question": "highest expense category", "language": "en-IN"})
        self.assertEqual(r_top.status_code, 200)
        self.assertEqual(r_top.json()["items"][0]["category"], "Diesel")
        self.assertEqual(r_top.json()["items"][0]["total_paise"], 45000)

        # Unknown question never fabricates numbers
        r_unk = self.c.post("/api/v1/insights/ask", headers=self.a, json={"question": "What is Bitcoin price?", "language": "en-IN"})
        self.assertEqual(r_unk.status_code, 200)
        self.assertEqual(r_unk.json()["matched_intent"], "unknown")
        self.assertNotIn("amount_paise", r_unk.json())

        # User B isolation
        r_b = self.c.post("/api/v1/insights/ask", headers=self.b, json={"question": "today sales", "language": "en-IN"})
        self.assertEqual(r_b.json()["amount_paise"], 0)

    def test_savings_coach_goals_and_trends(self):
        today_str = str(ist_today())
        self.assertEqual(
            self._confirm(
                [
                    {"kind": "cash_sale", "amount_paise": 150000, "date": today_str, "party": None, "note": "Sales"},
                    {"kind": "expense", "amount_paise": 30000, "date": today_str, "party": None, "note": "Rent"},
                ],
                "batch-goals-0000001",
            ).status_code,
            200,
        )
        g = self.c.post(
            "/api/v1/insights/goals",
            headers=self.a,
            json={"title": "Weekly Reserve", "period": "weekly", "target_paise": 100000},
        )
        self.assertEqual(g.status_code, 201)
        goals = g.json()["goals"]
        self.assertEqual(len(goals), 1)
        self.assertEqual(goals[0]["actual_cash_paise"], 120000)
        self.assertEqual(goals[0]["status"], "achieved")
        self.assertEqual(goals[0]["percent"], 100.0)
        self.assertTrue(len(g.json()["suggestions"]) >= 1)

        # User B cannot see or delete User A's goal
        self.assertEqual(self.c.get("/api/v1/insights/goals", headers=self.b).json()["goals"], [])
        self.assertEqual(self.c.delete(f"/api/v1/insights/goals/{goals[0]['id']}", headers=self.b).status_code, 404)

        # User A can delete their goal
        del_r = self.c.delete(f"/api/v1/insights/goals/{goals[0]['id']}", headers=self.a)
        self.assertEqual(del_r.status_code, 200)
        self.assertEqual(del_r.json()["goals"], [])


if __name__ == "__main__":
    unittest.main()
