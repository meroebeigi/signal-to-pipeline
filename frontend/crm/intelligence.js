"use strict";
let intelligenceState={scope:null,currency:null,market:""};
function resetIntelligence(){intelligenceState={scope:null,currency:null,market:""}}
const intelligencePath=()=>path().replace(/\/crm$/, "/intelligence");
function scenarioChart(s,c,kind){
 const all=[...s.history.map(r=>({month:r.month,value:r.value_minor,kind:"Observed"})),...s.forecast.map(r=>({month:r.month,value:r.estimate_minor,low:r.lower_minor,high:r.upper_minor,kind:"Scenario"}))];
 const values=all.flatMap(r=>[r.value,r.low,r.high].filter(x=>x!=null));
 if(!values.length)return empty("No authorized closed-month financial observations.");
 const width=850,height=245,pad={left:95,right:22,top:18,bottom:45};
 const min=Math.min(0,...values),max=Math.max(1,...values),span=max-min||1;
 const x=i=>pad.left+i*(width-pad.left-pad.right)/Math.max(1,all.length-1),y=v=>height-pad.bottom-(v-min)/span*(height-pad.top-pad.bottom);
 const observed=all.map((r,i)=>({...r,i})).filter(r=>r.kind==="Observed"),projected=all.map((r,i)=>({...r,i})).filter(r=>r.kind==="Scenario");
 function line(rows){let d="",open=false;for(const r of rows){if(r.value==null){open=false;continue}d+=`${open?"L":"M"}${x(r.i).toFixed(2)} ${y(r.value).toFixed(2)} `;open=true}return d}
 const band=projected.length?`<polygon points="${projected.map(r=>`${x(r.i)},${y(r.high)}`).concat([...projected].reverse().map(r=>`${x(r.i)},${y(r.low)}`)).join(" ")}" fill="#ded0f5" opacity=".8"/>`:"";
 const bridge=projected.length&&observed.at(-1)?.value!=null?[observed.at(-1),...projected]:projected;
 return `<div class="forecast-chart"><svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(kind)} observed history and scenario with residual envelope">
 ${[0,.25,.5,.75,1].map(f=>{const v=min+span*f;return `<line x1="${pad.left}" x2="${width-pad.right}" y1="${y(v)}" y2="${y(v)}" stroke="#e8e2ef"/><text x="${pad.left-8}" y="${y(v)+4}" text-anchor="end" font-size="10" fill="#71697e">${esc(currencyFmt(v,c))}</text>`}).join("")}${band}<path d="${line(observed)}" fill="none" stroke="#3a918b" stroke-width="2.5"/><path d="${line(bridge)}" fill="none" stroke="#6941c6" stroke-width="2.5" stroke-dasharray="6 4"/>${all.map((r,i)=>r.value==null?"":`<circle cx="${x(i)}" cy="${y(r.value)}" r="3" fill="${r.kind==="Observed"?"#3a918b":"#6941c6"}"><title>${esc(r.month)} · ${esc(currencyFmt(r.value,c))}${r.low!=null?` · ${esc(currencyFmt(r.low,c))} to ${esc(currencyFmt(r.high,c))}`:""}</title></circle>`).join("")}${all.map((r,i)=>i%Math.max(1,Math.ceil(all.length/7))===0||i===all.length-1?`<text x="${x(i)}" y="${height-16}" font-size="10" text-anchor="middle" fill="#71697e">${esc(r.month)}</text>`:"").join("")}</svg><div class="dash-legend"><span><i class="cash"></i> Recorded value</span><span><i></i> Scenario estimate and residual envelope</span></div></div>`;
}
function scenarioPanel(title,s,c){
 const forecastRows=s.forecast.map(r=>`<tr><td>${esc(r.month)}</td><td>${esc(currencyFmt(r.estimate_minor,c))}</td><td>${esc(currencyFmt(r.lower_minor,c))}</td><td>${esc(currencyFmt(r.upper_minor,c))}</td></tr>`);
 const comp=s.comparison.map(r=>`<tr><td>${esc(r.method.replaceAll("_"," "))}${r.method===s.selected_method?' <span class="tag">Selected</span>':""}</td><td>${esc(currencyFmt(r.development.mae_minor,c))}</td><td>${esc(rateFmt(r.development.wape_pct))}</td><td>${esc(r.development.points)}</td></tr>`);
 return `<article class="panel"><h2>${esc(title)}</h2><p>${esc(s.reason)}</p>${scenarioChart(s,c,title)}${s.status==="scenario_available"?`<div class="dash-metrics">${metric("Selected baseline",s.selected_method.replaceAll("_"," "),"Selected on development origins")}${metric("Held-out MAE",currencyFmt(s.holdout_metrics.mae_minor,c),`${s.holdout_metrics.points} rolling one-month tests`)}${metric("Held-out WAPE",rateFmt(s.holdout_metrics.wape_pct),"Absolute-error / absolute observed value")}</div><h3>Next three closed-month scenarios</h3>${table(["Month","Estimate","Lower envelope","Upper envelope"],forecastRows)}<h3>Development comparison</h3>${table(["Baseline","MAE","WAPE","Origins"],comp)}`:""}</article>`;
}
async function renderIntelligence(){
 const base=intelligencePath();if(intelligenceState.scope!==base)intelligenceState={scope:base,currency:brands.find(b=>b.id===brand)?.default_currency||"EUR",market:""};
 const params=new URLSearchParams({currency:intelligenceState.currency});if(intelligenceState.market)params.set("market",intelligenceState.market);
 $("body").innerHTML=empty("Loading observed alerts and recorded-value scenarios…");
 try{
  const [alerts,f]=await Promise.all([api(base+"/alerts"),api(base+"/forecasts?"+params)]);
  if(tab!=="intelligence"||base!==intelligencePath())return;
  const marketOptions=["",...new Set([...f.available_markets,...(intelligenceState.market?[intelligenceState.market]:[])])];
  const rows=alerts.map(a=>`<tr><td>${esc(a.account_name)}</td><td><span class="tag">${esc(a.priority)}</span></td><td>${esc(a.evidence.context.reason)}<br><small>${a.current_signal?"Current signal":"Evidence changed"}</small></td><td>${esc(a.state)}${a.reason?`<br><small>${esc(a.reason)}</small>`:""}</td><td>${reviewAllowed()&&a.state!=="resolved"?`<form data-intelligence-form="review" data-id="${esc(a.id)}">${select("State","state",optionList(a.state==="open"?["reviewed","resolved"]:["resolved"]))}${input("Reason","reason","","text","required maxlength=500")}<button>Record review</button></form>`:""}</td></tr>`);
  $("body").innerHTML=`<article class="panel"><h2>Customer churn alerts · observed indicators</h2><p>High and medium priority subscription signals create reviewable alerts. Observed alerts are not churn probabilities.</p>${canWrite()?`<form data-intelligence-form="refresh"><button>Refresh observed alerts</button></form>`:""}<div class="dash-metrics">${metric("Open alerts",countFmt(alerts.filter(a=>a.state==="open").length),"Recorded alerts")}${metric("High priority",countFmt(alerts.filter(a=>a.priority==="high"&&a.state!=="resolved").length),"Unresolved observed alerts")}${metric("Reviewed",countFmt(alerts.filter(a=>a.state==="reviewed").length),"Human-reviewed signals")}</div>${table(["Customer","Priority","Observed signal","State","Review"],rows)}<p>For AI retention recommendations, open Follow-up & retention.</p></article><article class="panel"><h2>Revenue scenario filters</h2><form data-intelligence-form="filters" class="dash-filters">${input("Currency (ISO)","currency",intelligenceState.currency,"text","required pattern=[A-Z]{3} maxlength=3")}<label>Account market<select name="market">${marketOptions.map(x=>`<option value="${esc(x)}" ${x===intelligenceState.market?"selected":""}>${esc(x||"All markets")}</option>`).join("")}</select></label><button>Apply</button></form><small>Last closed UTC month: ${esc(f.latest_closed_month)} · ${esc(f.source_count)} eligible source authorizations</small></article>${scenarioPanel("Net recorded cash scenario",f.net_cash,f.currency)}${scenarioPanel("Booked won-value scenario",f.booked_won,f.currency)}<article class="panel"><h2>Evaluated research models</h2><p>${esc(f.model_status)} The historical churn and Olist forecasting evaluations, model comparisons and SHAP explanations are available in the separately authorized research workspace.</p><a href="/model-lab/">Open research Model Lab ↗</a></article>`;
 }catch(error){message(error.message,true)}
}
async function intelligenceSubmit(form,body){const base=intelligencePath(),action=form.dataset.intelligenceForm,button=form.querySelector("button");button.disabled=true;try{
 if(action==="filters"){intelligenceState.currency=body.currency.toUpperCase();intelligenceState.market=body.market||"";await renderIntelligence();return}
 if(action==="refresh"){const r=await api(base+"/alerts/refresh","POST");await renderIntelligence();message(`${r.created} new observed alerts recorded.`);return}
 if(action==="review")await api(base+`/alerts/${form.dataset.id}/review`,"POST",{state:body.state,reason:body.reason});
 await renderIntelligence();message("Saved.");
 }catch(error){message(error.message,true);button.disabled=false}}
