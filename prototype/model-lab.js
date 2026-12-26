"use strict";
const catalog = window.MODEL_LAB_CATALOG;
const element = id => document.getElementById(id);
const escapeHtml = value => String(value ?? "—").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
const label = key => key.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
const format = value => typeof value === "number" ? (Number.isInteger(value) ? value.toLocaleString("en") : value.toLocaleString("en",{maximumFractionDigits:4})) : String(value ?? "—");
const pct = n => (n*100).toFixed(2)+"%";
const link = entry => "../"+entry.path;
let selected = catalog?.experiments.find(c=>c.id==="olist_observed_win") || catalog?.experiments[0];
let explanationIndex = 0;
let individuals = {};

function nav(){
  element("experiment-list").innerHTML=catalog.experiments.map(card=>`<button class="experiment-button ${card.id===selected.id?"active":""}" data-id="${escapeHtml(card.id)}">${escapeHtml(card.title)}<small>${card.status==="blocked"?"Awaiting data eligibility":escapeHtml(card.selected_model)}</small></button>`).join("");
}

function metricTable(metrics){
  if(!metrics.length) return '<div class="empty">No evaluated metrics available.</div>';
  const allKeys=Object.keys(metrics[0]);
  const preferred=["model","accuracy","macro_f1","average_precision","roc_auc","brier","lift_at_10pct","lift_at_20pct","wape","mae","interval_coverage"];
  const used=preferred.filter(k=>allKeys.includes(k));
  const keys=used.length>1?used:allKeys.slice(0,9);
  return `<div class="table-wrap"><table><thead><tr>${keys.map(k=>`<th>${escapeHtml(label(k))}</th>`).join("")}</tr></thead><tbody>${metrics.map(row=>`<tr class="${row.model&&selected.selected_model?.startsWith(row.model)?"selected":""}">${keys.map(k=>`<td>${escapeHtml(format(row[k]))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function field(name,value){return `<div class="field"><label>${escapeHtml(name)}</label><strong>${escapeHtml(value)}</strong></div>`}
function render(){
  if(!selected){element("experiment").textContent="Research catalog unavailable. Run the Model Lab generator.";return;}
  nav();
  const c=selected;
  const partition=Object.entries(c.partition).filter(([,v])=>typeof v!=="object").slice(0,6).map(([k,v])=>label(k)+": "+format(v)).join(" · ") ||
    Object.entries(c.partition).map(([k,v])=>label(k)+": "+format(v.rows??v)).join(" · ");
  element("experiment").innerHTML=`<article class="card"><div class="card-head"><div><h2>${escapeHtml(c.title)}</h2><p>${escapeHtml(c.target)}</p></div><span class="badge ${c.status==="blocked"?"blocked":""}">${c.status==="blocked"?"Training blocked":"Evaluated"}</span></div>
  <div class="meta">${field("Selected model",c.selected_model??"Unavailable")}${field("Source",c.source_id)}${field("Version",c.version)}${field("Contract",c.contract_id)}${field("License",c.license)}${field("Partitions",partition)}</div>
  <div class="note">${escapeHtml(c.limitations)}</div><div class="source-links"><a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener">Source ↗</a><a href="${escapeHtml(link(c.evaluation))}">Evaluation data</a>${c.artifact?`<span class="subtle">Local artifact SHA-256: ${escapeHtml(c.artifact.sha256.slice(0,16))}…</span>`:""}</div></article>
  <div class="grid-two"><article class="card"><h3>Model comparison</h3>${metricTable(c.metrics)}</article><article class="card"><h3>Evaluation visualization</h3><img class="chart" src="${escapeHtml(link(c.chart))}" alt="${escapeHtml(c.title)} evaluation"></article></div>
  <article class="card" id="explanation-panel"></article>`;
  renderExplanation();
}

function renderExplanation(){
  const target=element("explanation-panel");
  const items=selected.explanations;
  if(!items.length){target.innerHTML='<h3>Explainability</h3><div class="empty">No SHAP report is available for this experiment. See the evaluation and limitations above.</div>';return;}
  const item=items[explanationIndex]??items[0];
  target.innerHTML=`<h3>SHAP and feature attribution</h3><div class="control-row"><label for="explanation-model">Explained model</label><select id="explanation-model">${items.map((e,i)=>`<option value="${i}" ${i===explanationIndex?"selected":""}>${escapeHtml(e.model)}</option>`).join("")}</select></div>
  <p class="method">${escapeHtml(item.method)} • ${escapeHtml(item.scope)}</p><p class="subtle">Maximum additive reconstruction error: ${item.max_additivity_error.toExponential(3)}. Attribution describes the fitted model.</p>
  <div class="grid-two"><div><h3>Global importance</h3><img class="chart" src="${escapeHtml(link(item.chart))}" alt="Global feature attribution"><a href="${escapeHtml(link(item.global))}">Download aggregate contributions</a></div>
  <div><h3>Individual prediction</h3><div id="case-view"></div></div></div>`;
  renderCase(item,0);
}
function renderCase(item,index){
  const area=element("case-view");
  const entry=individuals[item.id];
  if(!entry){area.innerHTML='<div class="empty">Private individual examples are stored locally. Load the verified individual_explanations.json above to inspect signed predictions.</div>';return;}
  const row=entry.examples[index];
  const max=Math.max(...row.contributions.map(x=>Math.abs(x.contribution)),0.0001);
  const score=row.score_kind==="forecast_value"?format(row.probability):pct(row.probability);
  area.innerHTML=`<div class="control-row"><label for="local-example">Illustrative case</label><select id="local-example">${entry.examples.map((e,i)=>`<option value="${i}" ${i===index?"selected":""}>${escapeHtml(e.label)}</option>`).join("")}</select></div>
  <div class="metric-grid"><div class="metric"><span>Model baseline</span><strong>${format(row.baseline)}</strong></div><div class="metric"><span>Explained output</span><strong>${format(row.output)}</strong></div><div class="metric"><span>${row.score_kind==="forecast_value"?"Forecast value":"Model score"}</span><strong>${score}</strong></div></div>
  ${row.predicted_label?`<p>Predicted class: <b>${escapeHtml(row.predicted_label)}</b></p>`:""}
  ${row.contributions.map(x=>`<div class="explain-row"><span>${escapeHtml(x.feature)}</span><div class="track"><div class="signed ${x.contribution<0?"negative":"positive"}" style="width:${Math.abs(x.contribution)/max*50}%"></div></div><span class="value">${x.contribution>=0?"+":""}${format(x.contribution)}</span></div>`).join("")}
  <p class="subtle" style="margin-top:12px">Baseline plus all signed contributions reconciles to the explained output. The probability may be on a different scale.</p>`;
}

async function verifiedLocal(buffer){
  if(!crypto.subtle) throw new Error("Open in a secure local browser context to verify the file.");
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buffer)),b=>b.toString(16).padStart(2,"0")).join("");
  if(digest!==catalog.local_explanations.sha256) throw new Error("File fingerprint does not match this research catalog.");
  const content=JSON.parse(new TextDecoder().decode(buffer));
  individuals=content;
  element("local-status").textContent="Verified private examples loaded locally.";
  renderExplanation();
}

element("experiment-list").addEventListener("click",event=>{const b=event.target.closest("[data-id]");if(!b)return;selected=catalog.experiments.find(c=>c.id===b.dataset.id);explanationIndex=0;render()});
element("experiment").addEventListener("change",event=>{
  if(event.target.id==="explanation-model"){explanationIndex=Number(event.target.value);renderExplanation()}
  if(event.target.id==="local-example"){renderCase(selected.explanations[explanationIndex],Number(event.target.value))}
});
element("local-cases").addEventListener("change",async event=>{
  const file=event.target.files[0];if(!file)return;
  try{await verifiedLocal(await file.arrayBuffer())}catch(error){element("local-status").textContent=error.message}
});
render();
if(location.protocol==="http:"&&["localhost","127.0.0.1"].includes(location.hostname)){
  fetch("../"+catalog.local_explanations.file).then(response=>{if(!response.ok)throw new Error();return response.arrayBuffer()})
    .then(verifiedLocal).catch(()=>{});
}
