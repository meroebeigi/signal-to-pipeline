"""Pure ICP validation and explainable-fit tests."""
import unittest
from backend import abm, ai_icp

class ABMTests(unittest.TestCase):
    def test_aggregate_distinct_rows_threshold_and_no_identifiers(self):
        rows=[{"industry":"Software","employees":125,"country_code":"DK","name":"not sent","id":i} for i in range(3)]
        rows.append({"industry":"Rare","employees":None,"country_code":"DE"})
        self.assertEqual(abm.aggregate(rows),{"won_accounts":4,"industries":{"Software":3},"countries":{"DK":3},"employee_bands":{"50-199":3}})
    def test_fit_unknown_and_mismatch_are_distinct(self):
        criteria={"industries":["Software"],"countries":["DK"],"employee_bands":["50-199"]}
        result=abm.fit(criteria,{"industry":"Software","employees":None,"country_code":"DE"})
        self.assertEqual((result["score"],result["coverage"]),(33,67))
        self.assertEqual([x["status"] for x in result["details"]],["match","mismatch","unknown"])
    def test_model_cannot_invent_criteria(self):
        evidence={"industries":{"Software":3},"countries":{},"employee_bands":{}}
        data={"industries":["Software"],"countries":[],"employee_bands":[],"rationale":"Observed count.","strategy":"Review target fit."}
        self.assertEqual(ai_icp.validate(data,evidence),data)
        with self.assertRaises(ai_icp.AIError): ai_icp.validate({**data,"industries":["Unknown"]},evidence)
        with self.assertRaises(ai_icp.AIError): ai_icp.validate({**data,"industries":["Software","Software"]},evidence)
    def test_employee_bands(self):
        self.assertEqual([abm.band(x) for x in (None,0,49,50,199,200,999,1000)], [None,"0-49","0-49","50-199","50-199","200-999","200-999","1000+"])
