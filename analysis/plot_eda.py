"""Generate presentation-ready figures from the aggregate EDA results."""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("plot_eda")

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = Path(__file__).resolve().parent
RESULTS = BASE / "results"
PURPLE = "#7952ca"
INK = "#20192a"
MUTED = "#70647c"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,
                     "axes.spines.top":False,"axes.spines.right":False,
                     "axes.labelcolor":MUTED,"xtick.color":MUTED,"ytick.color":INK})


def barh(frame, key, value, title, xlabel, filename, max_value=None, format_label=None):
    figure, axis = plt.subplots(figsize=(9.0,4.7), layout="constrained")
    bars = axis.barh(frame[key],frame[value],color=PURPLE,height=.63)
    axis.invert_yaxis()
    axis.set_title(title,loc="left",fontweight="bold",fontsize=15,pad=14,color=INK)
    axis.set_xlabel(xlabel)
    axis.grid(axis="x",alpha=.22)
    axis.set_axisbelow(True)
    labels = [format_label(v) if format_label else f"{v:,.0f}" for v in frame[value]]
    axis.bar_label(bars, labels=labels, padding=4, color=INK)
    if max_value is not None:
        axis.set_xlim(0,max_value)
    else:
        axis.set_xlim(0,max(frame[value])*1.18)
    figure.savefig(RESULTS / filename,dpi=150,bbox_inches="tight")
    plt.close(figure)


def main():
    source=pd.read_csv(RESULTS/"lead_conversion_by_source.csv")
    source=source.loc[source.total>=100].sort_values("conversion_rate_pct",ascending=False)
    source["source_n"]=source.lead_source+" (n="+source.total.astype(str)+")"
    barh(source,"source_n","conversion_rate_pct","Lead conversion by acquisition source","Conversion rate (%)","lead_source_conversion.png",110,lambda v:f"{v:.1f}%")
    band=pd.read_csv(RESULTS/"lead_conversion_by_time_band.csv")
    order=["0 seconds","1–120","121–600","601–1200","1201+"]
    band["time_band"]=pd.Categorical(band.time_band,categories=order,ordered=True)
    band=band.sort_values("time_band")
    band["band_n"]=band.time_band.astype(str)+" (n="+band.total.astype(str)+")"
    barh(band,"band_n","conversion_rate_pct","Conversion by website engagement time","Conversion rate (%)","lead_engagement_conversion.png",100,lambda v:f"{v:.1f}%")
    stages=pd.read_csv(RESULTS/"crm_deal_stages.csv")
    stages["deal_stage"]=pd.Categorical(stages.deal_stage,categories=["Prospecting","Engaging","Won","Lost"],ordered=True)
    barh(stages.sort_values("deal_stage"),"deal_stage","opportunities","CRM opportunity stage distribution","Number of opportunities","crm_stage_distribution.png")
    visitors=pd.read_csv(RESULTS/"shopper_conversion_by_visitor.csv")
    visitors["visitor_n"]=visitors.visitortype.str.replace("_"," ",regex=False)+" (n="+visitors.total.astype(str)+")"
    barh(visitors,"visitor_n","conversion_rate_pct","Shopping purchase rate by visitor type","Purchase rate (%)","shopper_visitor_conversion.png",35,lambda v:f"{v:.1f}%")

if __name__=="__main__":
    main()
