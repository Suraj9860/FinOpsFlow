# FinOpsFlow v0.4.7 — Advanced cost optimization scenario planner

## Changes

- Replaces the single-service savings calculator on Cost Optimization with a
  multi-service planner. Original investigation priorities, provider comparison,
  resource costs and monthly growth analysis remain intact.
- Select a complete calendar month, billed/effective cost and provider/service
  groups. Check every selected provider has daily observations. Group totals
  and record counts reconcile independently to provider totals in exact cents.
- Apply shared or individual hypothetical reduction rates (0–50%) to distinct
  positive net service groups. Signed net credit groups and unselected groups
  remain unchanged. No double-counting across service instances.
- Monthly and annualized reductions, projected monthly portfolio cost, assumed
  one-time implementation cost, first-year net scenario benefit and simple payback.
- A stacked scenario chart, review priorities ordered by modeled reduction,
  investigation suggestions, detailed CSV and one-row portfolio summary export.
- README updated to v0.4.7. No new dependencies or dataset changes.

Annualization is 12 copies of a single historical month with unchanged billing
and immediate reductions. Assumes no growth, seasonality, discounting or
recurring implementation costs. The billing data is synthetic; cost-based
priorities are not utilization or pricing findings and modeled reductions are
not actual savings or approved recommendations.

## Test and run

```cmd
python -m unittest discover -s tests -p test_optimization_planner.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

Open Cost Optimization > Savings scenario planner. Select all providers and full
2025. Set December, choose both cost measures, vary the rates and one-time cost,
export both reports, and check missing-month guidance with a partial date range.
Verify the other five dashboards are unchanged. Commit generated source and
documentation, not the temporary installer.
