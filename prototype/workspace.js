/* Shared assistant and editable workflow builder. All responses are local demo logic. */
const nodeCatalog = {
  trial: {type:"Trigger", title:"Trial registration", description:"When a trial starts"},
  qualify: {type:"Condition", title:"Priority threshold", description:"Score is at least 65"},
  route: {type:"Action", title:"Route to owner", description:"Use original source and market"},
  draft: {type:"Action", title:"Prepare outreach", description:"Check channel permission"},
  handoff: {type:"Action", title:"Create handoff", description:"Require owner acceptance"},
  nurture: {type:"Action", title:"Create nurture task", description:"Review low engagement"}
};
const starterNodes = ["trial","qualify","route","draft","handoff"];
let builderSequence = 0;
let builderNodes = [];
let selectedNode = null;
let builderResult = "";
let dragNode = null;
let savedWorkflow = "";

function resetBuilder(){
  builderSequence = 0;
  builderNodes = starterNodes.map(createNode);
  selectedNode = builderNodes[1].id;
  builderResult = "";
  dragNode = null;
  savedWorkflow = "";
  const conversation = document.getElementById("assistant-conversation");
  if(conversation) conversation.innerHTML = '<div class="assistant-message">I can summarize the current pipeline, identify pending handoffs, or explain lead priority using the demo records.</div>';
}
function createNode(kind){
  return {id:"node-"+(++builderSequence), kind, threshold:65, channel:"email"};
}
resetBuilder();

function nodeDescription(node){
  if(node.kind==="qualify") return "Score ≥ "+node.threshold;
  if(node.kind==="draft") return channelName(node.channel)+" · verify eligibility";
  return nodeCatalog[node.kind].description;
}
function renderBuilderCanvas(){
  return '<div class="builder-toolbar"><strong>Trial-to-sales workflow</strong>'+pill(savedWorkflow?"Saved design":"Draft design",savedWorkflow?"green":"amber")+'</div>'+
    builderNodes.map((node,index)=>(index?'<div class="builder-connector" aria-hidden="true"></div>':"")+
      '<button class="builder-node '+(selectedNode===node.id?"selected":"")+'" draggable="true" data-node="'+node.id+'" aria-label="'+esc(nodeCatalog[node.kind].title)+'"><span class="node-type">'+nodeCatalog[node.kind].type+'</span><strong>'+esc(nodeCatalog[node.kind].title)+'</strong><small>'+esc(nodeDescription(node))+'</small></button>').join("")+
      '<div class="builder-connector" aria-hidden="true"></div><div class="builder-drop" id="builder-drop">Drop a step here</div>';
}
function renderInspector(){
  const node=builderNodes.find(n=>n.id===selectedNode);
  if(!node) return '<h2>Step settings</h2><p class="sub">Select a workflow step to edit it.</p>';
  const type=nodeCatalog[node.kind];
  const inputs=node.kind==="qualify"?'<label for="node-threshold">Minimum priority score</label><input id="node-threshold" type="number" min="0" max="100" value="'+node.threshold+'">':
    node.kind==="draft"?'<label for="node-channel">Outreach channel</label><select id="node-channel">'+["email","linkedin","whatsapp","call"].map(ch=>'<option value="'+ch+'" '+(ch===node.channel?"selected":"")+'>'+channelName(ch)+'</option>').join("")+'</select>':
    '<p class="sub">'+esc(type.description)+'</p>';
  const index=builderNodes.indexOf(node);
  return '<h2>Step settings</h2>'+pill(type.type,"blue")+'<h3 style="margin:12px 0 7px;font-size:14px">'+esc(type.title)+'</h3>'+inputs+
    '<div class="builder-actions"><button class="secondary" data-builder="up" '+(index===0?"disabled":"")+'>↑ Move up</button><button class="secondary" data-builder="down" '+(index===builderNodes.length-1?"disabled":"")+'>↓ Move down</button><button class="secondary" data-builder="remove">Remove</button></div>';
}
function visualAutomation(){
  const pending=state.leads.filter(l=>l.stage==="MQL");
  const groups=["Trigger","Condition","Action"];
  return heading("Automation builder","Design and preview how marketing signals become shared Sales and Partnerships tasks.",'<button class="primary" data-builder="save">Save design</button>')+
    '<div class="builder-layout"><div class="panel builder-library"><h2>Workflow steps</h2><span class="sub">Drag onto the canvas or click to add.</span>'+
    groups.map(group=>'<div class="builder-category">'+group+'</div>'+Object.entries(nodeCatalog).filter(([,n])=>n.type===group).map(([key,node])=>'<button class="library-item" draggable="true" data-add-node="'+key+'"><span>'+esc(node.title)+'</span><b>+</b></button>').join("")).join("")+'</div>'+
    '<div class="builder-canvas" id="builder-canvas">'+renderBuilderCanvas()+'</div><div class="panel builder-inspector">'+renderInspector()+'</div></div>'+
    '<div class="columns" style="margin-top:18px"><div class="panel"><h2>Preview workflow</h2><p class="sub">Run the designed sequence against the current fictional account without changing records.</p><div class="filter-row"><select id="workflow-contact" aria-label="Select workflow test account">'+state.leads.map(l=>'<option value="'+l.id+'" '+(l.id===state.selected?"selected":"")+'>'+esc(l.company)+'</option>').join("")+'</select><button class="secondary" data-builder="test">Run preview</button></div>'+
    (builderResult?'<div class="notice builder-result">'+esc(builderResult)+'</div>':"")+'</div><div class="panel"><h2>Pending handoffs</h2><p class="sub">Current shared Sales and Partnerships queue.</p>'+
    (pending.length?pending.map(l=>'<div class="fact"><span class="event-dot"></span><div style="flex:1"><b>'+esc(l.company)+'</b><small>'+l.owner+' · '+l.score+' priority</small></div><button class="secondary" data-detail="'+l.id+'">Review</button></div>').join(""):'<div class="empty">No pending handoffs.</div>')+'</div></div>';
}
function updateBuilder(){
  savedWorkflow="";
  builderResult="";
  render();
}
function addNode(kind,beforeId){
  if(!nodeCatalog[kind]) return;
  const node=createNode(kind);
  const target=builderNodes.findIndex(n=>n.id===beforeId);
  builderNodes.splice(target<0?builderNodes.length:target,0,node);
  selectedNode=node.id;
  updateBuilder();
}
function moveNode(id,beforeId){
  const from=builderNodes.findIndex(n=>n.id===id);
  if(from<0||id===beforeId) return;
  const [node]=builderNodes.splice(from,1);
  const target=builderNodes.findIndex(n=>n.id===beforeId);
  builderNodes.splice(target<0?builderNodes.length:target,0,node);
  selectedNode=id;
  updateBuilder();
}
function validateWorkflow(){
  if(!builderNodes.length||nodeCatalog[builderNodes[0].kind].type!=="Trigger")return "The first step must be a trigger.";
  if(builderNodes.filter(n=>nodeCatalog[n.kind].type==="Trigger").length!==1)return "Use one trigger per workflow design.";
  if(!builderNodes.some(n=>nodeCatalog[n.kind].type==="Action"))return "Add at least one action.";
  return "";
}
function previewWorkflow(){
  const problem=validateWorkflow();
  if(problem){builderResult=problem;render();return}
  const lead=selected();
  const output=["Preview for "+lead.company];
  for(const node of builderNodes){
    if(node.kind==="trial"){
      if(!lead.events.some(e=>/trial started/i.test(e))){output.push("Trigger not satisfied: no trial event.");break}
      output.push("Trial trigger matched.");
    } else if(node.kind==="qualify"){
      if(lead.score<node.threshold){output.push("Stopped: priority "+lead.score+" is below "+node.threshold+".");break}
      output.push("Condition passed: priority "+lead.score+".");
    } else if(node.kind==="route"){
      output.push("Route preview: "+(lead.partner?"Partnerships":"Sales")+".");
    } else if(node.kind==="draft"){
      output.push(eligible(lead,node.channel)?"Prepare "+channelName(node.channel)+" draft.":"Skip "+channelName(node.channel)+": channel unavailable.");
    } else if(node.kind==="handoff"){
      output.push(active(lead)&&!["SQL","Opportunity"].includes(lead.stage)?"Preview handoff task; owner confirmation required.":"Skip handoff: opportunity already accepted or closed.");
    } else {
      output.push("Preview nurture task for owner review.");
    }
  }
  builderResult=output.join("\n");
  render();
}
document.addEventListener("click",event=>{
  const button=event.target.closest("button");
  if(!button||button.disabled)return;
  if(button.dataset.addNode){addNode(button.dataset.addNode);return}
  if(button.dataset.node){selectedNode=button.dataset.node;render();return}
  const action=button.dataset.builder;
  if(action==="save"){
    const problem=validateWorkflow();
    if(problem){notify(problem);return}
    savedWorkflow=JSON.stringify(builderNodes);
    render();
    notify("Workflow design saved for this demo session.");
    return;
  }
  if(action==="test"){previewWorkflow();return}
  const index=builderNodes.findIndex(n=>n.id===selectedNode);
  if(action==="remove"&&index>=0){
    builderNodes.splice(index,1);
    selectedNode=builderNodes[Math.min(index,builderNodes.length-1)]?.id||null;
    updateBuilder();
  }
  if((action==="up"||action==="down")&&index>=0){
    const target=index+(action==="up"?-1:1);
    if(target>=0&&target<builderNodes.length){
      [builderNodes[index],builderNodes[target]]=[builderNodes[target],builderNodes[index]];
      updateBuilder();
    }
  }
});
document.addEventListener("change",event=>{
  const node=builderNodes.find(n=>n.id===selectedNode);
  if(event.target.id==="node-threshold"&&node){node.threshold=Math.min(100,Math.max(0,Number(event.target.value)||0));updateBuilder()}
  if(event.target.id==="node-channel"&&node){node.channel=event.target.value;updateBuilder()}
  if(event.target.id==="workflow-contact"){state.selected=event.target.value;builderResult="";render()}
});
document.addEventListener("dragstart",event=>{
  const source=event.target.closest("[data-add-node],[data-node]");
  if(!source)return;
  dragNode=source.dataset.addNode?{kind:source.dataset.addNode}:{id:source.dataset.node};
  event.dataTransfer.setData("text/plain",source.dataset.addNode||source.dataset.node);
  event.dataTransfer.effectAllowed="move";
});
document.addEventListener("dragover",event=>{
  if(dragNode&&event.target.closest("#builder-canvas"))event.preventDefault();
});
document.addEventListener("drop",event=>{
  const canvas=event.target.closest("#builder-canvas");
  if(!canvas||!dragNode)return;
  event.preventDefault();
  const before=event.target.closest("[data-node]")?.dataset.node;
  if(dragNode.kind)addNode(dragNode.kind,before);else moveNode(dragNode.id,before);
  dragNode=null;
});
document.addEventListener("dragend",()=>{dragNode=null});

const assistantPanel=$("assistant-panel");
const assistantToggle=$("assistant-toggle");
function setAssistant(open){
  assistantPanel.hidden=!open;
  assistantToggle.setAttribute("aria-expanded",String(open));
  if(open)$("assistant-input").focus();else assistantToggle.focus();
}
assistantToggle.addEventListener("click",()=>setAssistant(assistantPanel.hidden));
$("assistant-close").addEventListener("click",()=>setAssistant(false));
function addAssistantMessage(text,type){
  const message=document.createElement("div");
  message.className="assistant-message"+(type==="user"?" user":"");
  message.textContent=text;
  $("assistant-conversation").appendChild(message);
  $("assistant-conversation").scrollTop=$("assistant-conversation").scrollHeight;
}
function answerAssistant(question){
  const q=question.toLowerCase(),leads=state.leads,pending=leads.filter(l=>l.stage==="MQL");
  if(/handoff|mql|sales accept/.test(q))return pending.length?pending.length+" MQL(s) await acceptance:\n"+pending.map(l=>l.company+" · "+l.owner+" · "+l.score+" priority").join("\n"):"No MQLs currently await acceptance.";
  if(/pipeline|revenue|conversion|performance/.test(q))return "Current demo pipeline: "+fmt(sum(leads.filter(active),"value"))+".\nWon revenue: "+fmt(sum(leads.filter(l=>l.stage==="Won"),"actual"))+".\nMQL-to-SQL conversion: "+pct(accepted(leads),qualified(leads))+".";
  if(/priority|prioritize|score|next/.test(q)){const next=pending.slice().sort((a,b)=>b.score-a.score)[0]||leads.filter(l=>active(l)&&!["SQL","Opportunity"].includes(l.stage)).sort((a,b)=>b.score-a.score)[0];return next?"Review "+next.company+" first (priority "+next.score+"/100; "+next.stage+"). Owner: "+next.owner+". "+(next.stage==="MQL"?"The owner needs to accept the handoff.":"Inspect the account's activity and qualification criteria."):"No open follow-up candidates."}
  if(/permission|outreach|message/.test(q)){const l=selected();return l.company+": "+["email","linkedin","whatsapp","call"].map(ch=>channelName(ch)+" "+permissionState(l,ch)).join(", ")+". Open the AI workspace to review eligible drafts."}
  return "I can answer questions about current pipeline, pending MQL handoffs, priority leads, and channel permissions in this fictional workspace.";
}
function askAssistant(text){
  if(!text.trim())return;
  addAssistantMessage(text,"user");
  addAssistantMessage(answerAssistant(text));
}
$("assistant-form").addEventListener("submit",event=>{event.preventDefault();const input=$("assistant-input");askAssistant(input.value);input.value=""});
document.addEventListener("click",event=>{const suggestion=event.target.closest("[data-prompt]");if(suggestion)askAssistant(suggestion.dataset.prompt)});
document.addEventListener("keydown",event=>{if(event.key==="Escape"&&!assistantPanel.hidden)setAssistant(false)});
