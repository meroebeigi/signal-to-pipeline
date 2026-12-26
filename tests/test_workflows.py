"""Workflow design validation and side-effect-free branch traversal."""
import unittest
from backend import workflow_graph as wg,ai_workflow,ai_icp


def graph():
    return {"nodes":[{"id":"start","kind":"trigger","event_type":"meeting_held"},{"id":"condition","kind":"condition","field":"permission.email","operator":"eq","value":True},{"id":"draft","kind":"ai_draft","channel":"email"},{"id":"review","kind":"human_approval","review_type":"outreach"},{"id":"task","kind":"create_task","task_kind":"review_data"},{"id":"end","kind":"end"}],"edges":[{"source":"start","target":"condition"},{"source":"condition","target":"draft","branch":"true"},{"source":"condition","target":"task","branch":"false"},{"source":"draft","target":"review"},{"source":"review","target":"end"},{"source":"task","target":"end"}]}

class WorkflowTests(unittest.TestCase):
    def test_true_false_and_unknown_paths(self):
        g=wg.validate_graph(graph())
        steps,state=wg.preview(g,{"event_type":"meeting_held","permission.email":True},set())
        self.assertEqual(state,"completed")
        self.assertEqual([x["node_key"] for x in steps],["start","condition","draft","review","end"])
        self.assertTrue(steps[3]["outcome"]["simulation_only"])
        steps,state=wg.preview(g,{"event_type":"meeting_held","permission.email":False},set())
        self.assertEqual(state,"completed")
        self.assertEqual([x["node_key"] for x in steps],["start","condition","task","end"])
        steps,state=wg.preview(g,{"event_type":"meeting_held"},set())
        self.assertEqual((state,steps[-1]["outcome"]["status"]),("failed","blocked"))
    def test_invalid_field_type_and_dispatch_rejected(self):
        g=graph();g["nodes"][1]["field"]="arbitrary.expression"
        with self.assertRaises(ValueError): wg.validate_graph(g)
        g=graph();g["nodes"][1]["value"]="true"
        with self.assertRaises(ValueError): wg.validate_graph(g)
        g=graph();g["nodes"][3]={"id":"review","kind":"enqueue_outreach","channel":"email"}
        with self.assertRaises(ValueError): wg.validate_graph(g)
        g=graph();g["edges"].pop()
        with self.assertRaises(ValueError): wg.validate_graph(g)
    def test_delay_and_model_blocking(self):
        g={"nodes":[{"id":"start","kind":"trigger","event_type":"meeting_held"},{"id":"wait","kind":"delay","seconds":3600},{"id":"prediction","kind":"predict","contract_id":"pending"},{"id":"end","kind":"end"}],"edges":[{"source":"start","target":"wait"},{"source":"wait","target":"prediction"},{"source":"prediction","target":"end"}]}
        steps,state=wg.preview(wg.validate_graph(g),{"event_type":"meeting_held"},set())
        self.assertEqual(state,"failed")
        self.assertEqual(steps[1]["outcome"]["would_wait_seconds"],3600)
        self.assertIn("unavailable",steps[-1]["outcome"]["reason"])
    def test_ai_flat_graph_conversion(self):
        def node(id,kind,parameter="",operator="",value=""): return {"id":id,"kind":kind,"parameter":parameter,"operator":operator,"value":value}
        raw={"nodes":[node("start","trigger","meeting_held"),node("end","end")],"edges":[{"source":"start","target":"end","branch":""}]}
        self.assertEqual(ai_workflow.convert(raw)["nodes"][0]["event_type"],"meeting_held")
        raw["nodes"][0]["parameter"]="arbitrary"
        with self.assertRaises(ai_icp.AIError): ai_workflow.convert(raw)
