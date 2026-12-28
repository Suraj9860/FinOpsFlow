# FinOpsFlow v0.5.1 — Unified Dashboard Experience

The original six dashboards now use the Executive Overview visual system: four color-coded KPI cards, a paired chart row, key business insights and top recommendations. The global branded navigation, date/currency/provider filters, dark/light appearance and daily motivational thought remain unchanged.

- Cloud Cost Analysis: net selected cost, charge count, resource group count, positive-net top-five concentration; monthly trend and signed provider distribution. Billing Data Hub and drill-down remain available below the overview.
- Unit Economics: four simulated unit-cost ratios, segment trends and API efficiency. Existing simulation controls, reconciliation, reports and export functions remain. Imported billing still requires operational telemetry.
- Cost Allocation: net cloud cost, shared pool, distributed shared cost and unassigned cost. Monthly allocation and owner mix; signed net credits are not discarded.
- Anomaly Detection: flagged days, eligible coverage and upward/downward difference; historical cost plot and flagged review-priority mix. Zero flags does not establish absence of billing errors. Existing historical screens and review queue remain.
- Cost Optimization: net effective cost, modeled monthly reduction from the actual monthly planner controls, positive charges and signed credit category cost. Ranked positive-net service spend and provider mix. Existing scenario assumptions and exports, detailed priorities, and Action Center tab remain.

The charts use positive-only donut distributions when valid and signed bars otherwise. All cover metrics reference the current scope/controls and no sample values are hardcoded. No new dashboard, model dependency, database schema change or data migration. The original Executive Overview remains intact other than shared card overflow improvements.

## Install
Stop Streamlit, copy FinOps051.py beside app.py in the existing v0.5.0 repository, then run in Windows CMD:
```cmd
python FinOps051.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```
The installer checks v0.5.0 source hashes, backs up modified files outside the repo, and refuses to overwrite unrecognized local source edits. Keep the original billing CSV/database intact. Review the changes in GitHub Desktop before committing/pushing.
