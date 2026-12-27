"""Run regression verification and visualize tested safeguard coverage by area."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"analysis/results/v2/safeguard-verification"


def category(test):
    name=test.id()
    if any(key in name for key in ("test_providers.","test_safeguard_faults.","test_00_provider_crm_flow")):
        return "Provider and AI integration"
    if any(key in name for key in ("test_workflows.","test_outreach.","test_00_workflow_studio","test_00_outreach_flow",
                                   "test_00_abm_flow","test_00_retention_and_followup_flow","test_00_campaign_optimization",
                                   "test_abm.","test_retention.","test_campaign_optimization.")):
        return "Workflow and human approval"
    if any(key in name for key in ("test_auth_workspaces.","test_api_foundation.","test_01_policy_and_scope_denials",
                                   "test_interface_and_unauthenticated_routes")):
        return "Authentication and permissions"
    if any(key in name for key in ("test_eligibility.","test_database_contracts.","test_compatibility.","test_model_lab.",
                                   "test_research_serving.","test_independent_validation.","test_public_platform_evaluation.",
                                   "test_00_compatibility_monitor")):
        return "Data and model safeguards"
    return "Business feature regression"


class VerificationResult(unittest.TextTestResult):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.counts=defaultdict(Counter)

    def addSuccess(self,test):
        super().addSuccess(test)
        self.counts[category(test)]["passed"]+=1

    def addFailure(self,test,error):
        super().addFailure(test,error)
        self.counts[category(test)]["failed"]+=1

    def addError(self,test,error):
        super().addError(test,error)
        self.counts[category(test)]["failed"]+=1

    def addSkip(self,test,reason):
        super().addSkip(test,reason)
        self.counts[category(test)]["skipped"]+=1


def visualize(report):
    categories=report["categories"]
    labels=list(categories)
    passed=[categories[name]["passed"] for name in labels]
    failed=[categories[name]["failed"] for name in labels]
    skipped=[categories[name]["skipped"] for name in labels]
    fig,ax=plt.subplots(figsize=(11,4.5))
    ax.barh(labels,passed,color="#6941C6",label="Passed")
    ax.barh(labels,failed,left=passed,color="#c74a65",label="Failed")
    ax.barh(labels,skipped,left=[a+b for a,b in zip(passed,failed)],color="#c5bdd7",label="Skipped")
    for pos,(p,f,s) in enumerate(zip(passed,failed,skipped)):
        ax.text(p+f+s+.4,pos,str(p+f+s),va="center",fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0,max([p+f+s for p,f,s in zip(passed,failed,skipped)]+[1])*1.15)
    ax.set_xlabel("Automated test cases")
    ax.set_title(f"Signal to Pipeline | {report['total']['passed']} regression checks passed",loc="left",fontweight="bold")
    ax.legend(loc="lower right",frameon=False)
    ax.spines[["top","right","left"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT/"safeguard-verification.png",dpi=160)
    plt.close(fig)


def main():
    suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"),pattern="test_*.py")
    result=unittest.TextTestRunner(verbosity=2,resultclass=VerificationResult).run(suite)
    counts={name:{key:values[key] for key in ("passed","failed","skipped")} for name,values in sorted(result.counts.items())}
    total={key:sum(values[key] for values in counts.values()) for key in ("passed","failed","skipped")}
    report={"verified_at":datetime.now(timezone.utc).isoformat(),"categories":counts,"total":total,
            "elapsed_tests":result.testsRun,"status":"passed" if result.wasSuccessful() and not result.skipped else "review_required"}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"regression-verification.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    visualize(report)
    print(json.dumps(report,indent=2))
    raise SystemExit(report["status"]!="passed")


if __name__=="__main__":
    main()
