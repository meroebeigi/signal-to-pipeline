"""Provider mapping and error behavior tests (no external credit usage)."""
import unittest
from unittest.mock import patch
from backend import providers

class ProviderTests(unittest.TestCase):
    def test_company_search_allowlist_and_limit(self):
        data={"organizations":[{"id":"one","name":"Structural","primary_domain":"example.test","email":"private"}]}
        with patch.object(providers,"request",return_value=data) as call:
            self.assertEqual(providers.discover("Structural","Denmark",1),[("one",{"name":"Structural","primary_domain":"example.test"})])
            self.assertEqual(call.call_args.args[2],"/mixed_companies/search")
    def test_clay_start_and_poll(self):
        with patch.object(providers,"request",return_value={"routine_run_id":"run_1"}) as call:
            self.assertEqual(providers.start_clay("example.test"),"run_1")
            self.assertEqual(call.call_args.args[3]["items"][0]["inputs"],{"Company Identifier":"example.test"})
        with patch.object(providers,"request",return_value={"status":"in_progress"}):
            self.assertIsNone(providers.clay_result("run_1","example.test"))
        response={"status":"complete","data":[{"status":"complete","result":{"Enrich Company":{"domain":"example.test","name":"Structural","email":"private"}}}]}
        with patch.object(providers,"request",return_value=response):
            self.assertEqual(providers.clay_result("run_1","example.test"),{"domain":"example.test","name":"Structural"})
            with self.assertRaises(providers.ProviderError): providers.clay_result("run_1","other.test")
    def test_invalid_domain_and_run(self):
        for invalid in ("http://example.test","someone@example.test","abc","a..test"):
            with self.assertRaises(ValueError): providers.domain(invalid)
        with self.assertRaises(ValueError): providers.clay_result("../../private","example.test")
    def test_missing_credential(self):
        with patch.dict("os.environ",{"APOLLO_API_KEY":""}):
            with self.assertRaises(providers.ProviderError): providers.discover("Company",None,1)
