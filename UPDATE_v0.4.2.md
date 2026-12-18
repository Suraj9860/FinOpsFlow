# FinOpsFlow v0.4.2 — Shared cost allocation and showback
Date: 18 December 2026

- Upgrade the Cost Allocation page only. Preserve the existing six-page navigation, v0.4.1 Unit Economics, billing CSV and DuckDB warehouse.
- Select billed or effective cost, billing dates, currency and providers using the existing warehouse filters.
- Allocate each month's net Shared Services pool using positive monthly direct spending, an equal split, or custom weights.
- Equal/custom methods include every named business unit seen in the selected date/provider/currency scope, even when a unit has no direct cost in a specific month. Direct-weighted allocation uses positive direct costs in that month. No positive weight retains shared cost.
- Unmapped/blank owner labels stay unassigned; no invented ownership. Monthly credits are signed. Largest-remainder integer-cent allocation uses lexical names as deterministic tie-breaks.
- Monthly and overall reconciliation, cost component and owner charts, separate positive/credit Sankey views, downloadable showback detail and audit with policy metadata.
- Scope limitation: monthly totals pool selected providers; two-decimal monetary precision matches the existing warehouse. Selected partial months are not extrapolated. Net pools can hide offsetting individual charges and credits.
- The billing dataset is synthetic; outputs are scenario-based showback, not actual customer invoices, real usage allocations, or verified enterprise savings.

Validation:
```
python -m unittest discover -s tests -p test_cost_allocation.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

Check each policy, the monthly reconciliation variance (0.00), retained and unassigned amounts, and CSV exports with the existing warehouse. Do not commit the installer or backup; commit the updated source and tests.
