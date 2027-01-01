"""Report readiness gates without approving a source, model, or business action."""
import argparse
import json
from scripts import verify_core_mvp as core


def readiness(recorded, live=None):
    """Distinguish historical evidence from current read-only observations."""
    source = recorded["active_source_grants"] if live is None else live["operational_source_grants_active"]
    accounts = (recorded["operational_accounts"] > 0) if live is None else live["modules"]["M1"]["account_visible"]
    models = recorded["operational_model_registry_entries_current"]
    return {
        "evidence_basis": "recorded_snapshot_not_current" if live is None else "live_scoped_read_only_plus_recorded_evidence",
        "overall": "pilot_not_validated",
        "gates": {
            "operational_source": {"status": "needs_authorization" if not source else "source_visible_requires_review",
                                   "active_grants": source},
            "real_company_crm": {"status": "no_accounts_observed" if not accounts else "records_visible_pilot_not_validated"},
            "operational_model_approval": {"status": "withheld_no_registry_entries" if not models else "registry_entries_require_scope_validation",
                                           "registry_entries": models},
            "reviewed_handoff": {"status": "implementation_requires_native_integration_and_real_pilot"},
            "independent_company_evaluation": {"status": "requires_authorized_labelled_cohort"},
            "commercial_outcomes": {"status": "unmeasured_requires_company_baseline_and_outcomes"},
            "production_deployment": {"status": "not_validated_requires_deployment_security_review"},
        },
        "next_action": "obtain_permitted_real_company_source_and_agree_pilot_protocol",
        "external_outreach_performed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Read current private loopback workspace and source states")
    args = parser.parse_args()
    try:
        core.verify_contracts()
        recorded = core.recorded_report()
        live = core.live_report(core.LocalClient(), core.read_json(core.CREDENTIALS)) if args.live else None
        print(json.dumps(readiness(recorded,live),indent=2))
    except (core.CheckError,OSError,ValueError,TypeError,KeyError):
        parser.exit(1,"Readiness check failed; verify source evidence and authorized local setup.\n")


if __name__=="__main__":
    main()
