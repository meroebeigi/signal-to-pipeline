"""Pure outreach copy validation and privacy-boundary tests."""
import unittest
from unittest.mock import patch
from backend import ai_icp,ai_outreach,outreach

class OutreachTests(unittest.TestCase):
    def test_channel_subject_and_length(self):
        data={"subject":"A short introduction","message":"Hello {{CONTACT}}, may we connect?"}
        self.assertEqual(ai_outreach.validate(data,"email"),data)
        with self.assertRaises(ai_icp.AIError): ai_outreach.validate(data,"linkedin")
        with self.assertRaises(ai_icp.AIError): ai_outreach.validate({"subject":"","message":"a"*901},"whatsapp")
        with self.assertRaises(ai_icp.AIError): ai_outreach.validate({"subject":"x\nInjected","message":"Hello there."},"email")
    def test_local_replacement_and_no_unexpected_tokens(self):
        data={"subject":"Hello {{COMPANY}}","message":"Hello {{CONTACT}}, may we connect? {{SENDER}}"}
        rendered=ai_outreach.render(data,"email","Structural contact","Structural company")
        self.assertIn("Subject: Hello Structural company",rendered)
        self.assertIn("Structural contact",rendered)
        self.assertIn("[Sender name]",rendered)
        self.assertEqual(ai_outreach.validate_body("Subject: A\r\n\r\nHello there","email"),"Subject: A\n\nHello there")
        with self.assertRaises(ai_icp.AIError): ai_outreach.validate_body("Missing subject","email")
        with self.assertRaises(ai_icp.AIError): ai_outreach.validate({"subject":"","message":"Hello {{SECRET}}, may we connect?"},"call")
        with self.assertRaises(ai_icp.AIError): ai_outreach.validate({"subject":"","message":"Visit https://example.test now."},"call")
    def test_structured_provider_call_uses_minimized_input(self):
        context={"channel":"call","tone":"professional","language":"English","objective":"introduction","industry":"Software"}
        with patch.object(ai_icp,"structured",return_value={"subject":"","message":"Hello, is now a good time?"}) as model:
            self.assertEqual(ai_outreach.generate(context)["subject"],"")
            self.assertEqual(model.call_args.args[1],context)
            self.assertEqual(model.call_args.args[3],"outreach_copy")
    def test_untrusted_label_filter(self):
        self.assertIsNone(outreach.safe_label("name@example.test"))
        self.assertIsNone(outreach.safe_label("https://example.test"))
        self.assertEqual(outreach.safe_label("Marketing Manager"),"Marketing Manager")
