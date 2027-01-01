"use strict";
const $=id=>document.getElementById(id);
const esc=v=>String(v??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
let token=null, workspaces=[], brands=[], work="", brand="", role="", tab="dashboard", records={}, edit=null, more={};
const money=(n,c)=>n==null?"—":new Intl.NumberFormat("en",{style:"currency",currency:c}).format(n/100);
const opt=(values,field="name",key="id")=>values.map(v=>`<option value="${esc(v[key])}">${esc(v[field])}</option>`).join("");
const path=()=>`/api/v2/workspaces/${work}/brands/${brand}/crm`;
async function api(url,method="GET",body){const headers={};if(token)headers.Authorization="Bearer "+token;if(body)headers["Content-Type"]="application/json";const r=await fetch(url,{method,headers,body:body?JSON.stringify(body):undefined});if(!r.ok){const d=await r.json().catch(()=>({}));if(r.status===401&&token){signout();}throw Error(typeof d.detail==="string"?d.detail:"Check the submitted fields.");}return r.status===204?null:r.json()}
function message(text,error=false){$("status").innerHTML=text?`<div class="notice ${error?"error":""}">${esc(text)}</div>`:""}
function signout(){pendingClay=null;abmSelected=null;outreachContact=null;outreachRevision=null;outreachFollowup=null;retentionContact=null;retentionSubscription=null;resetWorkflow();resetDashboard();resetIntelligence();resetCampaignOptimization();token=null;workspaces=[];brands=[];records={};work="";brand="";$("workspace").hidden=true;$("login").hidden=false;$("login-form").reset()}
$("login-form").addEventListener("submit",async e=>{e.preventDefault();$("login-error").textContent="";try{const d=Object.fromEntries(new FormData(e.target));token=(await api("/api/v2/auth/login","POST",d)).access_token;e.target.reset();const me=await api("/api/v2/auth/me");$("identity").textContent=me.email;workspaces=(await api("/api/v2/workspaces")).filter(w=>w.mode!=="benchmark");$("login").hidden=true;$("workspace").hidden=false;$("work-select").innerHTML=opt(workspaces.map(w=>({...w,name:w.organization_name+" / "+w.name})));await selectWork()}catch(e){$("login-error").textContent=e.message}});
$("logout").addEventListener("click",async()=>{try{await api("/api/v2/auth/logout","POST")}finally{signout()}});
$("work-select").addEventListener("change",selectWork);$("brand-select").addEventListener("change",selectBrand);
async function selectWork(){work=$("work-select").value;brand="";role=workspaces.find(w=>w.id===work)?.role||"";records={};if(!work){render();return}try{brands=await api(`/api/v2/workspaces/${work}/brands`);$("brand-select").innerHTML=opt(brands);await selectBrand()}catch(e){message(e.message,true)}}
async function selectBrand(){brand=$("brand-select").value;edit=null;await refresh()}
async function refresh(){message("");if(!brand){render();return}try{const names=["accounts","contacts","opportunities","stages","handoffs","sources","assignees"];const result=await Promise.all(names.map(n=>api(path()+"/"+n)));records=Object.fromEntries(names.map((n,i)=>[n,result[i]]));more=Object.fromEntries(names.map((n,i)=>[n,result[i].length===100&&!(["sources","assignees"].includes(n))]));render()}catch(e){message(e.message,true)}}
$("refresh").addEventListener("click",refresh);
document.querySelector("nav").addEventListener("click",e=>{if(e.target.dataset.tab){tab=e.target.dataset.tab;edit=null;render()}});
const canWrite=()=>!["viewer","analyst"].includes(role)&&!!brand;
const sourceOptions=()=>opt(records.sources||[],"source_id");
const names=(key,id)=>records[key]?.find(r=>r.id===id)?.name||"—";
const input=(label,name,value="",type="text",extra="")=>`<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" ${extra}></label>`;
const select=(label,name,options)=>`<label>${label}<select name="${name}" required>${options}</select></label>`;
const empty=text=>`<div class="empty">${text}</div>`;
const table=(heads,rows)=>rows.length?`<div class="table"><table><thead><tr>${heads.map(x=>`<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`:empty("No records in this brand.");
function render(){document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("active",b.dataset.tab===tab));$("page-title").textContent={dashboard:"Revenue intelligence",intelligence:"Churn & forecasting",campaignOptimization:"Campaign optimization",compatibility:"Compatibility monitor",workflows:"Workflow Studio",retention:"Follow-up & retention",outreach:"Outreach & approval",abm:"AI ICP & ABM",prospects:"Prospect discovery",accounts:"Accounts",contacts:"Contacts",pipeline:"Sales pipeline",handoffs:"Sales handoffs",stages:"Pipeline settings"}[tab];$("context").textContent=brand?`${brands.find(b=>b.id===brand)?.name} · ${role}`:"Select an authorized company and brand";
if(!brand){$("body").innerHTML=empty("No authorized operational brands are available. Ask the workspace operator to provision access.");return}
if(tab==="dashboard"){renderDashboard();return}
if(tab==="intelligence"){renderIntelligence();return}
if(tab==="compatibility"){renderCompatibility();return}
if(tab==="campaignOptimization"){renderCampaignOptimization();return}
if(tab==="workflows"){renderWorkflow();return}
if(tab==="retention"){renderRetention();return}
if(tab==="outreach"){renderOutreach();return}
if(tab==="abm"){renderAbm();return}
if(tab==="prospects"){renderProspects();return}
const sourceReady=(records.sources||[]).length>0;
let content=sourceReady?"":'<div class="notice">No approved operational data source. CRM record creation requires a reviewed source authorization.</div>';
const r=records;
if(tab==="accounts"||tab==="contacts"){const isA=tab==="accounts";const rows=(r[tab]||[]).map(x=>`<tr><td>${esc(x.name||"—")}</td><td>${esc(isA?x.domain:names("accounts",x.account_id))}</td><td>${esc(isA?x.industry:x.email)}</td><td>${canWrite()&&sourceReady?`<button class="secondary" data-edit="${x.id}">Edit</button>`:""}</td></tr>`);let form="";
if(canWrite()&&sourceReady){const v=edit||{};form=`<article class="panel"><h2>${edit?"Edit":"Create"} ${isA?"account":"contact"}</h2><form id="entity-form">${select("Source authorization","source_authorization_id",sourceOptions())}${isA?"":select("Account","account_id",opt(r.accounts||[]))}${input("Name","name",v.name||"","text",isA?"required":"")}${isA?input("Domain","domain",v.domain||"")+input("Industry","industry",v.industry||"")+input("Employees","employees",v.employees??"","number","min=0")+input("Country code","country_code",v.country_code||"","text","maxlength=2"):input("Email","email",v.email||"","email")+input("Job title","job_title",v.job_title||"")}<button>Save</button>${edit?'<button type="button" class="secondary" id="cancel-edit">Cancel</button>':""}</form></article>`}
content+=`<div class="grid"><article class="panel"><h2>${(r[tab]||[]).length} ${tab}</h2>${table(isA?["Name","Domain","Industry",""]:["Name","Account","Email",""],rows)}</article>${form}</div>`
if(isA&&canWrite()&&sourceReady)content+=`<article class="panel"><h2>Import reviewed account CSV</h2><p>Use the file ID and SHA-256 from the approved source audit.</p><form id="import-form">${select("Source authorization","source_authorization_id",sourceOptions())}${input("Audited file ID","file_id","","text","required")}${input("File SHA-256","file_sha256","","text","required minlength=64 maxlength=64")}<button>Import accounts</button></form></article>`;}
if(tab==="stages"){content+=`<div class="grid"><article class="panel"><h2>Configured stages</h2>${table(["Order","Stage","Lifecycle","Outcome"],(r.stages||[]).map(s=>`<tr><td>${s.ordinal}</td><td>${esc(s.name)}</td><td>${esc(s.lifecycle)}</td><td>${esc(s.outcome)}</td></tr>`))}</article>${["owner","admin"].includes(role)?`<article class="panel"><h2>Add stage</h2><form id="stage-form">${input("Stage name","name","","text","required")}${input("Code","code","","text","required")}${select("Lifecycle","lifecycle",["lead","trial","mql","sql","opportunity","customer","lost","nurture"].map(x=>`<option>${x}</option>`).join(""))}${select("Outcome","outcome",["open","won","lost"].map(x=>`<option>${x}</option>`).join(""))}${input("Order","ordinal",0,"number","min=0 required")}<button>Add stage</button></form></article>`:""}</div>`}
if(tab==="pipeline"){let leads=r.opportunities||[];content+=`<div class="metrics"><div class="metric"><span>Open opportunities</span><strong>${leads.filter(x=>x.outcome==="open").length}</strong></div><div class="metric"><span>Won opportunities</span><strong>${leads.filter(x=>x.outcome==="won").length}</strong></div><div class="metric"><span>Open handoffs</span><strong>${(r.handoffs||[]).filter(x=>x.state==="open").length}</strong></div></div><article class="panel"><h2>Pipeline board</h2><div class="board">${(r.stages||[]).map(s=>`<section class="column"><h3>${esc(s.name)}</h3>${leads.filter(o=>o.stage_id===s.id).map(o=>`<div class="deal"><strong>${esc(names("accounts",o.account_id))}</strong><span>${money(o.expected_value_minor,o.currency)}</span> <span class="tag">${esc(o.outcome)}</span>${canWrite()&&o.outcome==="open"&&sourceReady?`<form data-transition="${o.id}"><input type="hidden" name="previous_stage_id" value="${o.stage_id}">${select("Move to","next_stage_id",opt(r.stages.filter(x=>x.id!==o.stage_id)))}${input("Reason","reason","","text","required")}${input("Won value (minor units)","won_value_minor","","number","min=0")}<button>Move</button></form><form data-handoff="${o.id}">${select("Team","team",'<option>sales</option><option>partnerships</option>')}${select("Assignee","assigned_to",opt(r.assignees,"email","user_id"))}${input("SLA minutes","sla_minutes",60,"number","min=1 required")}<button class="secondary">Request handoff</button></form>`:""}</div>`).join("")||empty("No opportunities")}</section>`).join("")||empty("Configure pipeline stages first.")}</div></article>`;
if(canWrite()&&sourceReady&&(r.accounts||[]).length&&(r.stages||[]).some(s=>s.outcome==="open"))content+=`<article class="panel"><h2>Open opportunity</h2><form id="opportunity-form"><div class="row">${select("Source authorization","source_authorization_id",sourceOptions())}${select("Account","account_id",opt(r.accounts))}${select("Stage","stage_id",opt(r.stages.filter(s=>s.outcome==="open")))}${input("Expected value (minor units)","expected_value_minor","","number","min=0")}</div><button>Open opportunity</button></form></article>`}
if(tab==="handoffs"){const rows=(r.handoffs||[]).map(h=>`<tr><td>${esc(h.team)}<br><span class="tag">${h.handoff_kind==="reviewed_outreach_v1"?"Reviewed outreach":"Manual"}</span>${h.approved_draft_id?`<small> Draft ${esc(h.approved_draft_id.slice(0,8))}</small>`:""}</td><td>${esc(r.assignees?.find(a=>a.user_id===h.assigned_to)?.email||"Assigned member")}</td><td>${esc(h.due_at)}</td><td><span class="tag">${esc(h.state)}</span></td><td>${canWrite()&&h.state==="open"?`<form data-decision="${h.id}">${select("Decision","decision",'<option>accepted</option><option>rejected</option><option>cancelled</option>')}${input("Reason","reason","","text","required")}<button>Record decision</button></form>`:""}</td></tr>`);content+=`<article class="panel"><h2>Sales and partnership handoffs</h2>${table(["Team","Assigned to","Due","State","Review"],rows)}</article>`}
const shown=tab==="pipeline"?"opportunities":tab;
if(more[shown])content+=`<button class="secondary" data-more="${shown}">Load more ${esc(shown)}</button>`;
$("body").innerHTML=content;if(edit){const f=$("entity-form");if(f){f.elements.source_authorization_id.value=edit.source_authorization_id;if(f.elements.account_id)f.elements.account_id.value=edit.account_id}}
}
$("body").addEventListener("click",async e=>{const moreButton=e.target.closest("[data-more]");if(moreButton){const name=moreButton.dataset.more;try{const next=await api(path()+"/"+name+"?offset="+records[name].length);records[name].push(...next);more[name]=next.length===100;render()}catch(error){message(error.message,true)}return}const b=e.target.closest("[data-edit]");if(b){edit=records[tab].find(x=>x.id===b.dataset.edit);render()}if(e.target.id==="cancel-edit"){edit=null;render()}});
$("body").addEventListener("submit",async e=>{e.preventDefault();const f=e.target;let body=Object.fromEntries(new FormData(f));Object.keys(body).forEach(k=>{if(body[k]==="")body[k]=null});for(const k of ["employees","ordinal","expected_value_minor","won_value_minor","sla_minutes"])if(k in body&&body[k]!==null)body[k]=Number(body[k]);body.request_id=crypto.randomUUID();let url=path(), method="POST";
if(f.id==="entity-form"){url+="/"+tab;if(edit){url+="/"+edit.id;body.request_id=edit.id;method="PUT"}}
else if(f.id==="import-form")url+="/imports/accounts";
else if(f.id==="stage-form")url+="/stages";
else if(f.id==="opportunity-form"){url+="/opportunities";body.currency=brands.find(b=>b.id===brand).default_currency}
else if(f.dataset.transition)url+=`/opportunities/${f.dataset.transition}/transition`;
else if(f.dataset.handoff)url+=`/opportunities/${f.dataset.handoff}/handoffs`;
else if(f.dataset.decision){url+=`/handoffs/${f.dataset.decision}/decision`;delete body.request_id}
else if(f.dataset.campaignForm){return campaignSubmit(f,body)} else if(f.dataset.intelligenceForm){return intelligenceSubmit(f,body)} else if(f.dataset.dashboardForm){return dashboardSubmit(f,body)} else if(f.dataset.workflowForm){return workflowSubmit(f,body)} else if(f.dataset.retentionForm){return retentionSubmit(f,body)} else if(f.dataset.outreachForm){return outreachSubmit(f,body)} else if(f.dataset.abmForm){return abmSubmit(f,body)} else if(f.dataset.providerForm){return providerSubmit(f,body)} else return;
try{await api(url,method,body);edit=null;await refresh();message("Saved.")}catch(e){message(e.message,true)}});

const integrationPath=()=>path().replace(/\/crm$/, "/integrations");
let pendingClay=null;
async function renderProspects(){
 const current=integrationPath();
 $("body").innerHTML=empty("Loading prospect discovery…");
 try{
  const [connections,candidates,evidence]=await Promise.all(["connections","candidates","enrichments"].map(x=>api(current+"/"+x)));
  if(tab!=="prospects"||current!==integrationPath())return;
  const apollo=connections.filter(x=>x.provider==="apollo"&&x.status==="active"),clay=connections.filter(x=>x.provider==="clay"&&x.status==="active");
  const writable=canWrite();
  const search=writable&&apollo.length?`<form data-provider-form="discover">${select("Apollo connection","connection_id",opt(apollo,"provider"))}${input("Company name","name","","text","required minlength=2")}${input("Location","location")}${input("Maximum companies","limit",5,"number","min=1 max=10 required")}<button>Discover companies</button></form>`:empty("An authorized Apollo connection is required to search.");
  const review=candidates.map(c=>`<tr><td>${esc(c.facts.name)}</td><td>${esc(c.facts.primary_domain)}</td><td>${esc(c.status)}</td><td>${writable&&c.status==="discovered"?`<form data-provider-form="review" data-key="${esc(c.id)}">${select("Decision","accept",'<option value="true">Link to CRM</option><option value="false">Reject</option>')}<button>Review</button></form>`:""}</td></tr>`);
  const enrich=writable&&clay.length&&records.accounts?.length?`<form data-provider-form="enrich">${select("Clay connection","connection_id",opt(clay,"provider"))}${select("CRM account","account_id",opt(records.accounts))}<button>Start enrichment</button></form>`:empty("An authorized Clay connection and CRM account are required.");
  const poll=pendingClay&&pendingClay.path===current?`<form data-provider-form="poll"><button>Check enrichment status</button></form>`:"";
  $("body").innerHTML=`<div class="grid"><article class="panel"><h2>Apollo discovery</h2>${search}</article><article class="panel"><h2>Clay firmographics</h2>${enrich}${poll}</article></div><article class="panel"><h2>Review prospects</h2>${table(["Company","Domain","Status","Action"],review)}</article><article class="panel"><h2>Enrichment evidence</h2>${table(["Account","Match","Fields"],evidence.map(x=>`<tr><td>${esc(names("accounts",x.account_id))}</td><td>${esc(x.match_status)}</td><td>${esc(JSON.stringify(x.fields))}</td></tr>`))}</article>`;
 }catch(error){message(error.message,true)}
}
async function providerSubmit(form,body){
 const base=integrationPath(), action=form.dataset.providerForm;
 const button=form.querySelector("button");button.disabled=true;
 try{
  if(action==="discover"){body.limit=Number(body.limit);await api(base+"/discover","POST",body)}
  if(action==="review"){await api(base+`/candidates/${form.dataset.key}/review`,"POST",{accept:body.accept==="true"})}
  if(action==="enrich"){const r=await api(base+"/enrich","POST",body);pendingClay={path:base,body:{...body,run_id:r.run_id}}}
  if(action==="poll"){const r=await api(base+"/enrich","POST",pendingClay.body);if(r.status==="complete")pendingClay=null}
  await refresh();message(action==="enrich"?"Enrichment submitted. Check status to retrieve results.":"Saved.");
 }catch(error){message(error.message,true);button.disabled=false}
}

const abmPath=()=>path().replace(/\/crm$/, "/abm");
let abmSelected=null;
const reviewAllowed=()=>["owner","admin","marketing","sales","partnerships","revops"].includes(role);
function chips(list){return (list||[]).map(v=>`<span class="tag">${esc(v)}</span>`).join(" ")||"—"}
async function renderAbm(){
 const current=abmPath();$("body").innerHTML=empty("Loading ICP and ABM workspace…");
 try{
  const [drafts,profiles,config]=await Promise.all([api(current+"/drafts"),api(current+"/profiles"),api(current+"/configuration")]);
  if(tab!=="abm"||current!==abmPath())return;
  const chosen=profiles.find(p=>p.id===abmSelected?.id&&abmSelected?.path===current)||profiles[0];
  const ranked=chosen?await api(current+`/profiles/${chosen.id}/rank`):[];
  if(tab!=="abm"||current!==abmPath())return;
  const form=canWrite()&&records.sources?.length?`<form data-abm-form="generate">${select("Authorized account source","source_authorization_id",sourceOptions())}<label><input type="checkbox" name="confirm_aggregate_transfer" required> I authorize this aggregated cohort to be sent to ${esc(config.provider)} (${esc(config.model)}).</label><button>Generate ICP suggestion</button></form>`:empty("An approved operational source and write access are required.");
  const cards=drafts.map(d=>{const c=d.draft?.criteria,e=d.draft?.evidence;if(!c)return `<article class="panel"><h3>${esc(d.status)}</h3><p>AI generation unavailable. Check the provider configuration and try a new request.</p></article>`;const approved=profiles.some(p=>p.ai_run_id===d.id);return `<article class="panel"><span class="tag">${approved?"Approved":"Review required"}</span><h3>${esc(e.won_accounts)} recorded-won accounts</h3><small>${esc(d.provider)} · ${esc(d.model)}</small><p>${esc(c.rationale)}</p><p><strong>Industries</strong> ${chips(c.industries)}</p><p><strong>Markets</strong> ${chips(c.countries)}</p><p><strong>Company sizes</strong> ${chips(c.employee_bands)}</p><p><strong>Suggested strategy</strong> ${esc(c.strategy)}</p>${reviewAllowed()&&!approved?`<form data-abm-form="approve" data-id="${esc(d.id)}"><label>Profile version<select name="profile_key"><option value="">Create new profile</option>${profiles.map(p=>`<option value="${esc(p.profile_key)}">Revise profile ${esc(p.profile_key.slice(0,8))} · v${p.version}</option>`).join("")}</select></label><button>Approve ICP</button></form>`:""}</article>`}).join("")||empty("No ICP suggestions yet.");
  const rows=ranked.map(a=>`<tr><td>${esc(a.name)}<small>${esc(a.recommendation)}</small></td><td><strong>${a.score}%</strong></td><td>${a.coverage}%</td><td>${a.details.map(d=>`<span class="tag">${esc(d.field)} · ${esc(d.status)}${d.value?" ("+esc(d.value)+")":""}</span>`).join(" ")}</td><td>${esc(a.target_status||"Unreviewed")}${reviewAllowed()?`<form data-abm-form="target" data-id="${esc(chosen.id)}"><input type="hidden" name="account_id" value="${esc(a.account_id)}">${select("Decision","decision",'<option>approved</option><option>rejected</option><option>archived</option>')}${input("Review rationale","rationale","","text","required maxlength=500")}<button>Save decision</button></form>`:""}</td></tr>`);
  $("body").innerHTML=`<article class="panel"><h2>Generate an ideal customer profile</h2><p>Use approved firmographic counts from recorded-won accounts. At least three accounts and a supported category are required.</p>${form}</article><div class="grid">${cards}</div><article class="panel"><h2>Account prioritization</h2>${chosen?`<form data-abm-form="select-profile">${select("Approved profile","id",profiles.map(p=>`<option value="${esc(p.id)}" ${p.id===chosen.id?"selected":""}>${esc(p.profile_key.slice(0,8))} · v${p.version}</option>`).join(""))}<button>Rank accounts</button></form><p>${esc(chosen.criteria.strategy)}</p>${table(["Account","Fit","Coverage","Evidence","Review"],rows)}`:empty("Approve a profile to rank eligible prospect accounts.")}</article>`;
 }catch(error){message(error.message,true)}
}
async function abmSubmit(form,body){
 const base=abmPath(),action=form.dataset.abmForm,button=form.querySelector("button");button.disabled=true;
 try{
  if(action==="generate"){const r=await api(base+"/drafts","POST",{request_id:body.request_id,source_authorization_id:body.source_authorization_id,confirm_aggregate_transfer:body.confirm_aggregate_transfer==="on"});if(r.status==="failed")throw Error("AI generation failed. Check provider configuration.")}
  if(action==="approve"){const r=await api(base+`/drafts/${form.dataset.id}/approve`,"POST",{profile_key:body.profile_key||null});abmSelected={path:base,id:r.id}}
  if(action==="select-profile")abmSelected={path:base,id:body.id};
  if(action==="target")await api(base+`/profiles/${form.dataset.id}/targets`,"POST",{account_id:body.account_id,decision:body.decision,rationale:body.rationale});
  await renderAbm();message("Saved.");
 }catch(error){message(error.message,true);button.disabled=false}
}

const outreachPath=()=>path().replace(/\/crm$/, "/outreach");
let outreachContact=null,outreachRevision=null,outreachFollowup=null;
const channels=["email","linkedin","whatsapp","call"];
const optionList=values=>values.map(x=>`<option value="${esc(x)}">${esc(x)}</option>`).join("");
async function renderOutreach(){
 const current=outreachPath();$("body").innerHTML=empty("Loading outreach workspace…");
 try{
  const [queue,config,profiles]=await Promise.all([api(current+"/queue"),api(current+"/configuration"),api(abmPath()+"/profiles")]);
  if(tab!=="outreach"||current!==outreachPath())return;
  const contacts=(records.contacts||[]).map(c=>({...c,label:(c.name||c.email||"Contact")+" · "+names("accounts",c.account_id)}));
  const contact=contacts.find(c=>c.id===outreachContact?.id&&outreachContact.path===current)||contacts[0];
  const permission=contact?await api(current+`/permissions/${contact.id}`):{};
  if(tab!=="outreach"||current!==outreachPath())return;
  const revising=outreachRevision?.path===current?queue.find(d=>d.id===outreachRevision.id&&d.latest):null;
  const selected=revising?contacts.find(c=>c.id===revising.contact_id):contact;
  const selectedPermissions=revising&&selected&&selected.id!==contact?.id?await api(current+`/permissions/${selected.id}`):permission;
  if(tab!=="outreach"||current!==outreachPath())return;
  const picker=contacts.length?`<form data-outreach-form="select-contact">${select("Contact","contact_id",contacts.map(c=>`<option value="${esc(c.id)}" ${contact?.id===c.id?"selected":""}>${esc(c.label)}</option>`).join(""))}<button>Check permissions</button></form>`:empty("Add an authorized contact first.");
  const states=channels.map(c=>`<tr><td>${esc(c)}</td><td><span class="tag">${esc(permission[c]?.state||"unknown")}</span></td><td>${permission[c]?.eligible?"Eligible":"Blocked"}</td><td>${esc(permission[c]?.expires_at||"—")}</td></tr>`);
  const permissionForm=contact&&reviewAllowed()&&records.sources?.length?`<form data-outreach-form="permission"><input type="hidden" name="contact_id" value="${esc(contact.id)}">${select("Source authorization","source_authorization_id",sourceOptions())}${select("Channel","channel",optionList(channels))}${select("Recorded state","state",optionList(["unknown","eligible","suppressed","revoked"]))}${input("Evidence reference","evidence_ref","","text","required minlength=3 maxlength=300")}${input("Expiry (optional)","expires_at","","datetime-local")}<button>Record permission evidence</button></form>`:"";
  const interactions=selected?await api(customerPath()+`/interactions/${selected.id}`).catch(()=>[]):[];
  if(tab!=="outreach"||current!==outreachPath())return;
  const followupSelected=outreachFollowup?.path===current&&outreachFollowup.contactId===selected?.id;
  const available=channels.filter(c=>selectedPermissions[c]?.eligible&&(!revising||revising.channel===c));
  const draftForm=selected&&canWrite()&&available.length?`<form data-outreach-form="generate"><input type="hidden" name="contact_id" value="${esc(selected.id)}">${revising?`<input type="hidden" name="previous_draft_id" value="${esc(revising.id)}"><p>Regenerating revision ${revising.revision} for ${esc(selected.label)}</p>`:""}${select("Channel","channel",optionList(available))}${select("Tone","tone",optionList(["professional","friendly","concise","consultative"]))}${select("Language","language",optionList(["English","Danish","German","Swedish","French"]))}${select("Objective","objective",["introduction","meeting","follow-up","reactivation"].map(x=>`<option value="${x}" ${followupSelected&&x==="follow-up"?"selected":""}>${x}</option>`).join(""))}<label>Recorded interaction (required for follow-up)<select name="interaction_id"><option value="">Select an interaction</option>${interactions.map(e=>`<option value="${esc(e.id)}" ${followupSelected&&outreachFollowup.interactionId===e.id?"selected":""}>${esc(e.event_type)} · ${esc(e.occurred_at)}</option>`).join("")}</select></label><label>Approved ABM profile (optional)<select name="profile_id"><option value="">CRM context only</option>${profiles.map(p=>`<option value="${esc(p.id)}">${esc(p.profile_key.slice(0,8))} · v${p.version}</option>`).join("")}</select></label><label><input type="checkbox" name="confirm_context_transfer" required> Authorize minimized business context transfer to ${esc(config.provider)} (${esc(config.model)}).</label><button>${revising?"Regenerate draft":"Generate draft"}</button></form>`:empty("Select a contact with current eligible channel permission.");
  const reviewedHandoffForm=d=>{
   const contact=contacts.find(c=>c.id===d.contact_id);
   const opportunities=(records.opportunities||[]).filter(o=>o.outcome==="open"&&o.contact_id===d.contact_id&&o.account_id===contact?.account_id);
   if(!canWrite()||!records.sources?.length||!d.latest||d.decision!=="approved"||!d.permission.eligible||!opportunities.length||!records.assignees?.length)return "";
   const choices=opportunities.map(o=>({...o,label:names("accounts",o.account_id)+" · "+names("stages",o.stage_id)+" · "+o.id.slice(0,8)}));
   return `<form data-outreach-form="reviewed-handoff" data-id="${esc(d.id)}"><h4>Request reviewed sales handoff</h4>${select("Linked open opportunity","opportunity_id",opt(choices,"label"))}${select("Team","team",optionList(["sales","partnerships"]))}${select("Assignee","assigned_to",opt(records.assignees,"email","user_id"))}${input("SLA minutes","sla_minutes",60,"number","min=1 max=43200 required")}<label><input type="checkbox" name="confirm_link" required> I reviewed this exact draft and verified the selected opportunity. This does not send the message.</label><button class="secondary">Request reviewed handoff</button></form>`;
  };
  const cards=queue.map(d=>`<article class="panel"><div class="row"><h3>${esc(d.channel)} · revision ${d.revision}</h3><span class="tag">${esc(d.queue_status)}</span><span class="tag">${d.permission.eligible?"Channel eligible":"Channel blocked"}</span></div><p>${esc(contacts.find(c=>c.id===d.contact_id)?.label||"Contact")}</p><pre class="outreach-copy">${esc(d.body)}</pre>${d.review_reason?`<p>Review: ${esc(d.review_reason)}</p>`:""}${d.latest&&d.permission.eligible&&canWrite()?`<form data-outreach-form="edit" data-id="${esc(d.id)}"><label>Edit copy<textarea name="body" required maxlength="3000" rows="6">${esc(d.body)}</textarea></label><button>Save new revision</button></form><form data-outreach-form="regenerate" data-id="${esc(d.id)}"><button class="secondary">Regenerate with AI</button></form>`:""}${d.latest&&!d.decision&&reviewAllowed()?`<form data-outreach-form="review" data-id="${esc(d.id)}">${select("Decision","decision",optionList(d.permission.eligible?["approved","rejected"]:["rejected"]))}${input("Review reason","reason","","text","required maxlength=500")}<button>Record decision</button></form>`:""}${reviewedHandoffForm(d)}</article>`).join("")||empty("No outreach drafts yet.");
  $("body").innerHTML=`<div class="grid"><article class="panel"><h2>Channel permission</h2>${picker}${table(["Channel","State","Current eligibility","Expiry"],states)}${permissionForm}</article><article class="panel"><h2>Personalized draft</h2><p>AI drafts require human review. Add the actual sender name before approval.</p>${draftForm}${revising?`<form data-outreach-form="cancel-revision"><button class="secondary">Cancel regeneration</button></form>`:""}</article></div><h2>Approval queue & revision history</h2><div class="grid">${cards}</div>`;
 }catch(error){message(error.message,true)}
}
async function outreachSubmit(form,body){
 const base=outreachPath(),action=form.dataset.outreachForm,button=form.querySelector("button");button.disabled=true;
 try{
  if(action==="select-contact"){outreachContact={path:base,id:body.contact_id};outreachRevision=null;outreachFollowup=null}
  if(action==="permission"){if(body.expires_at)body.expires_at=new Date(body.expires_at).toISOString();await api(base+"/permissions","POST",body)}
  if(action==="generate"){body.confirm_context_transfer=body.confirm_context_transfer==="on";const r=await api(base+"/drafts","POST",body);if(r.status==="failed")throw Error("AI generation failed. Create a new request after checking provider configuration.");outreachRevision=null}
  if(action==="edit")await api(base+`/drafts/${form.dataset.id}/edit`,"POST",body);
  if(action==="review")await api(base+`/drafts/${form.dataset.id}/review`,"POST",{decision:body.decision,reason:body.reason});
  if(action==="reviewed-handoff"){
   const opportunity=body.opportunity_id;
   const request={request_id:body.request_id,approved_draft_id:form.dataset.id,assigned_to:body.assigned_to,team:body.team,sla_minutes:body.sla_minutes,confirm_link:body.confirm_link==="on"};
   await api(path()+`/opportunities/${encodeURIComponent(opportunity)}/reviewed-handoffs`,"POST",request);
   if(base!==outreachPath()||tab!=="outreach")return;
   tab="handoffs";await refresh();message("Reviewed handoff requested. An authorized assignee must accept it separately.");return;
  }
  if(action==="regenerate")outreachRevision={path:base,id:form.dataset.id};
  if(action==="cancel-revision")outreachRevision=null;
  await renderOutreach();message("Saved.");
 }catch(error){message(error.message,true);button.disabled=false}
}

const customerPath=()=>path().replace(/\/crm$/, "/customer-success");
let retentionContact=null,retentionSubscription=null;
const interactionsList=["meeting_held","email_reply","call_completed","support_request","check_in_completed","outreach_recorded"];
const subscriptionStates=["trial","active","paused","cancelled","expired"];
const subscriptionEvents=["trial_started","activated","renewed","paused","cancelled","expired","reactivated","plan_changed"];
const labels=values=>values.map(x=>`<option value="${esc(x)}">${esc(x.replaceAll("_"," "))}</option>`).join("");
const localTime=x=>{const d=x?new Date(x):new Date();return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16)};
async function renderRetention(){
 const current=customerPath();$("body").innerHTML=empty("Loading follow-up and retention workspace…");
 try{
  const [health,recommendations,config]=await Promise.all(["health","recommendations","configuration"].map(x=>api(current+"/"+x)));
  if(tab!=="retention"||current!==customerPath())return;
  const contacts=(records.contacts||[]).map(c=>({...c,label:(c.name||c.email||"Contact")+" · "+names("accounts",c.account_id)}));
  const contact=contacts.find(c=>c.id===retentionContact?.id&&retentionContact.path===current)||contacts[0];
  const events=contact?await api(current+`/interactions/${contact.id}`).catch(()=>[]):[];
  if(tab!=="retention"||current!==customerPath())return;
  const selectContact=contacts.length?`<form data-retention-form="contact">${select("Contact","contact_id",contacts.map(c=>`<option value="${esc(c.id)}" ${contact?.id===c.id?"selected":""}>${esc(c.label)}</option>`).join(""))}<button>View interactions</button></form>`:empty("An authorized CRM contact is required.");
  const activity=contact&&canWrite()&&records.sources?.length?`<form data-retention-form="activity"><input type="hidden" name="account_id" value="${esc(contact.account_id)}"><input type="hidden" name="contact_id" value="${esc(contact.id)}">${select("Authorized source","source_authorization_id",sourceOptions())}${select("Recorded interaction","event_type",labels(interactionsList))}${input("Observed at","occurred_at",localTime(),"datetime-local","required")}${input("Evidence reference","evidence_ref","","text","required minlength=3 maxlength=300")}<button>Record interaction</button></form>`:"";
  const followup=contact&&events.length?`<form data-retention-form="followup" data-id="${esc(contact.id)}" data-event="${esc(events[0].id)}"><button>Draft follow-up in Outreach</button></form>`:"";
  const selected=health.find(h=>h.subscription_id===retentionSubscription?.id&&retentionSubscription.path===current);
  const subscription=reviewAllowed()&&records.accounts?.length&&records.sources?.length?`<form data-retention-form="subscription">${selected?`<input type="hidden" name="subscription_id" value="${esc(selected.subscription_id)}"><input type="hidden" name="account_id" value="${esc(selected.account_id)}"><input type="hidden" name="source_authorization_id" value="${esc(selected.source_authorization_id)}"><input type="hidden" name="external_key" value="${esc(selected.external_key)}"><input type="hidden" name="started_at" value="${esc(selected.started_at)}"><p>Record a new observation for ${esc(selected.name)} · ${esc(selected.external_key)}</p>`:`${select("CRM account","account_id",opt(records.accounts))}${select("Authorized source","source_authorization_id",sourceOptions())}${input("Subscription reference","external_key","","text","required maxlength=150")}${input("Started at","started_at",localTime(),"datetime-local","required")}`}${select("Observed state","state",labels(subscriptionStates))}${select("Observation type","event_type",labels(subscriptionEvents))}${input("Observed at","occurred_at",localTime(),"datetime-local","required")}${input("Evidence reference","evidence_ref","","text","required minlength=3 maxlength=300")}<button>${selected?"Record observation":"Record subscription"}</button></form>${selected?`<form data-retention-form="cancel-subscription"><button class="secondary">Cancel observation</button></form>`:""}`:empty("An authorized account, source and reviewer are required.");
  const rows=health.map(h=>`<tr><td>${esc(h.name)}</td><td>${esc(h.subscription_state)}</td><td><span class="tag">${esc(h.priority)}</span></td><td>${esc(h.reason)}<br>${h.last_interaction_days==null?"Interaction recency unknown":esc(h.last_interaction_days)+" days since recorded interaction"}</td><td>${reviewAllowed()?`<form data-retention-form="select-subscription" data-id="${esc(h.subscription_id)}"><button class="secondary">Record new observation</button></form>`:""}${canWrite()?`<form data-retention-form="generate" data-id="${esc(h.subscription_id)}"><label><input type="checkbox" name="confirm_context_transfer" required> Send minimized state/recency context to ${esc(config.provider)} (${esc(config.model)})</label><button>Suggest retention action</button></form>`:""}</td></tr>`);
  const cards=recommendations.map(r=>{const rec=r.recommendation?.suggestion, evidence=r.recommendation?.evidence;if(!rec)return `<article class="panel"><h3>${esc(r.status)}</h3><p>Generation unavailable. Check configuration and retry with a new request.</p></article>`;return `<article class="panel"><span class="tag">${esc(r.review?.details?.decision||"Review required")}</span><h3>${esc(names("accounts",evidence.account_id))} · ${esc(rec.action.replaceAll("_"," "))}</h3><p>${esc(rec.rationale)}</p><p><strong>Suggested next steps</strong> ${esc(rec.next_steps)}</p><p>Due interval: ${rec.due_days} days · Observed priority: ${esc(evidence.context.priority)}</p>${r.review?.details?.task_id?`<p>Internal task ${esc(r.review.details.task_id.slice(0,8))} · ${esc(r.review.task?.state||"open")} · due ${esc(r.review.task?.due_at||"—")}</p>`:""}${r.review?`<p>Review: ${esc(r.review.details.reason)}</p>`:""}${!r.review&&reviewAllowed()?`<form data-retention-form="review" data-id="${esc(r.id)}">${select("Decision","decision",labels(["approved","rejected"]))}${input("Review reason","reason","","text","required maxlength=500")}<button>Record review</button></form>`:""}</article>`}).join("")||empty("No retention recommendations yet.");
  $("body").innerHTML=`<div class="grid"><article class="panel"><h2>Recorded interactions & follow-up</h2>${selectContact}${table(["Interaction","Observed at"],events.map(e=>`<tr><td>${esc(e.event_type)}</td><td>${esc(e.occurred_at)}</td></tr>`))}${activity}${followup}</article><article class="panel"><h2>Subscription evidence</h2>${subscription}</article></div><article class="panel"><h2>Customer priority</h2><p>Observed subscription state and interaction recency guide prioritization. These indicators are not churn probabilities.</p>${table(["Customer","State","Priority","Evidence","Action"],rows)}</article><h2>Retention recommendation review</h2><div class="grid">${cards}</div>`;
 }catch(error){message(error.message,true)}
}
async function retentionSubmit(form,body){
 const base=customerPath(),action=form.dataset.retentionForm,button=form.querySelector("button");button.disabled=true;
 try{
  if(action==="contact")retentionContact={path:base,id:body.contact_id};
  if(action==="followup"){outreachContact={path:outreachPath(),id:form.dataset.id};outreachRevision=null;outreachFollowup={path:outreachPath(),contactId:form.dataset.id,interactionId:form.dataset.event};tab="outreach";render();return}
  if(action==="activity"){body.occurred_at=new Date(body.occurred_at).toISOString();await api(base+"/interactions","POST",body)}
  if(action==="select-subscription")retentionSubscription={path:base,id:form.dataset.id};
  if(action==="cancel-subscription")retentionSubscription=null;
  if(action==="subscription"){body.started_at=new Date(body.started_at).toISOString();body.occurred_at=new Date(body.occurred_at).toISOString();await api(base+"/subscriptions","POST",body);retentionSubscription=null}
  if(action==="generate"){const r=await api(base+"/recommendations","POST",{request_id:body.request_id,subscription_id:form.dataset.id,confirm_context_transfer:body.confirm_context_transfer==="on"});if(r.status==="failed")throw Error("AI generation failed. Check provider configuration.")}
  if(action==="review")await api(base+`/recommendations/${form.dataset.id}/review`,"POST",{decision:body.decision,reason:body.reason});
  await renderRetention();message("Saved.");
 }catch(error){message(error.message,true);button.disabled=false}
}
