"""Read-only historical Model Lab API. No live contacts or privileged actions."""
import json
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from .data import catalog, REPORTS

app = FastAPI(title="Signal to Pipeline v2", version="0.2.0",
              description="Historical data and evaluation only; no operational CRM data or campaign execution.")

def report(name, default):
    path = REPORTS / name
    return json.loads(path.read_text()) if path.exists() else default

def workspace_exists(workspace):
    if workspace not in {d["workspace"] for d in catalog() if d["workspace"]}:
        raise HTTPException(404, "Unknown historical workspace")

@app.get("/health")
def health():
    return {"status":"ok","mode":"read_only_historical","synthetic_data_allowed":False}

@app.get("/api/v2/workspaces")
def workspaces():
    return [{"id":w} for w in sorted({d["workspace"] for d in catalog() if d["workspace"]})]

@app.get("/api/v2/datasets")
def datasets(workspace: str | None = None):
    if workspace is not None:
        workspace_exists(workspace)
    audited={d["id"]:d for d in report("dataset_audit.json",[])}
    output=[]
    for entry in catalog():
        if workspace is not None and entry["workspace"] != workspace:
            continue
        row={k:v for k,v in entry.items() if k not in {"download","files"}}
        row["audit"]=audited.get(entry["id"])
        output.append(row)
    return output

@app.get("/api/v2/models")
def models(workspace: str):
    workspace_exists(workspace)
    approved_sources={d["id"] for d in catalog() if d["status"]=="approved" and d["workspace"]==workspace}
    records=report("model_registry.json",{"models":[]})["models"]
    # Physical artifacts are never loaded from Git or exposed by this API.
    return [{k:v for k,v in row.items() if k!="artifact"} for row in records
            if row["workspace"]==workspace and row["dataset"] in approved_sources]

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Signal to Pipeline · Model Lab</title>
    <style>
    *{box-sizing:border-box}body{margin:0;background:#f3f5f8;color:#18263c;font:15px system-ui,sans-serif}
    header{background:#15253d;color:white;padding:22px max(24px,calc((100vw - 1060px)/2));}
    header h1{font-size:23px;margin:0}header p{margin:7px 0 0;color:#a8bdd9}
    main{max-width:1060px;margin:32px auto;padding:0 20px}.toolbar{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
    select{min-width:170px;padding:10px;border:1px solid #bac7d6;border-radius:8px;background:white;font:inherit}
    h2{margin:32px 0 14px;font-size:19px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}
    article{background:white;border:1px solid #dfe5ec;border-radius:12px;padding:18px;overflow-wrap:anywhere}
    article h3{margin:0 0 9px;font-size:16px}article p{margin:8px 0;font-size:14px;color:#46566f}
    .metric{font-size:26px;font-weight:650;color:#087c72}.label{font-size:12px;letter-spacing:.04em;color:#526682}
    .tag{font-size:12px;padding:4px 8px;display:inline-block;background:#e7edf5;border-radius:20px}
    a{color:#1767a8}details{margin-top:12px}summary{cursor:pointer;font-size:14px}ul{padding-left:20px}
    </style></head><body><header><h1>Signal to Pipeline</h1><p>Model Lab — observed-data benchmark workspaces</p></header>
    <main><div class="toolbar"><label for="workspace">Workspace</label><select id="workspace"></select>
    <span id="status" role="status">Loading…</span></div>
    <h2>Verified historical sources</h2><section class="grid" id="datasets"></section>
    <h2>Model evaluations</h2><section class="grid" id="models"></section>
    <p>Historical benchmark results are not claims of live B2B performance. Operational CRM and campaign actions are not enabled.</p></main>
    <script>
    const el=(tag,text,cls)=>{let n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
    const get=async(url)=>{const r=await fetch(url);if(!r.ok)throw Error('Request failed');return r.json()};
    const ws=document.querySelector('#workspace'),status=document.querySelector('#status');
    async function render(){status.textContent='Loading…';const chosen=ws.value;
      const [ds,ms]=await Promise.all([get('/api/v2/datasets?workspace='+encodeURIComponent(chosen)),get('/api/v2/models?workspace='+encodeURIComponent(chosen))]);
      if(ws.value!==chosen)return;
      const d=document.querySelector('#datasets'),m=document.querySelector('#models');d.replaceChildren();m.replaceChildren();
      for(const row of ds){const a=el('article');a.append(el('h3',row.name),el('span',row.status,'tag'),el('p',row.provenance));
        if(row.audit?.tables)for(const t of row.audit.tables)a.append(el('p',t.member.split('::').pop()+' · '+t.rows.toLocaleString()+' rows'));
        if(row.source){const link=el('a','Source documentation');link.href=row.source;link.target='_blank';link.rel='noopener';a.append(link);}d.append(a);}
      for(const row of ms){const a=el('article');a.append(el('h3',row.task),el('span',row.selected_model,'tag'));
        if(row.test?.average_precision!==undefined)a.append(el('p','Held-out average precision','label'),el('div',row.test.average_precision.toFixed(3),'metric'),el('p','ROC AUC: '+row.test.roc_auc.toFixed(3)));
        else if(row.test?.wape!==undefined)a.append(el('p','Held-out WAPE','label'),el('div',(row.test.wape*100).toFixed(1)+'%','metric'),el('p','MAE: R$ '+row.test.mae_brl.toFixed(0)));
        else if(row.selected_clusters!==undefined)a.append(el('p','Selected clusters','label'),el('div',String(row.selected_clusters),'metric'),el('p',row.sellers.toLocaleString()+' observed sellers'));
        a.append(el('p',row.limitation));
        if(row.explainability){const detail=el('details');detail.append(el('summary','Global SHAP contributions'));const list=el('ul');for(const f of row.explainability.top_mean_absolute_contributions.slice(0,5))list.append(el('li',f.feature+': '+f.value.toFixed(3)));detail.append(list);a.append(detail);}m.append(a);}
      if(!ms.length)m.append(el('article','No approved model evaluation available for this workspace.'));status.textContent='Read-only historical data';}
    async function init(){try{const choices=await get('/api/v2/workspaces');for(const c of choices){const option=el('option',c.id);option.value=c.id;ws.add(option)}ws.value='olist';await render()}catch(e){status.textContent='Unable to load benchmark results.'}}
    ws.addEventListener('change',()=>render().catch(()=>status.textContent='Unable to load workspace.'));init();
    </script></body></html>"""

from .workflows import WorkflowDefinition

@app.post("/api/v2/workflows/validate")
def validate_workflow(definition: WorkflowDefinition):
    # This validates a definition; it does not approve any actual content, run it,
    # send mail, or prove that a live workflow is authorized.
    return {"valid":True,"execution_enabled":False,"definition":definition.model_dump()}
