"""Clean source data and produce independent reproducible EDA summaries.

Run from any directory: python analysis/prepare_and_explore.py
Raw and row-level processed data remain local; aggregate results can be shared.
"""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("prepare_and_explore")

from pathlib import Path
import hashlib
import json
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "analysis" / "results"
PROCESSED.mkdir(parents=True, exist_ok=True)
RESULTS.mkdir(parents=True, exist_ok=True)

LEAD_FEATURES = [
    "lead_origin", "lead_source", "total_visits", "total_time_spent_on_website",
    "page_views_per_visit",
]
# Model candidates available at the snapshot; fit any imputers/encoders on training only.
LEAD_FIELDS = ["prospect_id", "lead_number", "converted", *LEAD_FEATURES]


def normalize_columns(frame):
    result = frame.copy()
    result.columns = result.columns.str.strip().str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_")
    return result


def read_source(relative):
    path = RAW / relative
    return pd.read_csv(path), hashlib.sha256(path.read_bytes()).hexdigest()


def clean_strings(frame):
    for col in frame.select_dtypes(include=["object", "string"]).columns:
        frame[col] = frame[col].astype("string").str.strip()
        frame[col] = frame[col].replace({"": pd.NA, "Select": pd.NA})
    return frame


def audit_table(frame):
    return {"rows":len(frame), "columns":len(frame.columns),
            "exact_duplicate_rows":int(frame.duplicated().sum()),
            "missing_cells":int(frame.isna().sum().sum()),
            "missing_by_column":{str(k):int(v) for k,v in frame.isna().sum().items() if v}}


def save(frame, name):
    frame.to_csv(PROCESSED / (name + ".csv"), index=False)


def aggregate_rates(frame, group, label):
    result = frame.groupby(group, dropna=False, observed=True)[label].agg(total="size", converted="sum").reset_index()
    result["conversion_rate_pct"] = (100 * result.converted / result.total).round(2)
    return result.sort_values("total", ascending=False)


def clean_leads(raw):
    leads = clean_strings(normalize_columns(raw)).rename(columns={"totalvisits":"total_visits"})
    source_aliases = {"google":"Google", "bing":"Bing"}
    leads["lead_source"] = leads["lead_source"].map(
        lambda value: source_aliases.get(value.lower(), value) if pd.notna(value) else pd.NA
    ).astype("string")
    assert leads["prospect_id"].is_unique and leads["lead_number"].is_unique
    assert set(leads["converted"]) == {0, 1}
    for col in ["total_visits", "total_time_spent_on_website", "page_views_per_visit"]:
        assert (leads[col].dropna() >= 0).all()
    # Source missingness and extreme values are preserved; later modelling fits
    # imputation, scaling and outlier handling using training records only.
    save(leads, "leads_clean")
    save(leads[LEAD_FIELDS], "lead_model_candidates")
    by_source = aggregate_rates(leads.assign(lead_source=leads["lead_source"].fillna("Unknown")), "lead_source", "converted")
    by_origin = aggregate_rates(leads, "lead_origin", "converted")
    by_source.to_csv(RESULTS / "lead_conversion_by_source.csv", index=False)
    by_origin.to_csv(RESULTS / "lead_conversion_by_origin.csv", index=False)
    # Use fixed, interpretable bands for descriptive summaries only.
    bands = pd.cut(leads["total_time_spent_on_website"], [-1,0,120,600,1200,float("inf")],
                   labels=["0 seconds","1–120","121–600","601–1200","1201+"])
    time_summary = aggregate_rates(leads.assign(time_band=bands), "time_band", "converted")
    time_summary.to_csv(RESULTS / "lead_conversion_by_time_band.csv", index=False)
    engagement = leads.groupby("converted")[["total_visits","total_time_spent_on_website","page_views_per_visit"]].median().reset_index()
    engagement.to_csv(RESULTS / "lead_median_engagement.csv", index=False)
    return leads, {"converted":int(leads.converted.sum()),"conversion_rate_pct":round(leads.converted.mean()*100,2),
                   "email_suppressed":int(leads.do_not_email.eq("Yes").sum()),
                   "call_suppressed":int(leads.do_not_call.eq("Yes").sum()),
                   "maximum_visits":float(leads.total_visits.max()),"maximum_page_views_per_visit":float(leads.page_views_per_visit.max())}


def clean_crm(pipeline, accounts, products, teams):
    deals = clean_strings(normalize_columns(pipeline))
    accounts = clean_strings(normalize_columns(accounts))
    products = clean_strings(normalize_columns(products))
    teams = clean_strings(normalize_columns(teams))
    aliases = int(deals["product"].eq("GTXPro").sum())
    deals["product"] = deals["product"].replace({"GTXPro":"GTX Pro"})
    for col in ["engage_date","close_date"]:
        deals[col] = pd.to_datetime(deals[col], errors="raise")
    assert deals.opportunity_id.is_unique
    assert accounts.account.is_unique and products["product"].is_unique and teams.sales_agent.is_unique
    assert deals.account.dropna().isin(accounts.account).all()
    assert deals["product"].isin(products["product"]).all()
    assert deals.sales_agent.isin(teams.sales_agent).all()
    closed = deals.deal_stage.isin(["Won","Lost"])
    # Open deal values/dates are structurally absent. Preserve their nulls.
    assert deals.loc[~closed, ["close_date","close_value"]].isna().all().all()
    assert deals.loc[closed, ["close_date","close_value"]].notna().all().all()
    assert deals.loc[closed,"engage_date"].notna().all()
    assert (deals.loc[closed,"close_date"] >= deals.loc[closed,"engage_date"]).all()
    merged = deals.merge(accounts,on="account",how="left",validate="many_to_one",indicator="account_match")
    merged = merged.merge(products,on="product",how="left",validate="many_to_one")
    merged = merged.merge(teams,on="sales_agent",how="left",validate="many_to_one")
    assert len(merged)==len(deals)
    assert merged.sales_price.notna().all() and merged.regional_office.notna().all()
    merged["sales_cycle_days"] = (merged.close_date - merged.engage_date).dt.days.astype("Int64")
    merged["is_closed"] = merged.deal_stage.isin(["Won","Lost"])
    merged["is_won"] = merged.deal_stage.eq("Won")
    # Account segmentation candidates are separate, at one row per company.
    save(accounts, "crm_accounts_clean")
    save(products, "crm_products_clean")
    save(teams, "crm_sales_teams_clean")
    save(deals, "crm_opportunities_clean")
    save(merged, "crm_opportunities_enriched")
    stages = merged.groupby("deal_stage").size().rename("opportunities").reset_index()
    stages.to_csv(RESULTS / "crm_deal_stages.csv",index=False)
    product = merged.groupby("product").agg(opportunities=("opportunity_id","size"),
        closed=("is_closed","sum"), won=("is_won","sum"),
        closed_value=("close_value",lambda v:v.sum(min_count=1))).reset_index()
    product["win_rate_pct"] = (100*product.won/product.closed).round(2)
    product.sort_values("closed_value",ascending=False).to_csv(RESULTS / "crm_product_performance.csv",index=False)
    region = merged.groupby("regional_office").agg(opportunities=("opportunity_id","size"), closed=("is_closed","sum"), won=("is_won","sum"), closed_value=("close_value",lambda v:v.sum(min_count=1))).reset_index()
    region["win_rate_pct"] = (100*region.won/region.closed).round(2)
    region.to_csv(RESULTS / "crm_region_performance.csv",index=False)
    accounted = merged["account_match"].eq("both")
    won = merged.is_won
    return merged, {"product_aliases_fixed":aliases,"linked_accounts":int(accounted.sum()),
        "unlinked_accounts":int((~accounted).sum()),"closed":int(closed.sum()),
        "won":int(won.sum()),"lost":int(merged.deal_stage.eq("Lost").sum()),
        "open":int((~closed).sum()),"win_rate_pct":round(100*won.sum()/closed.sum(),2),
        "won_revenue_source_units":int(merged.loc[won,"close_value"].sum()),
        "median_closed_sales_cycle_days":float(merged.loc[merged.is_closed,"sales_cycle_days"].median())}


def clean_shoppers(raw):
    shoppers = normalize_columns(raw)
    assert shoppers.isna().sum().sum()==0
    assert set(shoppers.revenue)=={True, False}
    # Retain repeated observations without user IDs. Group identical candidate
    # feature vectors in future train/test splits (the target is never in the hash).
    candidates = shoppers.drop(columns=["revenue","pagevalues"])
    shoppers["feature_group"] = pd.util.hash_pandas_object(candidates,index=False).map(str)
    save(shoppers,"online_shoppers_clean")
    save(shoppers.drop(columns=["pagevalues"]),"online_shoppers_model_candidates")
    aggregate_rates(shoppers,"visitortype","revenue").to_csv(RESULTS/"shopper_conversion_by_visitor.csv",index=False)
    aggregate_rates(shoppers,"month","revenue").to_csv(RESULTS/"shopper_conversion_by_month.csv",index=False)
    return shoppers, {"purchases":int(shoppers.revenue.sum()),"purchase_rate_pct":round(100*shoppers.revenue.mean(),2),
        "repeated_feature_rows":int(shoppers.feature_group.duplicated().sum())}


def main():
    source_paths = ["lead-scoring/Leads.csv","crm-sales/sales_pipeline.csv",
                    "crm-sales/accounts.csv","crm-sales/products.csv","crm-sales/sales_teams.csv",
                    "online-shoppers/online_shoppers_intention.csv"]
    source = {}
    audit = {}
    for relative in source_paths:
        frame, digest = read_source(relative)
        source[relative] = frame
        audit[relative] = {"sha256":digest,"before":audit_table(frame)}
    leads, lead_stats = clean_leads(source[source_paths[0]])
    crm, crm_stats = clean_crm(*(source[p] for p in source_paths[1:5]))
    shoppers, shopper_stats = clean_shoppers(source[source_paths[5]])
    audit[source_paths[0]]["after"] = audit_table(leads)
    audit[source_paths[1]]["after_enriched"] = audit_table(crm)
    audit[source_paths[5]]["after"] = audit_table(shoppers)
    for relative, output in zip(source_paths[2:5],["crm_accounts_clean","crm_products_clean","crm_sales_teams_clean"]):
        audit[relative]["after"] = audit_table(pd.read_csv(PROCESSED/(output+".csv")))
    summary={"lead_scoring":lead_stats,"crm_sales":crm_stats,"online_shoppers":shopper_stats,"audit":audit}
    (RESULTS/"data_quality_and_eda.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in summary.items() if k!="audit"},indent=2))

if __name__=="__main__":
    main()
