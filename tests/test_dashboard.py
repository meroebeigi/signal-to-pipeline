"""Deterministic KPI reference cases. All numbers are structural arithmetic fixtures."""
import unittest
from datetime import datetime,timezone,date,timedelta
from backend import dashboard


def fixture():
    now=datetime(2026,1,31,12,tzinfo=timezone.utc)
    t=lambda day: datetime(2026,1,day,10,tzinfo=timezone.utc)
    A={"id":"a","country_code":"DK","created_at":t(2),"archived_at":None,"industry":"Software","employees":50}
    B={"id":"b","country_code":"DE","created_at":t(3),"archived_at":None,"industry":"Software","employees":100}
    C={"id":"c","country_code":"DK","created_at":t(4),"archived_at":None,"industry":"Manufacturing","employees":None}
    def opp(id,a,c,outcome,stage,created,closed=None,value=None,expected=None,touch=None):
        return {"id":id,"account_id":a,"currency":c,"outcome":outcome,"stage_id":stage,"created_at":t(created),"closed_at":t(closed) if closed else None,"won_value_minor":value,"expected_value_minor":expected,"first_touch_id":touch}
    data={"source_count":1,"accounts":[A,B,C],"contacts":[],"opportunities":[opp("won","a","EUR","won","customer",5,15,150000,touch="touch1"),opp("lost","c","EUR","lost","lost",6,16),opp("open","c","EUR","open","lead",20,expected=80000),opp("usd","b","USD","won","customer",4,12,90000)],"campaigns":[{"id":"camp","name":"Structural campaign","channel":"web"}],"partners":[{"id":"partner","name":"Structural partner"}],"touchpoints":[{"id":"touch1","account_id":"a","campaign_id":"camp","partner_id":"partner","channel":"web","occurred_at":t(3)},{"id":"touch2","account_id":"a","campaign_id":"camp","partner_id":"partner","channel":"web","occurred_at":t(4)}],"revenue":[{"account_id":"a","currency":"EUR","kind":"payment","amount_minor":100000,"occurred_at":t(16)},{"account_id":"a","currency":"EUR","kind":"refund","amount_minor":10000,"occurred_at":t(17)},{"account_id":"a","currency":"EUR","kind":"invoice","amount_minor":150000,"occurred_at":t(15)},{"account_id":"b","currency":"USD","kind":"payment","amount_minor":80000,"occurred_at":t(15)}],"spend":[{"campaign_id":"camp","currency":"EUR","amount_minor":30000,"period_start":date(2026,1,1),"period_end":date(2026,1,31)}],"subscriptions":[{"id":"sub","account_id":"a","state":"paused","started_at":t(5)}],"subscription_events":[{"id":"se","subscription_id":"sub","event_type":"paused","occurred_at":t(20)}],"activity":[],"stages":[{"id":"lead","name":"Lead","lifecycle":"lead","ordinal":1},{"id":"customer","name":"Won","lifecycle":"customer","ordinal":2},{"id":"lost","name":"Lost","lifecycle":"lost","ordinal":3}],"history":[{"id":"history","opportunity_id":"won","previous_stage_id":"lead","next_stage_id":"customer","changed_at":t(15)}],"incomplete_history":set(),"profiles":[{"id":"p","profile_key":"profile-family","reviewed_at":t(20),"criteria":{"industries":["Manufacturing"],"countries":["DK"],"employee_bands":[]}}],"targets":[{"icp_version_id":"p","account_id":"c","status":"approved"}]}
    return data,now


def report(data=None,market=None):
    default,now=fixture()
    return dashboard.calculate(data or default,date(2026,1,1),date(2026,1,31),"EUR",market,now)


class DashboardTests(unittest.TestCase):
    def test_exact_metrics_and_cash_vs_booking(self):
        d=report();m=d["metrics"]
        self.assertEqual((m["booked_won_minor"],m["net_cash_minor"],m["open_pipeline_minor"]),(150000,90000,80000))
        self.assertEqual((m["closed_won"],m["closed_lost"],m["win_rate_pct"]),(1,1,50))
        self.assertEqual((m["new_customer_accounts"],m["observed_spend_minor"],m["spend_per_first_win_minor"]),(1,30000,30000))
        self.assertEqual(m["average_closed_days"],10)
        self.assertEqual(m["velocity_minor_per_day"],7500)
        self.assertEqual(d["campaigns"][0]["accounts_touched"],1)
        self.assertEqual(d["campaigns"][0]["booked_return_pct"],400)
        self.assertEqual(d["partners"][0]["booked_minor"],150000)
        self.assertEqual(d["retention_priorities"],{"high":1})
        self.assertEqual(d["icp_fit"],{"High":1})
        self.assertEqual(m["approved_abm_accounts"],1)
        self.assertEqual(d["monthly"][0]["net_cash_minor"],90000)
    def test_partial_spend_and_market_suppression(self):
        data,_=fixture();data["spend"].append({"campaign_id":"camp","currency":"EUR","amount_minor":50000,"period_start":date(2025,12,15),"period_end":date(2026,1,15)})
        d=report(data);self.assertEqual(d["metrics"]["observed_spend_minor"],30000);self.assertIsNone(d["metrics"]["spend_per_first_win_minor"]);self.assertIsNone(d["campaigns"][0]["booked_return_pct"])
        d=report(data,"DK");self.assertIsNone(d["metrics"]["observed_spend_minor"]);self.assertEqual(d["metrics"]["new_accounts"],2);self.assertEqual(d["metrics"]["net_cash_minor"],90000)
    def test_missing_source_and_no_evidence(self):
        data,_=fixture()
        for k,v in data.items():
            if isinstance(v,list):data[k]=[]
        data["source_count"]=0;d=report(data);self.assertEqual(d["state"],"awaiting_source");self.assertTrue(all(v is None for v in d["metrics"].values()))
        data["source_count"]=1;self.assertEqual(report(data)["state"],"awaiting_records")
    def test_cohort_history_coverage_and_no_future(self):
        data,_=fixture();data["incomplete_history"]={"won"};d=report(data)
        self.assertEqual(d["coverage"]["cohort_history_unavailable"],1)
        self.assertEqual(d["pipeline"][0]["cohort_reached"],1)
        self.assertEqual(d["pipeline"][0]["cohort_reach_pct"],50)
        with self.assertRaises(ValueError): dashboard.period_bounds(date(2026,1,31),date(2026,1,1))
