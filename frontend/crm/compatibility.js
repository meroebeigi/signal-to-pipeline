"use strict";
async function renderCompatibility(){
 const base=path().replace(/\/crm$/, "/compatibility");
 $("body").innerHTML=empty("Checking brand compatibility…");
 try{
  const result=await api(base);
  if(tab!=="compatibility"||base!==path().replace(/\/crm$/, "/compatibility"))return;
  const r=result.registry,s=r.summary,a=result.authorizations;
  const cell=value=>esc(String(value??"—").replaceAll("_"," "));
  const badge=state=>'<span class="compat-badge '+esc(state)+'">'+cell(state)+'</span>';
  const rows=result.domains.map(d=>'<tr><td>'+cell(d.domain)+'</td><td>'+countFmt(d.total)+'</td><td>'+countFmt(d.compatible)+'</td><td>'+countFmt(d.withheld)+'</td><td>'+badge(d.withheld?"withheld":d.total?"verified":"awaiting_records")+'</td></tr>');
  $("body").innerHTML='<div class="notice">Brand readiness '+badge(result.state)+' · Historical evidence is restricted to its approved research context. Operational counts reflect current source permissions.</div>'+
   '<div class="dash-metrics">'+[metric("Verified research sources",countFmt(s.source_verified),"Local registry audit"),metric("Verified model experiments",countFmt(s.experiment_verified),"Research evidence only"),metric("Active brand authorizations",countFmt(a.active),countFmt(a.withheld)+" withheld"),metric("Compatible operational predictions",countFmt(result.operational_prediction_count),"Approved model and feature lineage")].join("")+'</div>'+
   '<section class="panel"><h2>Registry verification '+badge(r.state)+'</h2><p>Last local audit: '+esc(r.verified_at||"Verification required")+'</p><div class="dash-grid"><div>'+(r.state==="verification_required"?empty("Run the local registry verification to populate this chart."):chartBars([{name:"Verified source entries",value:s.source_verified??0},{name:"Withheld source entries",value:s.source_withheld??0},{name:"Verified research experiments",value:s.experiment_verified??0},{name:"Withheld research experiments",value:s.experiment_withheld??0},{name:"Verification failures",value:s.failures??0}]))+'</div><div>'+(r.state==="verification_required"?empty("Evidence verification is unavailable."):chartBars([{name:"Audited files",value:s.files_verified??0},{name:"Feature contracts",value:s.contracts_verified??0},{name:"Evidence references",value:s.references_verified??0},{name:"Operational models",value:s.operational_models_verified??0}]))+'</div></div></section>'+
   '<section class="panel"><h2>Operational lineage</h2><p>Compatible records satisfy the applicable source, linked dashboard facts or model/evidence checks. Withheld records require investigation; no records means validation is pending.</p>'+table(["Domain","Records","Compatible","Withheld","Status"],rows)+'</section>'+
   '<section class="panel"><h2>Audited research sources</h2>'+table(["Source","Modes","Files","Contracts","Status"],r.sources.map(x=>'<tr><td>'+cell(x.source_id)+'</td><td>'+esc(x.modes.join(", ")||"None")+'</td><td>'+x.files_verified+'</td><td>'+x.contracts_verified+'</td><td>'+badge(x.state)+'</td></tr>'))+'</section>'+
   '<section class="panel"><h2>Research model evidence</h2>'+table(["Experiment","Source","Verified references","Status"],r.experiments.map(x=>'<tr><td>'+cell(x.experiment_id)+'</td><td>'+cell(x.source_id)+'</td><td>'+x.references_verified+'</td><td>'+badge(x.state)+'</td></tr>'))+'</section>';
 }catch(error){if(tab==="compatibility"&&base===path().replace(/\/crm$/, "/compatibility")){$("body").innerHTML=empty("Compatibility report unavailable.");message(error.message,true)}}
}
