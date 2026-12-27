"""Authenticated private Model Lab API. No arbitrary feature input or operational serving."""
from contextlib import contextmanager
import hashlib
import json
from uuid import UUID

from fastapi import APIRouter,Depends,HTTPException,Response,Query
from pydantic import BaseModel,ConfigDict,Field
from psycopg.types.json import Jsonb
from analysis.v2.eligibility import EligibilityError, EligibilityGuard
from backend import research_models as models
from backend.auth import authenticated,Forbidden,InvalidCredentials,select_workspace
from backend.auth_routes import token,unauthorized
from backend.database import DatabaseUnavailable

RUN_ROLES={"owner","admin","analyst","service"}


class RunRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    request_id: UUID
    authorization_id: UUID
    model: str=Field(min_length=1,max_length=64)
    sample_index: int=Field(ge=0,le=100000)


@contextmanager
def scope(dsn,access,workspace,write=False):
    with authenticated(dsn,access,workspace) as (conn,actor):
        role=select_workspace(conn,workspace)
        row=conn.execute("SELECT mode FROM stp.workspaces WHERE id=%s",(workspace,)).fetchone()
        if not row or row["mode"]!="benchmark" or (write and role not in RUN_ROLES):
            raise Forbidden("Compatible benchmark workspace and research permission required")
        yield conn,actor["user_id"],role


def authorizations(conn,workspace):
    return conn.execute("""SELECT a.id,a.source_id FROM stp.source_authorizations a
        JOIN stp.source_catalog c ON c.source_id=a.source_id AND c.mode=a.mode
        WHERE a.workspace_id=%s AND a.mode='benchmark' AND a.brand_id IS NULL
          AND a.status='active' AND c.eligibility='approved'
          AND a.valid_from<=clock_timestamp() AND (a.valid_until IS NULL OR a.valid_until>clock_timestamp())
        ORDER BY a.source_id,a.id""",(workspace,)).fetchall()


def authorized_card(conn,workspace,experiment,authorization=None):
    catalog,digest=models.catalog()
    card=next((x for x in catalog["experiments"] if x["id"]==experiment),None)
    grants=authorizations(conn,workspace)
    allowed=[a for a in grants if card and a["source_id"]==card["source_id"]
             and (authorization is None or a["id"]==authorization)]
    if not allowed: raise Forbidden("Source or experiment unavailable in this workspace")
    EligibilityGuard().authorize_source(card["source_id"],"benchmark")
    return card,digest,allowed


def independent_evidence(card):
    """Expose aggregate external evidence only through an authorized original experiment."""
    root=models.ROOT
    try:
        report=json.loads((root/"analysis/results/v2/independent-validation/results.json").read_text(encoding="utf-8"))
        digest=hashlib.sha256((root/"data/validation-registry-v1.json").read_bytes()).hexdigest()
        if report["registry_sha256"]!=digest:
            return {"status":"verification_required","metrics":[]}
        if card["id"]=="sms":
            result=report["sms"]
            if result["artifact_sha256"]!=card["artifact"]["sha256"]:
                return {"status":"verification_required","metrics":[]}
            return {"status":"frozen cross-channel transfer","metrics":[
                {key:row[key] for key in ("model","original_macro_f1","macro_f1","accuracy","roc_auc")}
                for row in result["metrics"]]}
        if card["id"]=="olist_customer_segments":
            result=report["retail"]["segmentation"]
            return {"status":"independent method refit","metrics":[
                {"model":"kmeans","original_silhouette":card["metrics"][0]["silhouette"],
                 "silhouette":result["silhouette"],"included":result["rows"]}]}
        if card["id"]=="olist_forecast":
            return {"status":"independent rolling method refit","metrics":[
                {key:row[key] for key in ("model","original_wape","wape")}
                for row in report["retail"]["forecast"]["metrics"]]}
    except (OSError,ValueError,KeyError,TypeError):
        return {"status":"verification_required","metrics":[]}
    return {"status":"compatible independent cohort pending","metrics":[]}

def public_platform_evidence(card):
    """Report source-native aggregate evidence for the authorized experiment."""
    root=models.ROOT
    try:
        report=json.loads((root/"analysis/results/v2/public-platform-evaluation/results.json").read_text(encoding="utf-8"))
        digest=hashlib.sha256((root/"data/dataset-registry-v2.json").read_bytes()).hexdigest()
        if report["registry_sha256"]!=digest:
            return None
        return report["sources"].get(card["source_id"])
    except (OSError,ValueError,KeyError,TypeError):
        return None

def describe(card,grants):
    keys=("id","title","source_id","source_url","license","contract_id","target","status","version",
          "features","split_policy","selected_model","partition","metrics","limitations")
    return {**{k:card.get(k) for k in keys},
            "authorization_ids":[a["id"] for a in grants],"independent_validation":independent_evidence(card),"public_platform_evaluation":public_platform_evidence(card),
            "models":models.candidates(card),
            "default_model":models.selected(card) if card["status"]=="evaluated" else None,
            "explanations":[{k:x[k] for k in ("id","model","method","scope","rows","max_additivity_error")} for x in card["explanations"]]}


def list_experiments(dsn,access,workspace):
    with scope(dsn,access,workspace) as (conn,_,role):
        catalog,_=models.catalog()
        grants=authorizations(conn,workspace)
        output=[]
        for card in catalog["experiments"]:
            allowed=[a for a in grants if a["source_id"]==card["source_id"]]
            if allowed:
                try: EligibilityGuard().authorize_source(card["source_id"],"benchmark")
                except EligibilityError: continue
                output.append(describe(card,allowed))
        return {"role":role,"can_run":role in RUN_ROLES,"experiments":output}


def run_prediction(dsn,access,workspace,experiment,payload):
    with scope(dsn,access,workspace,True) as (conn,actor,_):
        card,digest,grants=authorized_card(conn,workspace,experiment,payload.authorization_id)
        if card["status"]!="evaluated": raise models.Incompatible("Experiment is blocked")
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(str(workspace)+":"+str(payload.request_id),))
        old=conn.execute("SELECT * FROM stp.research_prediction_runs WHERE workspace_id=%s AND id=%s",(workspace,payload.request_id)).fetchone()
        artifact=card["artifact"]
        model_artifact=artifact["sha256"]
        if payload.model=="pytorch_mlp" and experiment=="olist_observed_win":
            model_artifact=card["additional_artifacts"][0]["sha256"]
        if old:
            if (old["experiment_id"],old["model_name"],old["sample_index"],old["source_authorization_id"],old["catalog_sha256"])!=(experiment,payload.model,payload.sample_index,payload.authorization_id,digest):
                raise models.Incompatible("Request ID is already bound to another prediction")
            models.validate_card(card)
            return old
        result,input_scope,count=models.predict(card,payload.model,payload.sample_index)
        result["cohort_size"]=count
        # The result contains model outputs only; no source rows, identifiers or message text.
        return conn.execute("""INSERT INTO stp.research_prediction_runs(workspace_id,id,source_authorization_id,source_id,
            experiment_id,model_name,model_version,contract_id,contract_sha256,artifact_sha256,catalog_sha256,
            evaluation_sha256,sample_index,input_scope,requested_by,result)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (workspace,payload.request_id,payload.authorization_id,card["source_id"],experiment,payload.model,card["version"],
             card["contract_id"],card["contract_sha256"],model_artifact,digest,card["evaluation"]["sha256"],
             payload.sample_index,input_scope,actor,Jsonb(result))).fetchone()


def history(dsn,access,workspace,limit,offset):
    with scope(dsn,access,workspace) as (conn,_,_):
        rows=conn.execute("""SELECT * FROM stp.research_prediction_runs WHERE workspace_id=%s
            ORDER BY created_at DESC,id LIMIT %s OFFSET %s""",(workspace,limit,offset)).fetchall()
        allowed={g["id"] for g in authorizations(conn,workspace)}
        visible=[]
        catalog,digest=models.catalog()
        cards={card["id"]:card for card in catalog["experiments"]}
        for row in rows:
            if row["source_authorization_id"] in allowed:
                try:
                    card=cards[row["experiment_id"]]
                    if (row["catalog_sha256"]!=digest or row["source_id"]!=card["source_id"]
                        or row["contract_sha256"]!=card["contract_sha256"]
                        or row["evaluation_sha256"]!=card["evaluation"]["sha256"]):
                        continue
                    models.validate_card(card)
                    ref=card["artifact"]
                    if row["model_name"]=="pytorch_mlp" and row["experiment_id"]=="olist_observed_win":
                        ref=card["additional_artifacts"][0]
                    if row["artifact_sha256"]!=ref["sha256"]:
                        continue
                    with models.verified(ref,("data","processed")):
                        pass
                except (EligibilityError,models.Incompatible,KeyError,OSError,ValueError): continue
                visible.append(row)
        return visible


def chart_data(dsn,access,workspace,experiment,kind,key):
    with scope(dsn,access,workspace) as (conn,_,_):
        card,_,_=authorized_card(conn,workspace,experiment)
        if kind=="evaluation":
            ref=card["chart"]
        else:
            item=next((e for e in card["explanations"] if e["id"]==key),None)
            if not item: raise models.Incompatible("Explanation evidence unavailable")
            models.validate_card(card)
            ref=item["chart"]
        with models.verified(ref,("analysis","results","v2")) as stream:
            return stream.read()


def examples(dsn,access,workspace,experiment,key):
    with scope(dsn,access,workspace) as (conn,_,_):
        card,_,_=authorized_card(conn,workspace,experiment)
        return models.local_explanation(card,key)


def execute(fn,*args):
    try: return fn(*args)
    except InvalidCredentials: raise unauthorized() from None
    except (Forbidden,EligibilityError): raise HTTPException(403,"Research scope or eligible source unavailable") from None
    except models.Incompatible as e: raise HTTPException(409,str(e)) from None
    except DatabaseUnavailable as e:
        if getattr(e.__cause__,"sqlstate",None) in ("23514","42501"):
            raise HTTPException(403,"Research scope or eligible source unavailable") from None
        raise HTTPException(503,"Research service or local model evidence unavailable") from None
    except FileNotFoundError:
        raise HTTPException(503,"Research service or local model evidence unavailable") from None


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/model-lab",tags=["Private Research Model Lab"])

    @api.get("/experiments")
    def experiments(workspace_id: UUID,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(list_experiments,dsn,access,workspace_id)

    @api.post("/experiments/{experiment}/predict",status_code=201)
    def predict(workspace_id: UUID,experiment: str,payload: RunRequest,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(run_prediction,dsn,access,workspace_id,experiment,payload)

    @api.get("/runs")
    def runs(workspace_id: UUID,response: Response,limit: int=Query(50,ge=1,le=200),
             offset: int=Query(0,ge=0),access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(history,dsn,access,workspace_id,limit,offset)

    @api.get("/experiments/{experiment}/chart")
    def chart(workspace_id: UUID,experiment: str,access: str=Depends(token)):
        return Response(execute(chart_data,dsn,access,workspace_id,experiment,"evaluation",None),
                        media_type="image/png",headers={"Cache-Control":"no-store"})

    @api.get("/experiments/{experiment}/explanations/{key}/chart")
    def explanation_chart(workspace_id: UUID,experiment: str,key: str,access: str=Depends(token)):
        return Response(execute(chart_data,dsn,access,workspace_id,experiment,"explanation",key),
                        media_type="image/png",headers={"Cache-Control":"no-store"})

    @api.get("/experiments/{experiment}/explanations/{key}/examples")
    def explanation_examples(workspace_id: UUID,experiment: str,key: str,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(examples,dsn,access,workspace_id,experiment,key)

    return api
