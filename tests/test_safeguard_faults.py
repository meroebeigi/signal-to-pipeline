"""Fault-injection verification for provider and AI transport; no live credit or personal data."""
import unittest
from unittest.mock import patch
import httpx
from backend import providers, ai_icp


class SafeguardFaultTests(unittest.TestCase):
    def provider_response(self, response):
        client=httpx.Client(transport=httpx.MockTransport(lambda request: response(request)))
        return patch.object(providers.httpx,"Client",return_value=client)

    def test_provider_http_failures_and_secret_redaction(self):
        for status in (301,401,403,429,500,503):
            with self.subTest(status=status),patch.dict("os.environ",{"APOLLO_API_KEY":"structural-secret"}):
                calls=[]
                def reply(request):
                    calls.append(request)
                    self.assertEqual(request.headers["X-Api-Key"],"structural-secret")
                    return httpx.Response(status,text="structural-secret")
                with self.provider_response(reply):
                    with self.assertRaises(providers.ProviderError) as error:
                        providers.request("apollo","GET","/health")
                self.assertEqual(len(calls),1)
                self.assertNotIn("structural-secret",str(error.exception))

    def test_provider_timeout_and_malformed_json(self):
        with patch.dict("os.environ",{"CLAY_API_KEY":"structural-secret"}):
            def timeout(request):
                raise httpx.ReadTimeout("structural-secret",request=request)
            for reply in (timeout,lambda request:httpx.Response(200,text="not-json"),
                          lambda request:httpx.Response(200,json=[])):
                with self.provider_response(reply):
                    with self.assertRaises(providers.ProviderError) as error:
                        providers.request("clay","GET","/health")
                    self.assertNotIn("structural-secret",str(error.exception))

    def test_provider_invalid_nested_response_shapes(self):
        for value in (None,{},42,"invalid"):
            with patch.object(providers,"request",return_value={"organizations":value}):
                with self.assertRaises(providers.ProviderError):
                    providers.discover("Test",None,1)
        for value in (None,{},[None],[{"status":"complete","result":[] }],
                      [{"status":"complete","result":{"Enrich Company":{"domain":42}}}]):
            with patch.object(providers,"request",return_value={"status":"complete","data":value}):
                with self.assertRaises(providers.ProviderError):
                    providers.clay_result("run_1","example.test")

    def test_ai_http_incomplete_and_malformed_envelopes(self):
        responses=[httpx.Response(429,text="structural-secret"),httpx.Response(200,json=[]),
                   httpx.Response(200,json={"choices":[None]}),
                   httpx.Response(200,json={"choices":[{"finish_reason":"length"}]}),
                   httpx.Response(200,json={"choices":[{"finish_reason":"stop","message":{"content":"invalid json"}}]})]
        with patch.object(ai_icp,"PROVIDER","groq"),patch.dict("os.environ",{"GROQ_API_KEY":"structural-secret"}):
            for response in responses:
                client=httpx.Client(transport=httpx.MockTransport(lambda request:response))
                with patch.object(ai_icp.httpx,"Client",return_value=client):
                    with self.assertRaises(ai_icp.AIError) as error:
                        ai_icp.structured("Test",{},{},"test")
                    self.assertNotIn("structural-secret",str(error.exception))
