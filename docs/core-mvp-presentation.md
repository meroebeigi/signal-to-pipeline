# TechLabs presentation — Signal to Pipeline 2.0

A concise eight-minute presentation outline, with the working application shown instead of a feature-by-feature tour. Use the existing [final report](FINAL_REPORT.md) for precise research methods. The numbers below are recorded historical evaluation evidence, not current commercial outcomes.

| Time | Slide / main point | Visual and narration |
|---|---|---|
| 0:00–0:45 | 1. From signal to reviewed sales action | One diagram: prospect/CRM → prioritize → draft & approve → handoff → measure. Marketing and sales work across disconnected systems; this platform connects them with traceable AI. |
| 0:45–1:35 | 2. Architecture with data boundaries | Show audited benchmark vs operational workspace in separate lanes, PostgreSQL + FastAPI and authenticated UI. Explain why real datasets, why scope separation. |
| 1:35–2:55 | 3. Evidence-driven prioritization | Model Lab: Olist sellers (2,944; 2 clusters, silhouette 0.408); observed-win ranking 2.28x vs 2.17x baseline top-20% lift. Say recorded win within 90 days, not actual conversion probability. |
| 2:55–4:55 | 4. Core workflow demonstration | Follow M1 → M2/M3 → M4 → M5 → M6 through M7 using the [runbook](core-mvp.md). Show honest awaiting-source CRM, draft queue, workflow editor and explicit reviewed-handoff/acceptance controls when permitted. Do not invent/send/approve anything without authorized real data. |
| 4:55–5:45 | 5. Intelligence and trustworthy decisions | Revenue dashboard and compatibility monitor; forecasting/churn available as research, not verified accounting revenue. Use SMS macro F1 0.971 → 0.459 as concrete domain-shift evidence. |
| 5:45–6:40 | 6. Engineering and evaluation | Show recorded 120 native regression passes, 11 evaluated experiments and 20 authenticated MCP tools; explain the new verification command and its limits. Optional extensions: Apollo/Clay, ICP/ABM, SHAP, Workflow Studio, customer health. |
| 6:40–8:00 | 7. Conclusion and next validation | Working local platform; no authorized operational accounts or company pilot in recorded delivery. Next: permitted source, model compatibility, approved draft/manual handoff and reconciled metrics. Ask mentor to agree on core demonstration and pilot requirements. |

## Slide-ready diagrams

```mermaid
flowchart LR
  A[Authorized operational CRM] --> B[Reviewed priority]
  B --> C[Evidence-based draft]
  C --> D[Human review]
  D --> E[Explicit human sales handoff]
  E --> F[Recorded KPIs]
  R[Separate source-native Model Lab] -. research findings only .-> B
```

The solid arrows represent a human-guided operational sequence with an implemented explicit reviewed-handoff gate; configured native/live and actual company-pilot validation are still pending, not an automatic commercial transaction. Historical benchmark identities never enter the CRM.

## Decisions to defend in Q&A

- Real source records make missing outcomes, timing and generalization measurable; fictional CRM records are not operational validation.
- PostgreSQL supports the existing workspace/brand isolation and permission architecture. SQLite/Streamlit are sensible for a reduced single-user proof, but rebuilding would discard completed functionality.
- Simpler models are retained where they outperform complex ones, and rules are distinct from probabilities.
- Independent transfer failure motivates authorization and source compatibility, rather than universal model claims.
- The core demonstration is intentionally smaller than the full platform; advanced research and MCP demonstrate engineering breadth without being core dependencies.
- No external messages were dispatched in recorded local delivery; no commercial ROI or productivity outcome has been measured.

Technical details and acceptance gates: [blueprint review](blueprint-alignment.md). Reproduction: [local delivery](phase-6-local-delivery.md).
