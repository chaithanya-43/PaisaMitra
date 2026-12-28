import unittest
from datetime import date,timedelta
from app.insights import analyse
def row(i,kind,amount,day,note="",party=None,reverse=None):
    return {"id":str(i),"kind":kind,"amount_paise":amount,"date":day.isoformat(),"note":note,"party":party,"created":i,"reverse_of":reverse}
NOW=date(2026,12,25)
class InsightsTests(unittest.TestCase):
    def test_spike_requires_evidence(self):
        rs=[row(i,"expense",a,NOW-timedelta(days=3-i),"rent") for i,a in enumerate([10000,10000,12000,30000])]
        j=analyse(rs,NOW);self.assertEqual(len(j["expense_flags"]),1);self.assertEqual(j["expense_flags"][0]["baseline_paise"],10000)
        self.assertFalse(analyse(rs[-2:],NOW)["expense_flags"])
    def test_reversal_excluded_from_flags(self):
        rs=[row(i,"expense",a,NOW-timedelta(days=3-i),"rent") for i,a in enumerate([10000,10000,10000,50000])]
        rs.append(row(4,"expense",50000,NOW,"correction",reverse="3"))
        self.assertFalse(analyse(rs,NOW)["expense_flags"])
    def test_recurrence(self):
        rs=[row(i,"expense",10000,NOW-timedelta(days=7*i),"internet") for i in range(4)]
        self.assertEqual(analyse(rs,NOW)["recurring_expenses"][0]["median_interval_days"],7)
    def test_forecast_threshold_and_recoverable(self):
        rs=[row(i,"cash_sale",10000,NOW-timedelta(days=i)) for i in range(7)]
        self.assertIsNotNone(analyse(rs,NOW)["forecast"])
        self.assertIsNone(analyse(rs[:5],NOW)["forecast"])
        rs += [row(10,"credit_sale",3000,NOW,party="A"),row(11,"customer_payment",1000,NOW,party="A")]
        self.assertEqual(analyse(rs,NOW)["recoverables"][0]["balance_paise"],2000)
    def test_empty(self):
        j=analyse([],NOW);self.assertEqual(j["history_days_with_entries"],0);self.assertEqual(j["recoverables"],[]);self.assertIsNone(j["forecast"])
    def test_forecast_sign(self):
        rs=[row(i,"expense",14000,NOW-timedelta(days=i),"x") for i in range(7)]
        self.assertEqual(analyse(rs,NOW)["forecast"]["projected_7day_net_movement_paise"],-49000)
