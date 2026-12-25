"""Versioned request contracts for the PostgreSQL 2.0 data plane.

These are validation interfaces for the future API, not an ingestion or send service.
The caller supplies separately authenticated context and resolves source grants/IDs in SQL.
"""
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from typing import Annotated, Literal, Union
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue, StrictBool, StringConstraints, TypeAdapter, model_validator
from analysis.v2.eligibility import EligibilityGuard, EligibilityError

Mode = Literal['benchmark', 'operational']
Channel = Literal['email', 'linkedin', 'whatsapp', 'call']
NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Hash = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{64}$')]
Currency = Annotated[str, StringConstraints(pattern=r'^[A-Z]{3}$')]
Country = Annotated[str, StringConstraints(pattern=r'^[A-Z]{2}$')]
AmountMinor = Annotated[int, Field(strict=True, ge=0)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]
Probability = Annotated[Decimal, Field(ge=0, le=1, allow_inf_nan=False)]
Facts = dict[str, JsonValue]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class TrustedContext(StrictModel):
    """Provided by authenticated server context, never derived from submitted JSON."""
    workspace_id: UUID
    brand_id: UUID | None = None
    actor_id: UUID
    mode: Mode

    @model_validator(mode='after')
    def scope_matches_mode(self):
        if (self.mode == 'operational') != (self.brand_id is not None):
            raise ValueError('Operational context requires a brand; benchmark context has no brand')
        return self


class Envelope(TrustedContext):
    schema_version: Literal['2.0']
    kind: str


class Operational(Envelope):
    mode: Literal['operational']
    brand_id: UUID


class SourceBound(Envelope):
    source_id: NonEmpty
    source_authorization_id: UUID


class OperationalSource(SourceBound, Operational):
    mode: Literal['operational']
    brand_id: UUID


class ImportCommand(SourceBound):
    kind: Literal['import']
    origin: Literal['csv','manual','api','webhook']
    file_id: NonEmpty | None = None
    file_sha256: Hash | None = None
    idempotency_key: NonEmpty

    @model_validator(mode='after')
    def file_contract(self):
        if (self.file_id is None) != (self.file_sha256 is None) or (self.origin == 'csv' and not self.file_id):
            raise ValueError('CSV import requires registered file ID and SHA-256 together')
        if self.mode == 'benchmark' and self.origin != 'csv':
            raise ValueError('Benchmark ingestion requires an authorized historical file')
        return self


class AccountCommand(OperationalSource):
    kind: Literal['account_upsert']
    name: NonEmpty
    account_id: UUID | None = None
    import_job_id: UUID | None = None
    external_key: NonEmpty | None = None
    domain: NonEmpty | None = None
    industry: NonEmpty | None = None
    employees: AmountMinor | None = None
    country_code: Country | None = None


class ContactCommand(OperationalSource):
    kind: Literal['contact_upsert']
    account_id: UUID
    contact_id: UUID | None = None
    import_job_id: UUID | None = None
    external_key: NonEmpty | None = None
    name: NonEmpty | None = None
    email: NonEmpty | None = None
    job_title: NonEmpty | None = None


class PartnerCreate(OperationalSource):
    kind: Literal['partner_create']
    name: NonEmpty
    external_key: NonEmpty | None = None


class CampaignCreate(OperationalSource):
    kind: Literal['campaign_create']
    name: NonEmpty
    channel: Literal['email','linkedin','whatsapp','call','web','partner','other']
    market: NonEmpty | None = None


class TouchpointRecord(OperationalSource):
    kind: Literal['touchpoint']
    account_id: UUID
    contact_id: UUID | None = None
    campaign_id: UUID | None = None
    partner_id: UUID | None = None
    external_key: NonEmpty
    channel: NonEmpty
    occurred_at: AwareDatetime
    received_at: AwareDatetime

    @model_validator(mode='after')
    def event_time(self):
        if self.received_at < self.occurred_at:
            raise ValueError('Received time precedes the touchpoint')
        return self


class OpportunityOpen(OperationalSource):
    kind: Literal['opportunity_open']
    account_id: UUID
    contact_id: UUID | None = None
    first_touch_id: UUID | None = None
    stage_id: UUID
    owner_id: UUID | None = None
    currency: Currency
    expected_value_minor: AmountMinor | None = None


class ActivityEvent(OperationalSource):
    kind: Literal['activity_event']
    account_id: UUID
    contact_id: UUID | None = None
    opportunity_id: UUID | None = None
    external_key: NonEmpty
    event_type: NonEmpty
    occurred_at: AwareDatetime
    received_at: AwareDatetime
    facts: Facts

    @model_validator(mode='after')
    def event_time(self):
        if self.received_at < self.occurred_at:
            raise ValueError('Received time precedes the observed event')
        return self


class IntegrationRegistration(OperationalSource):
    kind: Literal['integration_registration']
    provider: Literal['apollo','clay','lemlist','ga4','crm','custom']
    external_account_ref: NonEmpty
    credential_ref: NonEmpty
    scopes: list[NonEmpty]


class ProviderEvent(OperationalSource):
    kind: Literal['provider_event']
    connection_id: UUID
    external_event_id: NonEmpty
    event_type: NonEmpty
    occurred_at: AwareDatetime
    received_at: AwareDatetime
    payload_ref: NonEmpty
    payload_sha256: Hash

    @model_validator(mode='after')
    def event_time(self):
        if self.received_at < self.occurred_at:
            raise ValueError('Received time precedes the provider event')
        return self


class EnrichmentCommand(Operational):
    kind: Literal['enrichment_evidence']
    provider_event_id: UUID
    account_id: UUID
    contact_id: UUID | None = None
    fields: Facts
    observed_at: AwareDatetime
    match_status: Literal['candidate','verified','rejected']
    evidence_ref: NonEmpty


class ProspectReview(Operational):
    kind: Literal['prospect_review']
    candidate_id: UUID
    decision: Literal['verified','rejected','linked']
    account_id: UUID | None = None
    contact_id: UUID | None = None
    reviewed_at: AwareDatetime

    @model_validator(mode='after')
    def linked_account(self):
        if (self.contact_id is not None or self.decision == 'linked') and self.account_id is None:
            raise ValueError('A linked candidate or contact requires an account')
        return self


class ICPReview(Operational):
    kind: Literal['icp_review']
    profile_key: UUID
    version: PositiveInt
    criteria: Facts
    evidence_ref: NonEmpty
    reviewed_at: AwareDatetime
    ai_run_id: UUID | None = None


class ABMTarget(Operational):
    kind: Literal['abm_target_review']
    icp_version_id: UUID
    account_id: UUID
    decision: Literal['approved','rejected','archived']
    rationale: NonEmpty
    evidence_ref: NonEmpty
    reviewed_at: AwareDatetime


class StageTransition(Operational):
    kind: Literal['stage_transition']
    opportunity_id: UUID
    event_id: UUID
    previous_stage_id: UUID
    next_stage_id: UUID
    changed_at: AwareDatetime
    reason: NonEmpty

    @model_validator(mode='after')
    def distinct_stages(self):
        if self.previous_stage_id == self.next_stage_id:
            raise ValueError('A transition must change stages')
        return self


class RoutingRule(Operational):
    kind: Literal['routing_rule']
    rule_key: UUID
    version: PositiveInt
    market: NonEmpty
    acquisition_type: Literal['direct','partner','any']
    team: Literal['sales','partnerships']
    assigned_to: UUID
    priority: AmountMinor
    sla_minutes: PositiveInt


class HandoffRequest(Operational):
    kind: Literal['handoff_request']
    opportunity_id: UUID
    trigger_event_id: UUID
    assigned_to: UUID
    team: Literal['sales','partnerships']
    routing_rule_id: UUID | None = None
    assigned_at: AwareDatetime
    due_at: AwareDatetime

    @model_validator(mode='after')
    def valid_sla(self):
        if self.due_at < self.assigned_at:
            raise ValueError('Handoff SLA precedes assignment')
        return self


class HandoffDecision(Operational):
    kind: Literal['handoff_decision']
    handoff_id: UUID
    decision: Literal['accepted','rejected','cancelled']
    decided_at: AwareDatetime
    reason: NonEmpty


class FeatureSnapshot(SourceBound):
    kind: Literal['feature_snapshot']
    contract_id: NonEmpty
    schema_sha256: Hash
    account_id: UUID | None = None
    opportunity_id: UUID | None = None
    subscription_id: UUID | None = None
    benchmark_record_id: UUID | None = None
    observed_through: AwareDatetime
    cutoff_at: AwareDatetime
    feature_values: Facts
    lineage_ref: NonEmpty

    @model_validator(mode='after')
    def subject_and_time(self):
        if self.observed_through > self.cutoff_at:
            raise ValueError('Observed feature data extends past the prediction cutoff')
        if self.mode == 'benchmark':
            if not self.benchmark_record_id or any((self.account_id,self.opportunity_id,self.subscription_id)):
                raise ValueError('Benchmark snapshot must reference a source-native record without CRM links')
        elif not self.account_id or self.benchmark_record_id:
            raise ValueError('Operational snapshot must reference a CRM account without benchmark links')
        return self


class PredictionRecord(SourceBound):
    kind: Literal['prediction']
    contract_id: NonEmpty
    schema_sha256: Hash
    snapshot_id: UUID
    model_version_id: UUID
    registry_model_id: NonEmpty
    target_name: NonEmpty
    result: Facts
    probability: Probability | None = None
    explanation: Facts | None = None
    predicted_at: AwareDatetime


class IntentObservation(Operational):
    kind: Literal['intent_observation']
    account_id: UUID
    contact_id: UUID | None = None
    event_id: UUID
    prediction_id: UUID | None = None
    method: Literal['human','rule','model']
    label: NonEmpty
    confidence: Probability | None = None
    observed_at: AwareDatetime

    @model_validator(mode='after')
    def model_reference(self):
        if (self.method == 'model') != (self.prediction_id is not None):
            raise ValueError('Model-based intent requires an eligible prediction reference')
        return self


class HealthAlert(Operational):
    kind: Literal['health_alert']
    subscription_id: UUID
    prediction_id: UUID


class ForecastPoint(Operational):
    kind: Literal['forecast_point']
    prediction_id: UUID
    period_start: date
    period_end: date
    metric: NonEmpty
    currency: Currency | None = None
    estimate: Annotated[Decimal,Field(allow_inf_nan=False)]
    lower_bound: Annotated[Decimal,Field(allow_inf_nan=False)] | None = None
    upper_bound: Annotated[Decimal,Field(allow_inf_nan=False)] | None = None

    @model_validator(mode='after')
    def forecast_interval(self):
        if self.period_end < self.period_start or (self.lower_bound is None) != (self.upper_bound is None):
            raise ValueError('Forecast interval or period is incomplete')
        if self.lower_bound is not None and not self.lower_bound <= self.estimate <= self.upper_bound:
            raise ValueError('Forecast estimate is outside the interval')
        return self


class SubscriptionUpsert(OperationalSource):
    kind: Literal['subscription_upsert']
    account_id: UUID
    external_key: NonEmpty
    state: Literal['trial','active','paused','cancelled','expired']
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None

    @model_validator(mode='after')
    def end_state(self):
        if (self.state in ('cancelled','expired')) != (self.ended_at is not None):
            raise ValueError('Subscription end time must match end state')
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError('Subscription end precedes start')
        return self


class SubscriptionEvent(OperationalSource):
    kind: Literal['subscription_event']
    subscription_id: UUID
    event_type: Literal['trial_started','activated','renewed','paused','cancelled','expired','reactivated','plan_changed']
    external_key: NonEmpty
    occurred_at: AwareDatetime
    received_at: AwareDatetime
    evidence_ref: NonEmpty

    @model_validator(mode='after')
    def event_time(self):
        if self.received_at < self.occurred_at:
            raise ValueError('Received time precedes subscription event')
        return self


class RevenueEvent(OperationalSource):
    kind: Literal['revenue_event']
    account_id: UUID
    opportunity_id: UUID | None = None
    subscription_id: UUID | None = None
    external_key: NonEmpty
    event_kind: Literal['invoice','payment','refund','credit']
    amount_minor: AmountMinor
    currency: Currency
    occurred_at: AwareDatetime
    evidence_ref: NonEmpty

    @model_validator(mode='after')
    def financial_subject(self):
        if self.opportunity_id is None and self.subscription_id is None:
            raise ValueError('Revenue evidence requires an opportunity or subscription')
        return self


class CampaignSpend(OperationalSource):
    kind: Literal['campaign_spend']
    campaign_id: UUID
    external_key: NonEmpty
    period_start: date
    period_end: date
    amount_minor: AmountMinor
    currency: Currency

    @model_validator(mode='after')
    def ordered_period(self):
        if self.period_end < self.period_start:
            raise ValueError('Campaign spend period is reversed')
        return self


class AttributionAllocation(Operational):
    kind: Literal['attribution_allocation']
    opportunity_id: UUID
    account_id: UUID
    touchpoint_id: UUID
    method: NonEmpty
    version: NonEmpty
    credit_fraction: Annotated[Decimal, Field(gt=0,le=1,allow_inf_nan=False)]
    calculated_at: AwareDatetime


class AIGenerationRequest(OperationalSource):
    kind: Literal['ai_generation_request']
    purpose: Literal['assistant','icp','outreach','workflow','retention','campaign_optimization']
    request_key: NonEmpty
    provider: NonEmpty
    model_ref: NonEmpty
    input_evidence_ref: NonEmpty


class AIGenerationResult(Operational):
    kind: Literal['ai_generation_result']
    ai_run_id: UUID
    status: Literal['completed','failed']
    output_ref: NonEmpty | None = None
    output_sha256: Hash | None = None
    finished_at: AwareDatetime

    @model_validator(mode='after')
    def completed_evidence(self):
        if (self.output_ref is None) != (self.output_sha256 is None) or (self.status == 'completed' and self.output_ref is None):
            raise ValueError('Completed AI output requires a reference and fingerprint')
        return self


class PermissionEvidence(OperationalSource):
    kind: Literal['permission_event']
    contact_id: UUID
    channel: Channel
    state: Literal['eligible','unknown','suppressed','revoked']
    evidence_ref: NonEmpty
    occurred_at: AwareDatetime
    expires_at: AwareDatetime | None = None

    @model_validator(mode='after')
    def expiry_time(self):
        if self.expires_at is not None and self.expires_at <= self.occurred_at:
            raise ValueError('Permission expiry must follow its observation')
        return self


class OutreachDraft(Operational):
    kind: Literal['outreach_draft']
    draft_group: UUID
    revision: PositiveInt
    contact_id: UUID
    campaign_id: UUID | None = None
    channel: Channel
    body: NonEmpty
    supporting_evidence_ref: NonEmpty
    author_kind: Literal['human','ai']
    generator_ref: NonEmpty | None = None
    ai_run_id: UUID | None = None

    @model_validator(mode='after')
    def generated_provenance(self):
        if (self.author_kind == 'ai') != (self.ai_run_id is not None) or (self.author_kind == 'ai' and self.generator_ref is None):
            raise ValueError('AI draft requires a matching generation run and generator provenance')
        return self


class OutreachReview(Operational):
    kind: Literal['outreach_review']
    draft_id: UUID
    contact_id: UUID
    channel: Channel
    decision: Literal['approved','rejected']
    reason: NonEmpty
    reviewed_at: AwareDatetime


class DispatchRequest(Operational):
    kind: Literal['outreach_dispatch']
    draft_id: UUID
    contact_id: UUID
    channel: Channel
    review_id: UUID
    permission_event_id: UUID
    delivery_mode: Literal['manual','provider']
    connection_id: UUID | None = None
    idempotency_key: NonEmpty

    @model_validator(mode='after')
    def delivery_scope(self):
        if self.delivery_mode == 'provider' and (self.connection_id is None or self.channel != 'email'):
            raise ValueError('Initial automated provider channel supports authorized email only')
        if self.delivery_mode == 'manual' and self.connection_id is not None:
            raise ValueError('Manual dispatch cannot contain a provider connection')
        return self


class DispatchResult(Operational):
    kind: Literal['outreach_dispatch_result']
    dispatch_id: UUID
    delivery_mode: Literal['manual','provider']
    state: Literal['sending','sent','failed','cancelled']
    provider_event_id: UUID | None = None
    external_message_id: NonEmpty | None = None
    sent_at: AwareDatetime | None = None

    @model_validator(mode='after')
    def completion_evidence(self):
        if (self.state == 'sent') != (self.sent_at is not None):
            raise ValueError('Sent time must agree with dispatch state')
        if self.state == 'sent' and self.delivery_mode == 'provider' and (not self.provider_event_id or not self.external_message_id):
            raise ValueError('Provider completion requires actual provider event and message identity')
        if self.provider_event_id is not None and (self.state != 'sent' or self.delivery_mode != 'provider'):
            raise ValueError('Provider evidence is valid only for a sent provider dispatch')
        return self


NodeKey = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9_-]{1,80}$')]


class Node(StrictModel):
    id: NodeKey


class TriggerNode(Node):
    kind: Literal['trigger']
    event_type: NonEmpty


class ConditionNode(Node):
    kind: Literal['condition']
    field: NonEmpty
    operator: Literal['eq','ne','gt','gte','lt','lte','exists']
    value: str | int | float | bool | None = None


class DelayNode(Node):
    kind: Literal['delay']
    seconds: Annotated[int, Field(strict=True, ge=1, le=2592000)]


class PredictNode(Node):
    kind: Literal['predict']
    contract_id: NonEmpty


class DraftNode(Node):
    kind: Literal['ai_draft']
    channel: Channel


class ApprovalNode(Node):
    kind: Literal['human_approval']
    review_type: Literal['outreach']


class DispatchNode(Node):
    kind: Literal['enqueue_outreach']
    channel: Channel


class TaskNode(Node):
    kind: Literal['create_task']
    task_kind: NonEmpty


class StageNode(Node):
    kind: Literal['update_stage']
    stage_id: UUID


class EndNode(Node):
    kind: Literal['end']


WorkflowNode = Annotated[Union[TriggerNode,ConditionNode,DelayNode,PredictNode,DraftNode,ApprovalNode,DispatchNode,TaskNode,StageNode,EndNode],Field(discriminator='kind')]


class WorkflowEdge(StrictModel):
    source: NodeKey
    target: NodeKey
    branch: Literal['true','false'] | None = None


class WorkflowGraph(StrictModel):
    nodes: Annotated[list[WorkflowNode], Field(min_length=1,max_length=100)]
    edges: Annotated[list[WorkflowEdge], Field(max_length=300)]

    @model_validator(mode='after')
    def graph_integrity(self):
        nodes = {node.id: node for node in self.nodes}
        if len(nodes) != len(self.nodes):
            raise ValueError('Workflow node IDs must be unique')
        triggers = [node.id for node in self.nodes if node.kind == 'trigger']
        if len(triggers) != 1:
            raise ValueError('Workflow requires exactly one trigger')
        incoming = {key: [] for key in nodes}
        outgoing = {key: [] for key in nodes}
        edges = set()
        for edge in self.edges:
            if edge.source not in nodes or edge.target not in nodes or (edge.source,edge.target) in edges:
                raise ValueError('Workflow edge is duplicated or references an unknown node')
            if (nodes[edge.source].kind == 'condition') != (edge.branch is not None):
                raise ValueError('Only condition edges require true/false branches')
            edges.add((edge.source,edge.target))
            incoming[edge.target].append(edge.source)
            outgoing[edge.source].append(edge)
        for key,node in nodes.items():
            if node.kind == 'condition' and sorted(edge.branch for edge in outgoing[key]) != ['false','true']:
                raise ValueError('Each condition requires one true and one false edge')
            if node.kind == 'end' and outgoing[key]:
                raise ValueError('An end node cannot have outgoing edges')
        if incoming[triggers[0]] or any(not parents for key,parents in incoming.items() if key != triggers[0]):
            raise ValueError('Every non-trigger node must be reachable from the trigger')
        indegree = {key:len(parents) for key,parents in incoming.items()}
        pending = [triggers[0]]
        reviewed = {}
        while pending:
            key = pending.pop()
            parents = incoming[key]
            prior_approval = bool(parents) and all(reviewed[parent] for parent in parents)
            if nodes[key].kind == 'enqueue_outreach' and not prior_approval:
                raise ValueError('Every path to outbound dispatch requires a human approval node')
            # A new draft invalidates earlier approval; a later review must cover the new revision.
            reviewed[key] = nodes[key].kind == 'human_approval' or (prior_approval and nodes[key].kind != 'ai_draft')
            for edge in outgoing[key]:
                indegree[edge.target] -= 1
                if indegree[edge.target] == 0:
                    pending.append(edge.target)
        if len(reviewed) != len(nodes):
            raise ValueError('Workflow must be acyclic and fully reachable')
        return self


class WorkflowVersion(Operational):
    kind: Literal['workflow_version']
    workflow_key: UUID
    version: PositiveInt
    name: NonEmpty
    graph: WorkflowGraph
    ai_run_id: UUID | None = None


class WorkflowRelease(Operational):
    kind: Literal['workflow_release']
    version_id: UUID
    decision: Literal['approved','rejected']
    reviewed_at: AwareDatetime


class WorkflowRun(Operational):
    kind: Literal['workflow_run']
    version_id: UUID
    release_id: UUID | None = None
    run_mode: Literal['dry_run','live']
    trigger_event_id: UUID
    idempotency_key: NonEmpty

    @model_validator(mode='after')
    def release_required(self):
        if self.run_mode == 'live' and self.release_id is None:
            raise ValueError('Live workflow needs an approved release')
        return self


class WorkflowStep(Operational):
    kind: Literal['workflow_step']
    run_id: UUID
    run_mode: Literal['dry_run','live']
    node_key: NodeKey
    attempt: PositiveInt
    operation: NonEmpty
    side_effect: StrictBool
    dispatch_id: UUID | None = None
    outcome: Facts

    @model_validator(mode='after')
    def side_effect_scope(self):
        if self.run_mode == 'dry_run' and (self.side_effect or self.dispatch_id is not None):
            raise ValueError('Dry run cannot create dispatch or external side effects')
        if self.dispatch_id is not None and not self.side_effect:
            raise ValueError('Dispatch evidence must be marked as a side effect')
        return self


Command = Annotated[Union[ImportCommand,AccountCommand,ContactCommand,PartnerCreate,CampaignCreate,TouchpointRecord,OpportunityOpen,ActivityEvent,IntegrationRegistration,ProviderEvent,EnrichmentCommand,
                          ProspectReview,ICPReview,ABMTarget,StageTransition,RoutingRule,HandoffRequest,HandoffDecision,FeatureSnapshot,PredictionRecord,
                          IntentObservation,HealthAlert,ForecastPoint,SubscriptionUpsert,SubscriptionEvent,RevenueEvent,CampaignSpend,AttributionAllocation,AIGenerationRequest,
                          AIGenerationResult,PermissionEvidence,OutreachDraft,OutreachReview,DispatchRequest,DispatchResult,WorkflowVersion,WorkflowRelease,WorkflowRun,WorkflowStep], Field(discriminator='kind')]
COMMAND_ADAPTER = TypeAdapter(Command)


def canonical_hash(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()


def contract_fingerprint(guard, source_id, contract_id, mode):
    contract = guard.authorize_contract(source_id,contract_id,mode)
    return canonical_hash({'source_id':source_id,'mode':mode,'contract_id':contract_id,'contract':contract})


def validate_command(payload, trusted_context, guard=None):
    """Validate command structure, authenticated scope and registry permission.

    SQL must still resolve actor membership, source authorization, resource links,
    exact current consent/evidence and approval. Nothing sends or mutates a database here.
    """
    command = COMMAND_ADAPTER.validate_python(payload)
    context = TrustedContext.model_validate(trusted_context)
    if any(getattr(command,field) != getattr(context,field) for field in ('workspace_id','brand_id','actor_id','mode')):
        raise EligibilityError('Submitted scope differs from authenticated request context')
    if isinstance(command, SourceBound):
        guard = guard if guard is not None else EligibilityGuard()
        guard.authorize_source(command.source_id,command.mode)
        if isinstance(command,ImportCommand) and command.file_id is not None:
            entry = guard.file_record(command.source_id,command.file_id,command.mode)
            if entry['sha256'] != command.file_sha256:
                raise EligibilityError('Import fingerprint differs from the audited source file')
        if isinstance(command,(FeatureSnapshot,PredictionRecord)):
            contract = guard.authorize_contract(command.source_id,command.contract_id,command.mode)
            if command.schema_sha256 != contract_fingerprint(guard,command.source_id,command.contract_id,command.mode):
                raise EligibilityError('Feature schema fingerprint differs from the enabled contract')
            if isinstance(command,FeatureSnapshot):
                if set(command.feature_values) != set(contract['features']):
                    raise EligibilityError('Snapshot features differ from the approved contract')
                categories = set(contract['categorical_features'])
                for name,value in command.feature_values.items():
                    if value is None:
                        continue
                    if name in categories:
                        valid = isinstance(value,(str,int,bool))
                    else:
                        valid = type(value) in (int,float) and isfinite(value)
                    if not valid:
                        raise EligibilityError(f'Snapshot feature {name} has an incompatible value type')
            if isinstance(command,PredictionRecord):
                if command.target_name != contract['target']:
                    raise EligibilityError('Prediction target differs from the approved contract')
                with guard.open_model(command.registry_model_id,command.source_id,command.contract_id,command.mode):
                    pass
    return command


def export_schema():
    destination = Path(__file__).with_name('data-contracts-v2.schema.json')
    schema = {'$schema':'https://json-schema.org/draft/2020-12/schema','$id':'urn:signal-to-pipeline:command:v2',**COMMAND_ADAPTER.json_schema()}
    destination.write_text(json.dumps(schema,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return destination


if __name__ == '__main__':
    print(export_schema())
