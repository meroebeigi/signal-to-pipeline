"use strict";
const workflowPath=()=>path().replace(/\/crm$/, "/workflows");
const workflowKinds=["trigger","condition","delay","predict","ai_draft","human_approval","create_task","update_stage","end"];
const nodeLabel={trigger:"Trigger",condition:"Condition",delay:"Delay",predict:"Prediction (blocked if unavailable)",ai_draft:"AI draft",human_approval:"Human approval",create_task:"Internal task",update_stage:"Update stage",end:"End"};
const wfOptions=(values,chosen)=>values.map(v=>`<option value="${esc(v)}" ${v===chosen?"selected":""}>${esc(v.replaceAll("_"," "))}</option>`).join("");
const wfSelect=(label,name,values,chosen)=>`<label>${label}<select name="${name}">${wfOptions(values,chosen)}</select></label>`;
const templates={
 followup:{nodes:[{id:"start",kind:"trigger",event_type:"meeting_held"},{id:"eligible",kind:"condition",field:"permission.email",operator:"eq",value:true},{id:"draft",kind:"ai_draft",channel:"email"},{id:"review",kind:"human_approval",review_type:"outreach"},{id:"task",kind:"create_task",task_kind:"review_data"},{id:"end",kind:"end"}],edges:[{source:"start",target:"eligible",branch:null},{source:"eligible",target:"draft",branch:"true"},{source:"eligible",target:"task",branch:"false"},{source:"draft",target:"review",branch:null},{source:"review",target:"end",branch:null},{source:"task",target:"end",branch:null}]},
 retention:{nodes:[{id:"start",kind:"trigger",event_type:"support_request"},{id:"priority",kind:"condition",field:"retention_priority",operator:"eq",value:"high"},{id:"retain",kind:"create_task",task_kind:"review_retention"},{id:"check",kind:"create_task",task_kind:"review_customer_needs"},{id:"end",kind:"end"}],edges:[{source:"start",target:"priority",branch:null},{source:"priority",target:"retain",branch:"true"},{source:"priority",target:"check",branch:"false"},{source:"retain",target:"end",branch:null},{source:"check",target:"end",branch:null}]}
};
let studio={scope:null,config:null,versions:[],triggers:[],runs:[],graph:null,name:"",version:null,selected:null,positions:{},dirty:false};
function resetWorkflow(){studio={scope:null,config:null,versions:[],triggers:[],runs:[],graph:null,name:"",version:null,selected:null,positions:{},dirty:false}}
function setGraph(graph,name,version=null){studio.graph=structuredClone(graph);studio.name=name;studio.version=version;studio.selected=null;studio.positions={};studio.dirty=false;layoutGraph()}
function layoutGraph(){
 const levels={},nodes=studio.graph.nodes,edges=studio.graph.edges;
 const start=nodes.find(n=>n.kind==="trigger");if(start)levels[start.id]=0;
 for(let i=0;i<nodes.length;i++)for(const e of edges)if(levels[e.source]!=null)levels[e.target]=Math.min(nodes.length,Math.max(levels[e.target]??0,levels[e.source]+1));
 const counts={};for(const n of nodes){const l=levels[n.id]??0,k=counts[l]||0;counts[l]=k+1;studio.positions[n.id]={x:35+l*220,y:30+k*120}}
}
function noteDirty(){studio.dirty=true}
async function renderWorkflow(){
 const base=workflowPath();if(studio.scope!==base){resetWorkflow();studio.scope=base;setGraph(templates.followup,"Follow-up workflow")}
 $("body").innerHTML=empty("Loading Workflow Studio…");
 try{
  const [config,versions,triggers]=await Promise.all(["configuration","versions","triggers"].map(x=>api(base+"/"+x)));
  if(tab!=="workflows"||base!==workflowPath())return;
  Object.assign(studio,{config,versions,triggers});
  studio.runs=studio.version?await api(base+`/versions/${studio.version}/runs`):[];
  if(tab!=="workflows"||base!==workflowPath())return;
  drawStudio();
 }catch(error){message(error.message,true)}
}
function nodeText(n){return n.event_type||n.field&&`${n.field} ${n.operator} ${n.value??""}`||n.channel||n.task_kind||n.seconds&&`${n.seconds}s`||n.contract_id||n.stage_id&&studio.config.stages.find(s=>s.id===n.stage_id)?.name||""}
function drawStudio(){
 const c=studio.config,g=studio.graph,current=studio.versions.find(v=>v.id===studio.version),can=canWrite();
 const chosen=g.nodes.find(n=>n.id===studio.selected),nodeOptions=g.nodes.map(n=>`<option value="${esc(n.id)}">${esc(nodeLabel[n.kind])} · ${esc(n.id)}</option>`).join("");
 const versionOptions=studio.versions.map(v=>`<option value="${esc(v.id)}" ${v.id===studio.version?"selected":""}>${esc(v.name)} · v${v.version} · ${esc(v.decision||"draft")}</option>`).join("");
 const control=can?`<form data-workflow-form="save">${input("Workflow name","name",studio.name,"text","required maxlength=150")}<button>Validate & save version</button></form>`:"";
 const ai=can&&records.sources?.length?`<form data-workflow-form="generate">${input("Workflow name","name","AI workflow","text","required maxlength=150")}${select("Authorized source","source_authorization_id",sourceOptions())}<label>Workflow instruction<textarea name="instruction" rows="4" required minlength="10" maxlength="1200" placeholder="Describe a workflow using business rules, without individual customer details."></textarea></label><label><input type="checkbox" name="confirm_instruction_transfer" required> Send workflow instruction to ${esc(c.provider)} (${esc(c.model)}).</label><button>Generate graph with AI</button></form>`:empty("An approved source and write access are required for AI generation.");
 const inspector=chosen&&can?`<form data-workflow-form="node" data-id="${esc(chosen.id)}"><h3>${esc(nodeLabel[chosen.kind])} · ${esc(chosen.id)}</h3>${nodeFields(chosen)}<button>Apply changes</button></form><form data-workflow-form="remove-node" data-id="${esc(chosen.id)}"><button class="secondary">Remove node</button></form>`:empty("Select a node to inspect or edit its settings.");
 const connections=can&&g.nodes.length>1?`<form data-workflow-form="connect"><label>From<select name="source">${nodeOptions}</select></label><label>To<select name="target">${nodeOptions}</select></label><label>Branch<select name="branch"><option value="">Default</option><option>true</option><option>false</option></select></label><button>Connect nodes</button></form>`:"";
 const edgeList=g.edges.map((e,i)=>`<div class="wf-edge-row"><span>${esc(e.source)} → ${esc(e.target)} ${e.branch?`(${esc(e.branch)})`:""}</span>${can?`<form data-workflow-form="remove-edge" data-id="${i}"><button class="secondary">Remove</button></form>`:""}</div>`).join("");
 const runControls=current&&!studio.dirty&&can?`<form data-workflow-form="dry"><label>Authorized recorded trigger<select name="trigger_event_id" required>${studio.triggers.map(e=>`<option value="${esc(e.id)}">${esc(e.event_type)} · ${esc(e.account_name)} · ${esc(e.occurred_at)}</option>`).join("")}</select></label><button ${studio.triggers.length?"":"disabled"}>Run preview</button></form>${studio.triggers.length?"":empty("Record an authorized CRM interaction to test this workflow.")}`:empty("Save the current graph to preview it.");
 const review=current&&!studio.dirty&&reviewAllowed()&&!current.decision?`<form data-workflow-form="review">${select("Release decision","decision",optionList(["approved","rejected"]))}<button>Record review</button></form>`:"";
 const history=studio.runs.map(r=>`<article class="panel"><h3>Dry run ${esc(r.id.slice(0,8))} <span class="tag">${esc(r.state)}</span></h3>${table(["Step","Operation","Preview outcome"],r.steps.map(s=>`<tr><td>${esc(s.node_key)}</td><td>${esc(s.operation)}</td><td><pre class="outreach-copy">${esc(JSON.stringify(s.outcome,null,2))}</pre></td></tr>`))}</article>`).join("")||empty("No dry runs for this version.");
 $("body").innerHTML=`<div class="grid"><article class="panel"><h2>Workflow versions</h2>${studio.versions.length?`<form data-workflow-form="load"><label>Saved version<select name="version_id">${versionOptions}</select></label><button>Load selected version</button></form>`:empty("No saved workflow yet.")}${can?`<form data-workflow-form="template">${select("Start from template","template",'<option value="followup">Meeting follow-up</option><option value="retention">Customer retention</option>')}<button>Use template</button></form>`:""}${control}${current?`<span class="tag">Version ${current.version} · ${esc(current.decision||"draft")}</span>`:""}${studio.dirty?'<span class="tag">Unsaved changes</span>':""}</article><article class="panel"><h2>AI workflow generator</h2>${ai}</article></div><article class="panel"><h2>Visual editor</h2>${can?`<div class="wf-palette">${workflowKinds.map(k=>`<button type="button" class="secondary" draggable="true" data-wf-add="${esc(k)}">+ ${esc(nodeLabel[k])}</button>`).join("")}</div>`:""}<div class="wf-scroll"><div id="wf-canvas" class="wf-canvas"><svg id="wf-lines" class="wf-lines" aria-hidden="true"></svg></div></div></article><div class="grid"><article class="panel"><h2>Node settings</h2>${inspector}</article><article class="panel"><h2>Connections</h2>${connections}${edgeList}</article></div><div class="grid"><article class="panel"><h2>Dry-run simulation</h2><p>Preview uses authorized recorded events and never executes actions.</p>${runControls}</article><article class="panel"><h2>Release review</h2><p>Approval requires a successful preview. Released workflows are definitions for review and simulation.</p>${review}${current?.decision?`<span class="tag">${esc(current.decision)}</span>`:""}</article></div><h2>Run history</h2>${history}`;
 paintCanvas();
}
function nodeFields(n){const c=studio.config;
 if(n.kind==="trigger")return wfSelect("Observed event","event_type",c.triggers,n.event_type);
 if(n.kind==="condition")return wfSelect("Field","field",Object.keys(c.condition_fields),n.field)+wfSelect("Operator","operator",c.operators,n.operator)+input("Value (empty for exists)","value",n.value??"");
 if(n.kind==="delay")return input("Delay seconds","seconds",n.seconds,"number","required min=1 max=2592000");
 if(n.kind==="predict")return input("Model contract reference","contract_id",n.contract_id,"text","required");
 if(n.kind==="ai_draft")return wfSelect("Channel","channel",c.channels,n.channel);
 if(n.kind==="create_task")return wfSelect("Task type","task_kind",c.tasks,n.task_kind);
 if(n.kind==="update_stage")return `<label>Pipeline stage<select name="stage_id" required>${c.stages.map(s=>`<option value="${esc(s.id)}" ${s.id===n.stage_id?"selected":""}>${esc(s.name)}</option>`).join("")}</select></label>`;
 return "";
}
function paintCanvas(){
 const el=$("wf-canvas");if(!el)return;
 const maxX=Math.max(850,...Object.values(studio.positions).map(p=>p.x+245)),maxY=Math.max(370,...Object.values(studio.positions).map(p=>p.y+140));el.style.width=maxX+"px";el.style.height=maxY+"px";
 for(const n of studio.graph.nodes){const p=studio.positions[n.id]||{x:30,y:30};const card=document.createElement("button");card.type="button";card.className=`wf-node ${n.kind} ${n.id===studio.selected?"selected":""}`;card.dataset.wfNode=n.id;card.style.left=p.x+"px";card.style.top=p.y+"px";card.innerHTML=`<strong>${esc(nodeLabel[n.kind])}</strong><span>${esc(nodeText(n))}</span><small>${esc(n.id)}</small>`;el.append(card);
  card.addEventListener("pointerdown",e=>{if(!canWrite())return;e.preventDefault();const start={x:e.clientX,y:e.clientY},original={...studio.positions[n.id]};let moved=false;card.setPointerCapture(e.pointerId);
   const move=ev=>{const dx=ev.clientX-start.x,dy=ev.clientY-start.y;if(Math.abs(dx)+Math.abs(dy)>4)moved=true;if(moved){const p=studio.positions[n.id]={x:Math.max(0,original.x+dx),y:Math.max(0,original.y+dy)};card.style.left=p.x+"px";card.style.top=p.y+"px";drawLines()}};
   const up=()=>{card.removeEventListener("pointermove",move);card.removeEventListener("pointerup",up);studio.selected=n.id;drawStudio()};
   card.addEventListener("pointermove",move);card.addEventListener("pointerup",up);
  });
  card.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();studio.selected=n.id;drawStudio()}});
 }
 el.addEventListener("dragover",e=>{if(canWrite())e.preventDefault()});el.addEventListener("drop",e=>{e.preventDefault();const kind=e.dataTransfer.getData("text/plain");if(workflowKinds.includes(kind)&&canWrite()){const rect=el.getBoundingClientRect();addNode(kind,{x:Math.max(0,e.clientX-rect.left),y:Math.max(0,e.clientY-rect.top)})}});
 document.querySelectorAll("[data-wf-add]").forEach(button=>{button.addEventListener("dragstart",e=>e.dataTransfer.setData("text/plain",button.dataset.wfAdd));button.addEventListener("click",()=>addNode(button.dataset.wfAdd))});drawLines();
}
function drawLines(){const svg=$("wf-lines");if(!svg)return;svg.innerHTML='<defs><marker id="wf-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="#8b71bb"/></marker></defs>'+studio.graph.edges.map(e=>{const a=studio.positions[e.source],b=studio.positions[e.target];if(!a||!b)return "";const x=a.x+175,y=a.y+43,x2=b.x,y2=b.y+43,cx=(x+x2)/2;return `<path d="M${x} ${y} C${cx} ${y} ${cx} ${y2} ${x2} ${y2}" fill="none" stroke="#8b71bb" stroke-width="2" marker-end="url(#wf-arrow)"/>${e.branch?`<text x="${cx}" y="${(y+y2)/2-8}" fill="#604590" font-size="11">${esc(e.branch)}</text>`:""}`}).join("")}
function addNode(kind,position){if(kind==="update_stage"&&!studio.config.stages.length){message("Configure a pipeline stage first.",true);return}const id=kind+"_"+crypto.randomUUID().slice(0,6),n={id,kind};const c=studio.config;
 if(kind==="trigger")n.event_type=c.triggers[0];if(kind==="condition")Object.assign(n,{field:"has_contact",operator:"eq",value:true});if(kind==="delay")n.seconds=3600;if(kind==="predict")n.contract_id="pending-operational-contract";if(kind==="ai_draft")n.channel="email";if(kind==="human_approval")n.review_type="outreach";if(kind==="create_task")n.task_kind=c.tasks[0];if(kind==="update_stage")n.stage_id=c.stages[0].id;
 studio.graph.nodes.push(n);studio.positions[id]=position||{x:35+(studio.graph.nodes.length%4)*220,y:30+Math.floor(studio.graph.nodes.length/4)*120};studio.selected=id;noteDirty();drawStudio()}
async function workflowSubmit(form,body){const base=workflowPath(),action=form.dataset.workflowForm;try{
 if(action==="load"){const v=studio.versions.find(v=>v.id===body.version_id);if(v)setGraph(v.graph,v.name,v.id);await renderWorkflow();return}
 if(action==="template"){setGraph(templates[body.template],body.template==="followup"?"Follow-up workflow":"Retention workflow");noteDirty();drawStudio();return}
 if(action==="node"){const n=studio.graph.nodes.find(x=>x.id===form.dataset.id);if(!n)return;delete body.request_id;if(n.kind==="delay")body.seconds=Number(body.seconds);if(n.kind==="condition"){const type=studio.config.condition_fields[body.field];if(body.operator==="exists")body.value=null;else if(type==="number"){if(body.value==null||!Number.isFinite(Number(body.value)))throw Error("Enter a numeric value");body.value=Number(body.value)}else if(type==="boolean"){if(!["true","false"].includes(body.value))throw Error("Enter true or false");body.value=body.value==="true"}}Object.assign(n,body);noteDirty();drawStudio();return}
 if(action==="remove-node"){studio.graph.nodes=studio.graph.nodes.filter(n=>n.id!==form.dataset.id);studio.graph.edges=studio.graph.edges.filter(e=>e.source!==form.dataset.id&&e.target!==form.dataset.id);delete studio.positions[form.dataset.id];studio.selected=null;noteDirty();drawStudio();return}
 if(action==="remove-edge"){studio.graph.edges.splice(Number(form.dataset.id),1);noteDirty();drawStudio();return}
 if(action==="connect"){if(body.source===body.target||studio.graph.edges.some(e=>e.source===body.source&&e.target===body.target))throw Error("Choose two distinct, unconnected nodes");const from=studio.graph.nodes.find(n=>n.id===body.source);if(from?.kind==="end")throw Error("End nodes cannot have outgoing connections");if((from?.kind==="condition")!==Boolean(body.branch))throw Error("Only condition connections require true or false branches");studio.graph.edges.push({source:body.source,target:body.target,branch:body.branch||null});noteDirty();drawStudio();return}
 if(action==="save"){const v=await api(base+"/versions","POST",{request_id:body.request_id,name:body.name,previous_version_id:studio.version,graph:studio.graph});setGraph(v.graph,v.name,v.id)}
 if(action==="generate"){const r=await api(base+"/generate","POST",{request_id:body.request_id,name:body.name,source_authorization_id:body.source_authorization_id,instruction:body.instruction,confirm_instruction_transfer:body.confirm_instruction_transfer==="on"});if(r.status==="failed")throw Error("AI graph generation failed validation. Try a new instruction.");setGraph(r.version.graph,r.version.name,r.version.id)}
 if(action==="dry")await api(base+`/versions/${studio.version}/dry-run`,"POST",{request_id:body.request_id,trigger_event_id:body.trigger_event_id});
 if(action==="review")await api(base+`/versions/${studio.version}/review`,"POST",{decision:body.decision});
 await renderWorkflow();message("Saved.");
 }catch(error){message(error.message,true)}}
