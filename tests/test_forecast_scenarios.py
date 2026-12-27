"""Observed alert signatures and transparent scenario arithmetic."""
import unittest
from datetime import datetime,timezone
from backend import forecast_scenarios as fs,health_alerts


def observations():
    start="2025-01"
    # Structural reference values only; not a company dataset or an operational model.
    return {fs.shift(start,i):100000+i*10000 for i in range(12)}

class ForecastTests(unittest.TestCase):
    def test_exact_linear_reference_and_holdout(self):
        output=fs.scenario(observations(),"2025-12",True)
        self.assertEqual(output["status"],"scenario_available")
        self.assertEqual(output["selected_method"],"linear_trend")
        self.assertEqual(output["holdout_metrics"],{"mae_minor":0.0,"wape_pct":0.0,"points":3})
        self.assertEqual([r["estimate_minor"] for r in output["forecast"]],[220000,230000,240000])
        self.assertEqual([r["month"] for r in output["forecast"]],["2026-01","2026-02","2026-03"])
        self.assertEqual(output["error_envelope_minor"],0)
        self.assertTrue(all(x["development"]["points"]==3 for x in output["comparison"]))
    def test_missing_month_unknown_and_no_extrapolation(self):
        series=observations();del series["2025-10"]
        output=fs.scenario(series,"2025-12",False)
        self.assertEqual(output["status"],"insufficient_evidence")
        self.assertIsNone(next(r for r in output["history"] if r["month"]=="2025-10")["value_minor"])
        self.assertEqual(output["forecast"],[])
        self.assertEqual(fs.scenario({},"2025-12",False)["status"],"awaiting_observations")
    def test_monthly_currency_cash_and_closed_month(self):
        t=lambda m:datetime(2025,m,15,tzinfo=timezone.utc)
        base={"accounts":[{"id":"a","country_code":"DK"}],"revenue":[{"account_id":"a","currency":"EUR","kind":"payment","amount_minor":100,"occurred_at":t(1)},{"account_id":"a","currency":"EUR","kind":"refund","amount_minor":200,"occurred_at":t(1)},{"account_id":"a","currency":"USD","kind":"payment","amount_minor":500,"occurred_at":t(1)},{"account_id":"a","currency":"EUR","kind":"payment","amount_minor":900,"occurred_at":t(2)}],"opportunities":[]}
        self.assertEqual(fs.monthly(base,"EUR","DK",t(2))["net_cash"],{"2025-01":-100})
        self.assertEqual(fs.monthly(base,"EUR","DE",t(2))["net_cash"],{})
        self.assertEqual(fs.predict("last_observed",[-100],False),-100)
    def test_alert_signature_stable_for_same_observed_signal(self):
        evidence={"subscription_id":"s","subscription_event_id":"e","interaction_id":None,"context":{"priority":"high","reason":"Recorded subscription paused","subscription_age_days":50}}
        first=health_alerts.signature(evidence)
        evidence["context"]["subscription_age_days"]=51
        self.assertEqual(first,health_alerts.signature(evidence))
        evidence["interaction_id"]="new"
        self.assertNotEqual(first,health_alerts.signature(evidence))
