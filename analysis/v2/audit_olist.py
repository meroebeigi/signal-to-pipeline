"""Read-only Olist 2.0 provenance, integrity and eligibility evidence audit.

Run: python analysis/v2/audit_olist.py
Only aggregate diagnostics are written. No source or processed records are changed.
"""
from pathlib import Path
import hashlib
import json
import zipfile

import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
RAW=ROOT/"data"/"raw"
OUT=ROOT/"analysis"/"results"/"v2"/"olist-audit"
SOURCES={
    "olist_funnel":{"folder":"olist-funnel","ref":"olistbr/marketing-funnel-olist",
        "sha256":"d476efe8d16ab267ce10535859ed3dd2d6e186bbb50c9d405a1e7bc05c200171"},
    "olist_ecommerce":{"folder":"olist-ecommerce","ref":"olistbr/brazilian-ecommerce",
        "sha256":"967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784"},
}
TABLES={
    "olist_marketing_qualified_leads_dataset":"mql",
    "olist_closed_deals_dataset":"deals",
    "olist_customers_dataset":"customers",
    "olist_geolocation_dataset":"geolocation",
    "olist_order_items_dataset":"items",
    "olist_order_payments_dataset":"payments",
    "olist_order_reviews_dataset":"reviews",
    "olist_orders_dataset":"orders",
    "olist_products_dataset":"products",
    "olist_sellers_dataset":"sellers",
    "product_category_name_translation":"categories",
}
KEYS={
    "mql":["mql_id"],"deals":["mql_id"],"customers":["customer_id"],
    "geolocation":["geolocation_zip_code_prefix"],"items":["order_id","order_item_id"],
    "payments":["order_id","payment_sequential"],"reviews":["review_id"],
    "orders":["order_id"],"products":["product_id"],"sellers":["seller_id"],
    "categories":["product_category_name"],
}
DATES={
    "mql":["first_contact_date"],"deals":["won_date"],
    "items":["shipping_limit_date"],"reviews":["review_creation_date","review_answer_timestamp"],
    "orders":["order_purchase_timestamp","order_approved_at","order_delivered_carrier_date",
              "order_delivered_customer_date","order_estimated_delivery_date"],
}
RELATIONSHIPS=[
    ("deals","mql_id","mql","mql_id","documented funnel key"),
    ("deals","seller_id","sellers","seller_id","documented funnel-commerce link; partial"),
    ("items","order_id","orders","order_id","order-item parent"),
    ("items","seller_id","sellers","seller_id","seller parent"),
    ("items","product_id","products","product_id","product parent"),
    ("orders","customer_id","customers","customer_id","customer parent"),
    ("payments","order_id","orders","order_id","payment parent"),
    ("reviews","order_id","orders","order_id","review parent"),
    ("products","product_category_name","categories","product_category_name","translation lookup"),
    ("customers","customer_zip_code_prefix","geolocation","geolocation_zip_code_prefix","optional many-to-many lookup"),
    ("sellers","seller_zip_code_prefix","geolocation","geolocation_zip_code_prefix","optional many-to-many lookup"),
]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_and_verify():
    frames={};manifest=[]
    for source,info in SOURCES.items():
        folder=RAW/info["folder"]
        archive=folder/"source.zip"
        digest=sha256(archive.read_bytes())
        assert digest==info["sha256"],f"{source} archive contents changed"
        metadata_path=folder/"dataset-metadata.json"
        metadata=json.loads(metadata_path.read_text(encoding="utf-8-sig"))
        assert metadata["ref"]==info["ref"] and metadata["licenseName"]=="CC BY-NC-SA 4.0"
        manifest.append({"source":source,"publisher_ref":metadata["ref"],"creator":metadata["creatorName"],
                         "version":metadata["currentVersionNumber"],"last_updated_publisher":metadata["lastUpdated"],
                         "license":metadata["licenseName"],"archive_sha256":digest,
                         "metadata_sha256":sha256(metadata_path.read_bytes()),"files":[]})
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            for name in z.namelist():
                path=Path(name)
                if path.suffix.lower()!=".csv":continue
                table=TABLES[path.stem]
                contents=z.read(name)
                rawfile=folder/path.name
                assert rawfile.read_bytes()==contents,f"Extracted file mismatch: {path.name}"
                df=pd.read_csv(rawfile)
                assert table not in frames
                frames[table]=df
                manifest[-1]["files"].append({"name":path.name,"table":table,"bytes":len(contents),
                                             "sha256":sha256(contents)})
    assert set(frames)==set(KEYS)
    return frames,manifest


def audit_tables(frames):
    summaries=[];columns=[];dates=[]
    for name,df in frames.items():
        key=KEYS[name]
        null_keys=df[key].isna().any(axis=1)
        summaries.append({"table":name,"rows":len(df),"columns":len(df.columns),
            "exact_duplicate_rows":int(df.duplicated().sum()),"missing_cells":int(df.isna().sum().sum()),
            "candidate_key":" + ".join(key),"null_key_rows":int(null_keys.sum()),
            "repeated_key_rows_after_first":int(df.loc[~null_keys,key].duplicated().sum()),
            "distinct_candidate_keys":int(df.loc[~null_keys,key].drop_duplicates().shape[0])})
        for column,s in df.items():
            row={"table":name,"field":column,"dtype":str(s.dtype),"rows":len(s),"missing":int(s.isna().sum()),
                 "missing_pct":float(s.isna().mean()*100),"distinct_non_null":int(s.nunique())}
            if pd.api.types.is_numeric_dtype(s) and not any(token in column for token in ["zip_code","_id","latitude","longitude","geolocation_lat","geolocation_lng"]):
                observed=s.dropna()
                if len(observed):
                    row.update({"minimum":float(observed.min()),"median":float(observed.median()),"maximum":float(observed.max()),
                                "negative_values":int(observed.lt(0).sum())})
            columns.append(row)
        for column in DATES.get(name,[]):
            s=df[column]
            parsed=pd.to_datetime(s,errors="coerce",format="mixed")
            dates.append({"table":name,"field":column,"missing":int(s.isna().sum()),
                          "non_null_invalid":int((s.notna()&parsed.isna()).sum()),
                          "minimum":str(parsed.min()),"maximum":str(parsed.max())})
    return pd.DataFrame(summaries),pd.DataFrame(columns),pd.DataFrame(dates)


def audit_relationships(frames):
    rows=[]
    for child,field,parent,parent_field,role in RELATIONSHIPS:
        left=frames[child][field]
        right=frames[parent][parent_field]
        present=left.notna()
        matched=present&left.isin(right.dropna())
        rows.append({"child":child,"child_key":field,"parent":parent,"parent_key":parent_field,
                     "relationship":role,"child_rows":len(left),"null_child_keys":int((~present).sum()),
                     "matched_child_rows":int(matched.sum()),
                     "unmatched_non_null_child_rows":int((present&~matched).sum()),
                     "distinct_unmatched_non_null_child_keys":int(left[present&~matched].nunique()),
                     "parent_repeated_keys_after_first":int(right.dropna().duplicated().sum())})
    return pd.DataFrame(rows)


def funnel_checks(frames):
    mql=frames["mql"];deals=frames["deals"]
    joined=mql.merge(deals[["mql_id","seller_id","won_date"]],how="left",on="mql_id",validate="one_to_one",indicator=True)
    first=pd.to_datetime(joined.first_contact_date,format="mixed")
    won=pd.to_datetime(joined.won_date,format="mixed")
    recorded=joined._merge.eq("both")
    delay=(won-first).dt.total_seconds()/86400
    latest=won.max()
    apparent_mature=first+pd.Timedelta(days=90)<=latest
    seller_match=deals.seller_id.isin(frames["sellers"].seller_id)
    # Check timing of documented linked sellers, not just key overlap.
    linked_sales=frames["items"][["seller_id","order_id"]].merge(
        frames["orders"][["order_id","order_purchase_timestamp"]],on="order_id",validate="many_to_one")
    linked_sales=linked_sales.merge(deals[["seller_id","won_date"]],on="seller_id",how="inner",validate="many_to_one")
    linked_sales["purchase_time"]=pd.to_datetime(linked_sales.order_purchase_timestamp,format="mixed")
    linked_sales["won_time"]=pd.to_datetime(linked_sales.won_date,format="mixed")
    before=linked_sales.purchase_time.lt(linked_sales.won_time)
    funnel={
        "mqls":len(mql),"recorded_win_matches":int(recorded.sum()),"no_recorded_win":int((~recorded).sum()),
        "recorded_win_share_pct":100*recorded.mean(),"distinct_closed_sellers":int(deals.seller_id.nunique()),
        "matched_closed_seller_rows":int(seller_match.sum()),"matched_unique_closed_sellers":int(deals.loc[seller_match,"seller_id"].nunique()),
        "linked_seller_order_item_rows":len(linked_sales),
        "linked_seller_items_purchased_before_recorded_win":int(before.sum()),
        "linked_sellers_with_pre_win_order_items":int(linked_sales.loc[before,"seller_id"].nunique()),
        "first_contact_missing":int(first.isna().sum()),"won_date_missing_among_matched":int((recorded&won.isna()).sum()),
        "win_before_contact":int((recorded&delay.lt(0)).sum()),
        "min_win_delay_days":float(delay[recorded].min()),"median_win_delay_days":float(delay[recorded].median()),
        "max_win_delay_days":float(delay[recorded].max()),
        "recorded_win_within_90_days":int((recorded&delay.between(0,90)).sum()),
        "recorded_win_after_90_days":int((recorded&delay.gt(90)).sum()),
        "provisional_90_day_cohort_rows_excluding_invalid_win":int((~(recorded&delay.lt(0))&apparent_mature).sum()),
        "provisional_90_day_no_recorded_win":int((~(recorded&delay.lt(0))&apparent_mature&~(recorded&delay.between(0,90))).sum()),
        "first_contact_after_latest_win_minus_90_days":int((~apparent_mature).sum()),
        "latest_observed_win":str(latest),
        "interpretation":"Latest observed win is not proof of complete outcome coverage. A 90-day recorded-win target remains provisional.",
    }
    origin=joined.origin.fillna("Missing").where(joined.origin.ne("unknown"),"unknown").replace("", "Blank")
    joined=joined.assign(contact_month=first.dt.to_period("M").astype(str),origin_group=origin,
                         recorded_win=recorded,win_90=(recorded&delay.between(0,90)))
    for field in ["contact_month","origin_group"]:
        table=joined.groupby(field,dropna=False).agg(mqls=("mql_id","size"),recorded_wins=("recorded_win","sum"),
                                                   recorded_wins_90d=("win_90","sum")).reset_index()
        table["recorded_win_share_pct"]=100*table.recorded_wins/table.mqls
        table.to_csv(OUT/f"funnel_by_{field}.csv",index=False,float_format="%.4f")
    return funnel


def commerce_checks(frames):
    orders=frames["orders"];items=frames["items"];payments=frames["payments"];reviews=frames["reviews"]
    order_ids=set(orders.order_id)
    item_ids=set(items.order_id)
    payment_ids=set(payments.order_id)
    review_ids=set(reviews.order_id)
    # First aggregate each child table to order grain. Currency source is BRL
    # context; report original units here and verify source semantics before financial use.
    item_order=items.groupby("order_id").agg(item_rows=("order_item_id","size"),
        merchandise_value=("price","sum"),freight=("freight_value","sum")).reset_index()
    payment_order=payments.groupby("order_id").agg(payment_rows=("payment_sequential","size"),
        payment_value=("payment_value","sum")).reset_index()
    safe=orders[["order_id","order_status","order_purchase_timestamp"]].merge(
        item_order,on="order_id",how="left",validate="one_to_one").merge(payment_order,on="order_id",how="left",validate="one_to_one")
    assert len(safe)==len(orders)
    matched=safe.merchandise_value.notna()&safe.payment_value.notna()
    difference=(safe.payment_value-safe.merchandise_value-safe.freight).loc[matched]
    # Demonstrate potential fanout without actually multiplying source rows.
    payment_counts=payments.groupby("order_id").size()
    item_matches=items.loc[items.order_id.isin(payment_counts.index)]
    matched_merchandise=float(item_matches.price.sum())
    naive_merchandise=float((item_matches.price*item_matches.order_id.map(payment_counts)).sum())
    double_counts=items.groupby("order_id").size().gt(1)
    multi_sellers=items.groupby("order_id").seller_id.nunique().gt(1)
    multi_payments=payments.groupby("order_id").size().gt(1)
    multi_reviews=reviews.groupby("order_id").size().gt(1)
    purchase=pd.to_datetime(orders.order_purchase_timestamp,format="mixed")
    approved=pd.to_datetime(orders.order_approved_at,format="mixed")
    carrier=pd.to_datetime(orders.order_delivered_carrier_date,format="mixed")
    delivered=pd.to_datetime(orders.order_delivered_customer_date,format="mixed")
    expected=pd.to_datetime(orders.order_estimated_delivery_date,format="mixed")
    monthly=safe.assign(purchase_month=pd.to_datetime(safe.order_purchase_timestamp,format="mixed").dt.to_period("M").astype(str)).groupby("purchase_month").agg(
        orders=("order_id","size"),orders_with_items=("item_rows","count"),
        orders_with_payments=("payment_rows","count"),merchandise_value_source_units=("merchandise_value",lambda x:x.sum(min_count=1))).reset_index()
    monthly.to_csv(OUT/"commerce_purchase_months.csv",index=False,float_format="%.2f")
    orders.order_status.value_counts(dropna=False).rename_axis("status").reset_index(name="orders").to_csv(OUT/"order_status_counts.csv",index=False)
    return {
        "orders":len(orders),"orders_without_items":len(order_ids-item_ids),"orders_without_payments":len(order_ids-payment_ids),
        "orders_without_reviews":len(order_ids-review_ids),"orders_with_multiple_items":int(double_counts.sum()),
        "orders_with_multiple_sellers":int(multi_sellers.sum()),"orders_with_multiple_payments":int(multi_payments.sum()),
        "orders_with_multiple_reviews":int(multi_reviews.sum()),"matched_order_item_and_payment_total":int(matched.sum()),
        "orders_with_item_plus_freight_vs_payment_difference_gt_0_01":int(difference.abs().gt(.01+1e-8).sum()),
        "matched_item_merchandise_before_payment_join":round(matched_merchandise,2),
        "illustrative_naive_item_payment_join_merchandise":round(naive_merchandise,2),
        "illustrative_naive_join_overstatement_pct":round(100*(naive_merchandise/matched_merchandise-1),4),
        "merchandise_value_total_source_units":round(float(item_order.merchandise_value.sum()),2),
        "freight_value_total_source_units":round(float(item_order.freight.sum()),2),
        "payments_total_source_units":round(float(payment_order.payment_value.sum()),2),
        "approval_before_purchase":int((approved<purchase).sum()),"carrier_before_approval":int((carrier<approved).sum()),
        "delivery_before_carrier":int((delivered<carrier).sum()),"delivery_before_purchase":int((delivered<purchase).sum()),
        "estimated_delivery_before_purchase":int((expected<purchase).sum()),
        "delivered_status_without_customer_delivery_date":int((orders.order_status.eq("delivered")&delivered.isna()).sum()),
        "negative_item_price":int(items.price.lt(0).sum()),"negative_freight":int(items.freight_value.lt(0).sum()),
        "negative_payment_value":int(payments.payment_value.lt(0).sum()),
        "distinct_customer_unique_ids":int(frames["customers"].customer_unique_id.nunique()),
        "repeated_review_ids":int(reviews.review_id.duplicated().sum()),
        "repeated_review_order_composite_keys":int(reviews[["review_id","order_id"]].duplicated().sum()),
        "review_ids_with_multiple_orders":int(reviews.groupby("review_id").order_id.nunique().gt(1).sum()),
        "geolocation_distinct_zip_prefixes":int(frames["geolocation"].geolocation_zip_code_prefix.nunique()),
        "geolocation_zip_prefixes_multiple_rows":int(frames["geolocation"].groupby("geolocation_zip_code_prefix").size().gt(1).sum()),
        "interpretation":"Item price is marketplace merchandise value and payment is recorded customer payment. Neither establishes Olist net revenue."
    }


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    frames,manifest=load_and_verify()
    table,column,date=audit_tables(frames)
    relationship=audit_relationships(frames)
    table.to_csv(OUT/"table_quality.csv",index=False)
    column.to_csv(OUT/"column_quality.csv",index=False,float_format="%.6f")
    date.to_csv(OUT/"date_quality.csv",index=False)
    relationship.to_csv(OUT/"relationship_quality.csv",index=False)
    (OUT/"provenance_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    summary={"funnel":funnel_checks(frames),"commerce":commerce_checks(frames)}
    (OUT/"audit_summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(table.to_string(index=False))
    print(relationship.to_string(index=False))
    print(json.dumps(summary,indent=2))

if __name__=="__main__":
    main()
