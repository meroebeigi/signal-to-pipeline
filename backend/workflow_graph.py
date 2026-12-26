"""Constrained workflow graph validation and deterministic, side-effect-free traversal."""
from math import isfinite
from database.v2.contracts import WorkflowGraph
from backend import customer_evidence as ce

TRIGGERS=(*ce.INTERACTIONS,"stage_transition","handoff_requested","handoff_decided","opportunity_opened")
CHANNELS=("email","linkedin","whatsapp","call")
TASKS=("qualify_account","review_customer_needs","schedule_followup","review_retention","review_data")
FIELD_TYPES={"event_type":"string","account.industry":"string","account.country_code":"string","account.employees":"number","has_contact":"boolean","lifecycle":"string","icp_fit":"number","retention_priority":"string",**{f"permission.{c}":"boolean" for c in CHANNELS}}
OPERATORS=("eq","ne","gt","gte","lt","lte","exists")


def validate_graph(value):
    graph=WorkflowGraph.model_validate(value)
    outgoing={node.id:[] for node in graph.nodes}
    for edge in graph.edges: outgoing[edge.source].append(edge)
    for node in graph.nodes:
        if node.kind=="enqueue_outreach": raise ValueError("External delivery is outside the current workflow scope")
        if node.kind not in ("end","condition") and len(outgoing[node.id])!=1:
            raise ValueError("Every non-condition action requires exactly one next node")
        if node.kind=="trigger" and node.event_type not in TRIGGERS: raise ValueError("Unsupported trigger event")
        if node.kind=="create_task" and node.task_kind not in TASKS: raise ValueError("Unsupported task kind")
        if node.kind=="condition":
            target=FIELD_TYPES.get(node.field)
            if target is None: raise ValueError("Unsupported condition field")
            if node.operator=="exists":
                if node.value is not None: raise ValueError("Exists condition must not contain a value")
            else:
                types={"string":str,"number":(int,float),"boolean":bool}
                valid=isinstance(node.value,types[target])
                if target=="number": valid=valid and not isinstance(node.value,bool) and abs(node.value)<=1e12 and isfinite(node.value)
                if not valid: raise ValueError("Condition value must match the field's type")
                if node.operator in ("gt","gte","lt","lte") and target!="number": raise ValueError("Ordering requires a numeric field")
                if target=="string" and len(node.value)>160: raise ValueError("Condition value too long")
    if not any(n.kind=="end" for n in graph.nodes): raise ValueError("Workflow must end explicitly")
    return graph


def compare(operator,actual,expected):
    if operator=="exists": return actual is not None
    if actual is None: return None
    if operator=="eq": return actual==expected
    if operator=="ne": return actual!=expected
    if not isinstance(actual,(int,float)) or isinstance(actual,bool): return None
    return {"gt":lambda:actual>expected,"gte":lambda:actual>=expected,"lt":lambda:actual<expected,"lte":lambda:actual<=expected}[operator]()


def preview(graph,context,stage_ids):
    nodes={n.id:n for n in graph.nodes}
    edges={n.id:[] for n in graph.nodes}
    for edge in graph.edges: edges[edge.source].append(edge)
    node=next(n for n in graph.nodes if n.kind=="trigger")
    trace=[]
    cumulative_delay=0
    while True:
        status="preview"; outcome={}
        edge=None
        if node.kind=="trigger":
            if context["event_type"]!=node.event_type: status="blocked"; outcome={"reason":"Trigger event type does not match"}
            else: outcome={"event_type":node.event_type}
        elif node.kind=="condition":
            value=context.get(node.field)
            decision=compare(node.operator,value,node.value)
            if decision is None: status="blocked"; outcome={"reason":"Condition evidence unavailable","field":node.field}
            else:
                branch="true" if decision else "false"
                outcome={"field":node.field,"observed":value,"branch":branch}
                edge=next(e for e in edges[node.id] if e.branch==branch)
        elif node.kind=="delay":
            cumulative_delay+=node.seconds; outcome={"would_wait_seconds":node.seconds,"cumulative_delay_seconds":cumulative_delay}
        elif node.kind=="predict": status="blocked"; outcome={"reason":"Operational prediction execution is unavailable in Workflow Studio","contract_id":node.contract_id}
        elif node.kind=="ai_draft":
            if context.get(f"permission.{node.channel}") is not True: status="blocked"; outcome={"reason":"Current channel permission unavailable","channel":node.channel}
            else: outcome={"would_prepare_draft":node.channel}
        elif node.kind=="human_approval": outcome={"would_require_human_review":True,"simulation_only":True}
        elif node.kind=="create_task": outcome={"would_create_internal_task":node.task_kind}
        elif node.kind=="update_stage":
            if node.stage_id not in stage_ids or not context.get("has_opportunity"): status="blocked"; outcome={"reason":"Scoped stage or opportunity unavailable"}
            else: outcome={"would_update_stage":str(node.stage_id)}
        elif node.kind=="end": status="completed"; outcome={"message":"End of preview"}
        trace.append({"node_key":node.id,"operation":node.kind,"outcome":{"status":status,**outcome}})
        if status in ("blocked","completed"): return trace,"failed" if status=="blocked" else "completed"
        node=nodes[(edge or edges[node.id][0]).target]
