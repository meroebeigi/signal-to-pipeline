// Run against an isolated in-memory PostgreSQL engine. All structural fixtures are rolled back.
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { PGlite } from '../.deps/node_modules/@electric-sql/pglite/dist/index.js';

const db = new PGlite();
const schema = new URL('../database/v2/001_initial_schema.sql', import.meta.url);
const report = new URL('../database/v2/schema-verification.json', import.meta.url);
const cases = [];
const id = n => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
const [orgA,orgB,wA,wB,wBench,userOwner,userSales,userViewer,userOther,userService,bA,bA2,bB,userPartner] = Array.from({length:14},(_,i)=>id(i+1));
const [authA,authA2,authB,authBench,accountA,accountA2,accountB,contactA,contactA2,contactB,stageLead,stageMql,oppA,eventA] = Array.from({length:14},(_,i)=>id(i+20));
const [jobBench,recordBench,snapshotBench,modelBench,predBench,snapshotA,modelA,predA,permissionA,permissionRevoked,draftA,reviewA,dispatchA,workflowA,releaseA,runA,providerA] = Array.from({length:17},(_,i)=>id(i+50));
const hash = 'a'.repeat(64), schemaHash = 'b'.repeat(64), later = '2024-01-02T00:00:00Z', earlier = '2024-01-01T00:00:00Z';
const q = (sql, params=[]) => db.query(sql,params);
const rows = async (sql,params=[]) => (await q(sql,params)).rows;
async function insert(table, record) {
  const keys=Object.keys(record);
  return q(`INSERT INTO stp.${table} (${keys.join(',')}) VALUES (${keys.map((_,i)=>`$${i+1}`).join(',')})`, keys.map(key=>record[key]));
}
async function check(name, action) { await action(); cases.push({name, passed:true}); }
let savepoint = 0;
async function denied(name, action, codes) {
  const point=`test_${++savepoint}`;
  await db.exec(`SAVEPOINT ${point}`);
  let error;
  try { await action(); } catch (caught) { error=caught; }
  await db.exec(`ROLLBACK TO ${point}; RELEASE ${point}`);
  assert.ok(error,`${name} unexpectedly succeeded`);
  assert.ok(codes.includes(error.code),`${name}: expected ${codes.join('/')} got ${error.code}: ${error.message}`);
  cases.push({name, passed:true, sqlstate:error.code});
}
async function context(workspace, actor) {
  await db.exec('RESET ROLE; SET LOCAL ROLE stp_runtime');
  await q("SELECT set_config('stp.workspace_id',$1,true),set_config('stp.actor_id',$2,true)",[workspace,actor]);
}
const owner = () => db.exec('RESET ROLE');
const brand = (workspace_id,brand_id) => ({workspace_id,brand_id});
const source = source_authorization_id => ({source_authorization_id});
const authRecord = (workspace_id,brand_id,id_,source_id,mode,context_key,authorized_by) => ({workspace_id,brand_id,id:id_,source_id,mode,context_key,status:'active',purpose:'constraint test only',evidence_ref:'test fixture',authorized_by,valid_from:earlier});

async function run() {
  await db.exec(await readFile(schema,'utf8'));
  await db.exec(await readFile(new URL('../database/v2/002_seed_audited_catalog.sql',import.meta.url),'utf8'));
  const version=(await rows('SELECT version() AS version'))[0].version;
  const inventory=(await rows("SELECT count(*)::int AS tables FROM information_schema.tables WHERE table_schema='stp' AND table_type='BASE TABLE'"))[0];
  const policies=(await rows("SELECT count(*)::int AS policies FROM pg_policies WHERE schemaname='stp'"))[0];
  const isolated=(await rows("SELECT count(*)::int AS rls_tables FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='stp' AND c.relrowsecurity"))[0];
  await db.exec('BEGIN');
  try {
    await check('migration creates 54 tables and row-security policies', async()=>{assert.equal(inventory.tables,54); assert.ok(policies.policies>0); assert.ok(isolated.rls_tables>40);});
    await check('catalog seed has six audited benchmark sources, 24 files, four enabled contracts and no operational approval',async()=>{
      const result=(await rows("SELECT (SELECT count(*)::int FROM stp.source_catalog WHERE mode='benchmark') AS sources,(SELECT count(*)::int FROM stp.source_files) AS files,(SELECT count(*)::int FROM stp.feature_contracts WHERE status='enabled') AS contracts,(SELECT count(*)::int FROM stp.source_authorizations) AS grants,(SELECT count(*)::int FROM stp.source_catalog WHERE mode='operational') AS operational"))[0];
      assert.deepEqual(result,{sources:6,files:24,contracts:4,grants:0,operational:0});
    });
    // Minimal inert relational fixtures. No company, customer, model or campaign facts are persisted.
    for (const [id_,name] of [[orgA,'Fixture A'],[orgB,'Fixture B']]) await insert('organizations',{id:id_,name});
    for (const user of [userOwner,userSales,userViewer,userOther,userService,userPartner]) await insert('app_users',{id:user,identity_subject:`fixture:${user}`});
    for (const [id_,organization_id,mode,context_key] of [[wA,orgA,'operational','company'],[wB,orgB,'operational','company'],[wBench,orgA,'benchmark','olist']]) await insert('workspaces',{id:id_,organization_id,name:`fixture:${id_}`,mode,context_key});
    for (const [workspace_id,user_id,role] of [[wA,userOwner,'owner'],[wA,userSales,'sales'],[wA,userViewer,'viewer'],[wA,userService,'service'],[wA,userPartner,'partnerships'],[wB,userOther,'owner'],[wBench,userOwner,'analyst'],[wBench,userService,'service']]) await insert('workspace_members',{workspace_id,user_id,role});
    for (const [workspace_id,id_] of [[wA,bA],[wA,bA2],[wB,bB]]) await insert('brands',{workspace_id,id:id_,name:`fixture:${id_}`,default_currency:'EUR'});
    for (const user_id of [userSales,userViewer,userService,userPartner]) await insert('brand_members',{workspace_id:wA,brand_id:bA,user_id});
    for (const [source_id,mode,context_key,eligibility] of [['fixture_operational','operational','company','approved'],['fixture_benchmark','benchmark','olist','approved'],['fixture_other','benchmark','kkbox','approved'],['fixture_blocked','operational','company','blocked']]) await insert('source_catalog',{source_id,mode,context_key,eligibility,publisher:'test only',source_uri:'fixture',license_terms:'test only',audit_reference:'fixture'});
    await insert('source_files',{source_id:'fixture_benchmark',mode:'benchmark',file_id:'fixture',content_sha256:hash,bytes:1,storage_ref:'fixture'});
    for (const record of [authRecord(wA,bA,authA,'fixture_operational','operational','company',userOwner),authRecord(wA,bA2,authA2,'fixture_operational','operational','company',userOwner),authRecord(wB,bB,authB,'fixture_operational','operational','company',userOther),authRecord(wBench,null,authBench,'fixture_benchmark','benchmark','olist',userService)]) await insert('source_authorizations',record);
    await denied('blocked source cannot receive active authorization',()=>insert('source_authorizations',authRecord(wA,bA,id(90),'fixture_blocked','operational','company',userOwner)),['23514']);
    await denied('independent source cannot join Olist benchmark workspace',()=>insert('source_authorizations',authRecord(wBench,null,id(91),'fixture_other','benchmark','kkbox',userService)),['23503']);
    await denied('benchmark workspace cannot contain brand CRM',()=>insert('brands',{workspace_id:wBench,id:id(92),name:'fixture',default_currency:'EUR'}),['23503']);
    for (const [workspace_id,brand_id,a,account,contact] of [[wA,bA,authA,accountA,contactA],[wA,bA2,authA2,accountA2,contactA2],[wB,bB,authB,accountB,contactB]]) {
      await insert('accounts',{...brand(workspace_id,brand_id),...source(a),id:account,name:'constraint fixture',domain:'fixture.invalid'});
      await insert('contacts',{...brand(workspace_id,brand_id),...source(a),id:contact,account_id:account,email:'fixture@invalid.test'});
    }
    await insert('pipeline_stages',{...brand(wA,bA),id:stageLead,code:'lead',name:'test stage',lifecycle:'lead',outcome:'open',ordinal:0});
    await insert('pipeline_stages',{...brand(wA,bA),id:stageMql,code:'mql',name:'test stage',lifecycle:'mql',outcome:'open',ordinal:1});
    await insert('opportunities',{...brand(wA,bA),...source(authA),id:oppA,account_id:accountA,contact_id:contactA,stage_id:stageLead,outcome:'open',currency:'EUR',created_at:earlier});
    await insert('activity_events',{...brand(wA,bA),...source(authA),id:eventA,account_id:accountA,opportunity_id:oppA,event_type:'fixture',external_key:'event1',facts:'{}',occurred_at:later});
    await check('unscoped runtime cannot read CRM',async()=>{await context('',''); assert.equal((await rows('SELECT * FROM stp.accounts')).length,0);});
    await check('brand-scoped member sees only that brand and tenant',async()=>{await context(wA,userSales); assert.deepEqual((await rows('SELECT id FROM stp.accounts')).map(x=>x.id),[accountA]);});
    await check('security-invoker analytics uses same tenant scope',async()=>{assert.equal((await rows('SELECT * FROM stp.pipeline_summary')).length,1); await context(wB,userOther); assert.equal((await rows('SELECT * FROM stp.pipeline_summary')).length,0);});
    await context(wA,userSales);
    await denied('no direct membership table access',()=>q('SELECT * FROM stp.workspace_members'),['42501']);
    await denied('no cross-tenant create',()=>insert('accounts',{...brand(wB,bB),...source(authB),id:id(93),name:'test'}),['42501']);
    await denied('brand-restricted user cannot write sibling brand',()=>insert('accounts',{...brand(wA,bA2),...source(authA2),id:id(94),name:'test'}),['42501']);
    await context(wA,userOwner);
    await check('workspace owner sees both brands and no external tenant',async()=>assert.equal((await rows('SELECT id FROM stp.accounts')).length,2));
    await denied('composite FK blocks cross-brand contact account',()=>insert('contacts',{...brand(wA,bA),...source(authA),id:id(95),account_id:accountA2}),['23503']);
    await denied('composite FK blocks source authorization of different brand',()=>insert('accounts',{...brand(wA,bA),...source(authA2),id:id(96),name:'test'}),['23503']);
    await denied('opportunity cannot be assigned to viewer',()=>q('UPDATE stp.opportunities SET owner_id=$1 WHERE id=$2',[userViewer,oppA]),['23514']);
    await denied('scope cannot be changed after creation',()=>q('UPDATE stp.accounts SET brand_id=$1 WHERE id=$2',[bA2,accountA]),['23514']);
    await context(wA,userViewer);
    await check('viewer can read granted brand',async()=>assert.equal((await rows('SELECT * FROM stp.accounts')).length,1));
    await denied('viewer cannot insert',()=>insert('accounts',{...brand(wA,bA),...source(authA),id:id(97),name:'test'}),['42501']);
    await context(wA,userSales);
    const link={workspace_id:wA,left_brand_id:bA,left_account_id:accountA,right_brand_id:bA2,right_account_id:accountA2,reviewed_by:userSales,evidence_ref:'fixture'};
    await denied('cross-brand link requires access to both brands',()=>insert('account_links',link),['42501']);
    await context(wA,userOwner); await check('reviewed cross-brand link is allowed for owner',()=>insert('account_links',{...link,reviewed_by:userOwner}));
    await denied('duplicate provider/activity event is rejected',()=>insert('activity_events',{...brand(wA,bA),...source(authA),account_id:accountA,event_type:'fixture',external_key:'event1',occurred_at:later,facts:'{}'}),['23505']);
    await denied('stage cannot change without matching history',()=>q('UPDATE stp.opportunities SET stage_id=$1 WHERE id=$2',[stageMql,oppA]),['23514']);
    await check('stage transition has exact opportunity history',async()=>{const transition=id(100); await insert('stage_history',{...brand(wA,bA),id:transition,opportunity_id:oppA,event_id:eventA,previous_stage_id:stageLead,next_stage_id:stageMql,actor_id:userOwner,changed_at:later,reason:'fixture'}); await q('UPDATE stp.opportunities SET stage_id=$1,current_transition_id=$2 WHERE id=$3',[stageMql,transition,oppA]); assert.equal((await rows('SELECT stage_id FROM stp.opportunities WHERE id=$1',[oppA]))[0].stage_id,stageMql);});
    await denied('recorded lifecycle actor cannot be impersonated',()=>insert('stage_history',{...brand(wA,bA),opportunity_id:oppA,event_id:eventA,previous_stage_id:stageLead,next_stage_id:stageMql,actor_id:userSales,changed_at:later,reason:'fixture'}),['42501']);
    await denied('immutable activity history cannot be updated',()=>q("UPDATE stp.activity_events SET event_type='changed' WHERE id=$1",[eventA]),['42501']);
    await owner();
    await insert('feature_contracts',{source_id:'fixture_benchmark',mode:'benchmark',contract_id:'fixture',schema_sha256:schemaHash,status:'enabled',features:'["fixture"]',target_name:'fixture_target',feature_window:'test',outcome_window:'test',split_policy:'test'});
    await insert('feature_contracts',{source_id:'fixture_benchmark',mode:'benchmark',contract_id:'deferred',schema_sha256:schemaHash,status:'deferred',features:'["fixture"]',target_name:'fixture_target',feature_window:'test',outcome_window:'test',split_policy:'test'});
    const importRecord={workspace_id:wBench,id:jobBench,source_authorization_id:authBench,source_id:'fixture_benchmark',mode:'benchmark',origin:'csv',file_id:'fixture',file_sha256:hash,idempotency_key:'fixture',initiated_by:userService,status:'pending'};
    await context(wBench,userOwner);
    await denied('benchmark analyst is read-only',()=>insert('import_jobs',importRecord),['42501']);
    await context(wBench,userService); await check('trusted benchmark service can register an authorized import',()=>insert('import_jobs',importRecord));
    const benchmark={workspace_id:wBench,id:recordBench,source_authorization_id:authBench,source_id:'fixture_benchmark',mode:'benchmark',import_job_id:jobBench,file_id:'fixture',file_sha256:hash,native_table:'fixture',row_locator:'constraint-fixture',native_key:'{"test":true}'};
    await check('benchmark record references exact import source and file',()=>insert('benchmark_records',benchmark));
    const snapshot={workspace_id:wBench,id:snapshotBench,source_authorization_id:authBench,source_id:'fixture_benchmark',mode:'benchmark',contract_id:'fixture',schema_sha256:schemaHash,benchmark_record_id:recordBench,observed_through:earlier,cutoff_at:later,feature_values:'{"fixture":null}',lineage_ref:'constraint fixture'};
    await denied('deferred feature contract blocks snapshot',()=>insert('feature_snapshots',{...snapshot,contract_id:'deferred'}),['23514']);
    await denied('snapshot cannot include non-contract features',()=>insert('feature_snapshots',{...snapshot,feature_values:'{"extra":true}'}),['23514']);
    await check('enabled contract allows matching historical snapshot',()=>insert('feature_snapshots',snapshot));
    await owner(); await insert('model_versions',{workspace_id:wBench,id:modelBench,source_authorization_id:authBench,source_id:'fixture_benchmark',mode:'benchmark',contract_id:'fixture',schema_sha256:schemaHash,registry_model_id:'fixture',model_version:'fixture',status:'registered',artifact_sha256:hash,evaluation_sha256:hash,evaluation_ref:'test only',training_manifest_ref:'test only',trained_at:later});
    await context(wBench,userService);
    const prediction={workspace_id:wBench,id:predBench,source_authorization_id:authBench,source_id:'fixture_benchmark',mode:'benchmark',contract_id:'fixture',schema_sha256:schemaHash,snapshot_id:snapshotBench,model_version_id:modelBench,target_name:'fixture_target',result:'{}',predicted_at:later};
    await denied('unapproved model blocks prediction',()=>insert('predictions',prediction),['23514']);
    await owner(); await q("UPDATE stp.model_versions SET status='approved' WHERE id=$1",[modelBench]); await context(wBench,userService);
    await denied('wrong target blocks compatible model prediction',()=>insert('predictions',{...prediction,target_name:'other'}),['23514']);
    await check('approved compatible artifact metadata permits prediction record',()=>insert('predictions',prediction));
    await context(wA,userOwner);
    await check('benchmark predictions invisible to operational workspace',async()=>assert.equal((await rows('SELECT id FROM stp.predictions')).length,0));
    await denied('cross-workspace prediction artifact rejected',()=>insert('predictions',{...prediction,workspace_id:wA,brand_id:bA,mode:'operational'}),['23514','23503','42501']);
    // Outreach fixtures represent policy test metadata only. No sending service is connected.
    await insert('permission_events',{...brand(wA,bA),...source(authA),id:permissionA,contact_id:contactA,channel:'email',state:'eligible',evidence_ref:'test only',occurred_at:earlier});
    await insert('channel_permissions',{...brand(wA,bA),contact_id:contactA,channel:'email',current_event_id:permissionA,state:'eligible'});
    await insert('outreach_drafts',{...brand(wA,bA),id:draftA,draft_group:id(110),revision:1,contact_id:contactA,channel:'email',body:'inert constraint fixture',supporting_evidence_ref:'fixture',author_kind:'human',created_by:userOwner});
    const review={...brand(wA,bA),id:reviewA,draft_id:draftA,contact_id:contactA,channel:'email',decision:'approved',reviewer_id:userOwner,reason:'test only'};
    const dispatch={...brand(wA,bA),id:dispatchA,draft_id:draftA,contact_id:contactA,channel:'email',review_id:reviewA,permission_event_id:permissionA,delivery_mode:'manual',idempotency_key:'test',requested_by:userOwner};
    await denied('dispatch cannot reference missing human approval',()=>insert('outreach_dispatches',dispatch),['23503']);
    await context(wA,userService); await denied('service cannot approve outreach',()=>insert('outreach_reviews',{...review,reviewer_id:userService}),['42501']);
    await context(wA,userOwner); await check('human approved revision and current permission allow queued metadata',async()=>{await insert('outreach_reviews',review); await insert('outreach_dispatches',dispatch);});
    await denied('cannot skip send transition',()=>q("UPDATE stp.outreach_dispatches SET state='sent',sent_at=now() WHERE id=$1",[dispatchA]),['23514']);
    await insert('permission_events',{...brand(wA,bA),...source(authA),id:permissionRevoked,contact_id:contactA,channel:'email',state:'revoked',evidence_ref:'test only',occurred_at:later});
    await q("UPDATE stp.channel_permissions SET current_event_id=$1,state='revoked' WHERE contact_id=$2",[permissionRevoked,contactA]);
    await denied('revoked permission blocks previously queued dispatch',()=>q("UPDATE stp.outreach_dispatches SET state='sending' WHERE id=$1",[dispatchA]),['23514']);
    await q("UPDATE stp.outreach_dispatches SET state='cancelled' WHERE id=$1",[dispatchA]);
    await insert('workflow_versions',{...brand(wA,bA),id:workflowA,workflow_key:id(120),version:1,name:'fixture',schema_version:'2.0',graph:'{}',graph_sha256:hash,created_by:userOwner});
    const runRecord={...brand(wA,bA),id:runA,version_id:workflowA,run_mode:'live',state:'queued',trigger_event_id:eventA,idempotency_key:'fixture',requested_by:userOwner};
    await denied('live workflow requires approved exact release',()=>insert('workflow_runs',runRecord),['23514']);
    await check('dry run allowed without live release',()=>insert('workflow_runs',{...runRecord,run_mode:'dry_run'}));
    await denied('existing dry run cannot be converted into live',()=>q("UPDATE stp.workflow_runs SET run_mode='live' WHERE id=$1",[runA]),['23514']);
    await denied('dry-run workflow cannot record a side effect',()=>insert('workflow_steps',{...brand(wA,bA),run_id:runA,run_mode:'dry_run',node_key:'fixture',attempt:1,operation:'test',side_effect:true,dispatch_id:dispatchA,outcome:'{}'}),['23514']);
    const route=id(140);
    await owner(); await insert('routing_rules',{...brand(wA,bA),id:route,rule_key:id(141),version:1,market:'fixture',acquisition_type:'partner',team:'partnerships',assigned_to:userPartner,priority:1,sla_minutes:60}); await context(wA,userOwner);
    const handoff={...brand(wA,bA),opportunity_id:oppA,trigger_event_id:eventA,assigned_to:userPartner,team:'partnerships',routing_rule_id:route,state:'open',assigned_at:earlier,due_at:later};
    await denied('handoff cannot misstate the reviewed route team',()=>insert('handoffs',{...handoff,team:'sales'}),['23514']);
    await denied('handoff assignee must match referenced route',()=>insert('handoffs',{...handoff,assigned_to:userOwner}),['23503']);
    await check('handoff references versioned route and explicit SLA',()=>insert('handoffs',handoff));
    await context(wA,userSales);
    await denied('unassigned salesperson cannot accept partner handoff',()=>q("UPDATE stp.handoffs SET state='accepted',decided_by=$1,decided_at=$2 WHERE opportunity_id=$3",[userSales,later,oppA]),['23514']);
    await context(wA,userPartner);
    await check('assigned Partnerships owner can accept handoff',()=>q("UPDATE stp.handoffs SET state='accepted',decided_by=$1,decided_at=$2 WHERE opportunity_id=$3",[userPartner,later,oppA]));
    await context(wA,userOwner);

    const aiRun=id(142); await insert('ai_runs',{...brand(wA,bA),...source(authA),id:aiRun,purpose:'outreach',request_key:'fixture-ai',provider:'fixture',model_ref:'fixture',input_evidence_ref:'fixture',status:'queued',requested_by:userOwner,created_at:earlier});
    const aiDraft={...brand(wA,bA),id:id(143),draft_group:id(144),revision:1,contact_id:contactA,channel:'email',body:'inert constraint fixture',supporting_evidence_ref:'fixture',author_kind:'ai',generator_ref:'fixture',created_by:userOwner,ai_run_id:aiRun};
    await denied('AI draft cannot use an unfinished generation run',()=>insert('outreach_drafts',aiDraft),['23514']);
    await q("UPDATE stp.ai_runs SET status='completed',output_ref='fixture',output_sha256=$1,finished_at=$2 WHERE id=$3",[hash,later,aiRun]);
    await check('AI draft links to completed matching source evidence run',()=>insert('outreach_drafts',aiDraft));
    await check('approved exact workflow version can run live',async()=>{
      await insert('workflow_releases',{...brand(wA,bA),id:releaseA,version_id:workflowA,decision:'approved',reviewer_id:userOwner});
      await insert('workflow_runs',{...runRecord,id:id(122),release_id:releaseA,idempotency_key:'fixture-live'});
    });
    const touch1=id(123), touch2=id(124);
    for (const [touch,external_key] of [[touch1,'fixture-touch1'],[touch2,'fixture-touch2']]) await insert('touchpoints',{...brand(wA,bA),...source(authA),id:touch,account_id:accountA,channel:'fixture',external_key,occurred_at:earlier});
    const allocation={...brand(wA,bA),opportunity_id:oppA,account_id:accountA,touchpoint_id:touch1,method:'fixture',version:'1',credit_fraction:'0.7',calculated_at:later};
    await check('attribution credit within one is accepted',()=>insert('attribution_allocations',allocation));
    await denied('attribution credit above one is rejected',()=>insert('attribution_allocations',{...allocation,touchpoint_id:touch2,credit_fraction:'0.4'}),['23514']);
    await denied('initial touchpoint cannot be rewritten',()=>q('UPDATE stp.opportunities SET first_touch_id=$1 WHERE id=$2',[touch1,oppA]),['23514']);
    const permissionNew=id(125), draftNew=id(126), reviewNew=id(127), dispatchNew=id(128), connectionBad=id(129);
    await insert('permission_events',{...brand(wA,bA),...source(authA),id:permissionNew,contact_id:contactA,channel:'email',state:'eligible',evidence_ref:'test only',occurred_at:'2024-01-03T00:00:00Z'});
    await q("UPDATE stp.channel_permissions SET current_event_id=$1,state='eligible' WHERE contact_id=$2",[permissionNew,contactA]);
    await insert('outreach_drafts',{...brand(wA,bA),id:draftNew,draft_group:id(130),revision:1,contact_id:contactA,channel:'email',body:'inert constraint fixture',supporting_evidence_ref:'fixture',author_kind:'human',created_by:userOwner});
    await insert('outreach_reviews',{...review,id:reviewNew,draft_id:draftNew});
    await owner();
    for(const [conn,provider] of [[providerA,'lemlist'],[connectionBad,'apollo']]) await insert('integration_connections',{...brand(wA,bA),...source(authA),id:conn,provider,external_account_ref:'fixture',credential_ref:'fixture vault reference',scopes:'[]',status:'active'});
    await context(wA,userOwner);
    const automated={...dispatch,id:dispatchNew,draft_id:draftNew,review_id:reviewNew,permission_event_id:permissionNew,delivery_mode:'provider',connection_id:providerA,idempotency_key:'test-auto'};
    await denied('wrong provider cannot queue automated email',()=>insert('outreach_dispatches',{...automated,connection_id:connectionBad}),['23514']);
    await check('authorized provider and approval permit queued dispatch metadata',()=>insert('outreach_dispatches',automated));
    await denied('provider completion requires matching provider evidence',async()=>{await q("UPDATE stp.outreach_dispatches SET state='sending' WHERE id=$1",[dispatchNew]); await q("UPDATE stp.outreach_dispatches SET state='sent',sent_at=now(),external_message_id='fixture' WHERE id=$1",[dispatchNew]);},['23514']);
    await owner(); await q("UPDATE stp.source_authorizations SET status='revoked' WHERE id=$1",[authA]); await context(wA,userOwner);
    await denied('revoked provider source blocks execution of queued email',()=>q("UPDATE stp.outreach_dispatches SET state='sending' WHERE id=$1",[dispatchNew]),['23514']);
    await denied('revoked source denies new CRM ingestion',()=>insert('accounts',{...brand(wA,bA),...source(authA),id:id(121),name:'test'}),['23514']);
    await check('revocation preserves historical account visibility',async()=>assert.equal((await rows('SELECT count(*)::int AS n FROM stp.accounts WHERE id=$1',[accountA]))[0].n,1));
  } finally { await db.exec('ROLLBACK'); }
  const result={engine:version,schema_tables:inventory.tables,catalog:{benchmark_sources:6,verified_file_refs:24,enabled_contracts:4,operational_sources:0},rls_tables:isolated.rls_tables,policies:policies.policies,tests:cases,passed:cases.length,fixture_persistence:'none; transaction rolled back',native_postgresql_server_tested:false};
  await writeFile(report,JSON.stringify(result,null,2)+'\n');
  console.log(`Passed ${cases.length} schema/security checks across ${inventory.tables} tables.`);
}
try { await run(); } catch(error) { console.error(error.message,error.code,error.detail,error.stack); process.exitCode=1; } finally { await db.close(); }
