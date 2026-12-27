"""Public business dataset evaluation. Source-native aggregates, no operational CRM imports."""
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator
import pandas as pd
from analysis.v2.eligibility import EligibilityGuard, EligibilityError
from analysis.v2.independent_validation import input_archive

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "analysis/results/v2/public-platform-evaluation"
REGISTRY = ROOT / "data/dataset-registry-v2.json"
VALIDATION_REGISTRY = ROOT / "data/validation-registry-v1.json"


def read(guard, source, name, columns):
    with guard.open_audited_input(source,name) as stream:
        return pd.read_csv(stream,usecols=columns,sep=guard.file_record(source,name)["delimiter"])


def rate(numerator,denominator):
    return float(numerator/denominator) if denominator else None


def funnel(guard):
    source="olist_funnel"
    guard.authorize_derived_research(source,"observed_record_linkage_90d")
    guard.authorize_relationship((source,"mql"),(source,"deals"),["mql_id"])
    mql=read(guard,source,"mql",["mql_id","first_contact_date"])
    deals=read(guard,source,"deals",["mql_id","won_date"])
    rows=mql.merge(deals,on="mql_id",how="left",validate="one_to_one")
    elapsed=pd.to_datetime(rows.won_date)-pd.to_datetime(rows.first_contact_date)
    positive=elapsed.notna() & elapsed.between(pd.Timedelta(0),pd.Timedelta(days=90))
    return {"scope":"Historical seller acquisition","metrics":{"leads":len(mql),"linked_deals":int(rows.won_date.notna().sum()),
            "recorded_win_within_90_days":int(positive.sum()),"unlinked_leads":int(rows.won_date.isna().sum()),
            "recorded_link_rate":rate(positive.sum(),len(mql))},
            "limitations":"Unlinked lead dispositions are unknown; recorded-link rate is not a true conversion rate."}


def ecommerce(guard):
    source="olist_ecommerce"
    guard.authorize_derived_research(source,"merchandise_forecasting")
    guard.authorize_relationship((source,"items"),(source,"orders"),["order_id"])
    orders=read(guard,source,"orders",["order_id","order_purchase_timestamp"])
    items=read(guard,source,"items",["order_id","order_item_id","price"])
    if not orders.order_id.is_unique or items.duplicated(["order_id","order_item_id"]).any():
        raise ValueError("Unexpected order grain")
    joined=items.merge(orders,on="order_id",validate="many_to_one")
    if len(joined)!=len(items):
        raise ValueError("Unmatched order item")
    return {"scope":"Historical marketplace orders","metrics":{"orders":len(orders),"orders_with_items":int(items.order_id.nunique()),
            "item_rows":len(items),"recorded_item_value_brl":float(items.price.sum()),
            "order_item_coverage":rate(items.order_id.nunique(),len(orders))},
            "limitations":"Item prices include the recorded order statuses; cash, net revenue, cost and attribution are unavailable."}


def outcomes(guard, source, contract, positive, scope, label, limitation):
    batch=guard.load_training_data(source,contract)
    y=batch.y
    return {"scope":scope,"metrics":{"observations":len(y),label:int((y==positive).sum()),
            "observed_positive_rate":float((y==positive).mean()),"feature_columns":len(batch.X.columns)},
            "limitations":limitation}


def retail():
    with input_archive("uci_online_retail","retail_native_method_reproduction") as archive:
        members=[n for n in archive.namelist() if n.lower().endswith(".xlsx")]
        if len(members)!=1:
            raise ValueError("Unexpected workbook")
        with archive.open(members[0]) as stream:
            rows=pd.read_excel(io.BytesIO(stream.read()),usecols=["InvoiceNo","Quantity","InvoiceDate","UnitPrice","CustomerID"])
    valid=rows.InvoiceNo.notna() & rows.InvoiceDate.notna() & rows.Quantity.gt(0) & rows.UnitPrice.gt(0) & ~rows.InvoiceNo.astype(str).str.startswith("C")
    sales=rows[valid]
    return {"scope":"Historical UK retailer","metrics":{"transaction_lines":len(rows),"positive_sale_lines":len(sales),
            "positive_invoices":int(sales.InvoiceNo.nunique()),"identified_customers":int(sales.CustomerID.nunique()),
            "recorded_positive_value_gbp":float((sales.Quantity*sales.UnitPrice).sum()),
            "missing_customer_rows":int(sales.CustomerID.isna().sum())},
            "limitations":"No unique line ID; positive item value excludes refunds and is not net cash or accounting revenue."}


def evaluate():
    guard=EligibilityGuard()
    data={"olist_funnel":funnel(guard),"olist_ecommerce":ecommerce(guard),
          "uci_bank_marketing":outcomes(guard,"uci_bank_marketing","campaign_response_pre_contact","yes",
              "Historical bank campaign","deposit_responses","Campaign response is observed; no cost, causal lift or permission."),
          "uci_online_shoppers":outcomes(guard,"uci_online_shoppers","purchase_arrival_context",True,
              "Historical e-commerce sessions","purchase_sessions","Session purchase is not a person-level conversion or recorded revenue."),
          "uci_iranian_churn":outcomes(guard,"uci_iranian_churn","telecom_churn_9month",1,
              "Historical telecom cohort","month12_churn","Observed churn label is not an operational alert or retention result."),
          "uci_online_retail":retail()}
    for source in data:
        try:
            guard.authorize_source(source,"operational")
        except EligibilityError:
            data[source]["operational_access"]="denied"
        else:
            raise ValueError("Unexpected operational approval")
    return {"evaluated_at":datetime.now(timezone.utc).isoformat(),
            "registry_sha256":hashlib.sha256(REGISTRY.read_bytes()).hexdigest(),
            "validation_registry_sha256":hashlib.sha256(VALIDATION_REGISTRY.read_bytes()).hexdigest(),
            "sources":data,"scope":"research benchmark only"}


def visualize(report):
    data=report["sources"]
    a=data["olist_funnel"]["metrics"]
    rates=[a["recorded_link_rate"],*[data[k]["metrics"]["observed_positive_rate"] for k in
            ("uci_bank_marketing","uci_online_shoppers","uci_iranian_churn")]]
    fig,axes=plt.subplots(1,2,figsize=(11,4.2))
    names=["Olist 90-day recorded link","Bank deposit response","Shopper purchase","Telecom month-12 churn"]
    axes[0].barh(names,[100*x for x in rates],color="#6941c6")
    axes[0].set(xlabel="Source-native observation share (%)",title="Historical outcomes by source")
    axes[0].invert_yaxis()
    for i,value in enumerate(rates): axes[0].text(value*100+.3,i,f"{value:.1%}",va="center")
    axes[0].set_xlim(0,max(rates)*100+6)
    labels=["Olist marketplace item rows","UK retailer sales lines"]
    counts=[data["olist_ecommerce"]["metrics"]["item_rows"],data["uci_online_retail"]["metrics"]["positive_sale_lines"]]
    axes[1].barh(labels,counts,color=["#9172d6","#3b246c"])
    axes[1].set(xlabel="Recorded lines",title="Commercial data coverage")
    axes[1].invert_yaxis()
    for i,value in enumerate(counts): axes[1].text(value+10000,i,f"{value:,}",va="center")
    axes[1].set_xlim(0,max(counts)*1.25)
    axes[1].xaxis.set_major_locator(MultipleLocator(200000))
    axes[1].xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value/1000:.0f}k" if value else "0"))
    fig.suptitle("Public business datasets | independent historical contexts")
    fig.tight_layout()
    fig.savefig(OUT/"public-platform-evaluation.png",dpi=160)
    plt.close(fig)


def main():
    report=evaluate()
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"results.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    visualize(report)
    print(json.dumps(report["sources"],indent=2))


if __name__=="__main__":
    main()
