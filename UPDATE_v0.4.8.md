# FinOpsFlow v0.4.8 — Business insights and standardized reporting

All six pages now have a Business insights & recommended actions section.
Findings use the displayed results and active settings on each page. Each
finding includes interpretation, recommended action and business impact.

- Executive Overview: financial exposure, provider/service concentration and
  observed monthly peak; no claim of complete-month growth from partial buckets.
- Cloud Cost Analysis: honors drill-down filters and selected cost measure;
  positive-group concentration, resource priorities and signed negative groups.
- Unit Economics: simulated unit costs, activity and scope limitations,
  modeled month comparison and illustrative contribution only when enabled.
- Cost Allocation: modeled showback, highest-cost owner, nonzero retained and
  unassigned monthly balances, and exact reconciliation.
- Anomaly Detection: actual screening coverage, flagged differences and largest
  flagged deviation under the selected policy, with safe no-flag guidance.
- Cost Optimization: cost-based review and the current selected monthly savings
  scenario, including rates, one-time implementation cost and payback.

All findings identify synthetic data and scenario assumptions; recommendations
are investigations, not verified causes, cost savings or production changes.
Existing dashboards and analytical exports remain intact.

## Report downloads

Current dashboard insights CSV and a combined visited-dashboard CSV use the same
schema. Combined reporting contains the last successful insight report from
each visited dashboard in the current session and warehouse revision. It does
not recompute unvisited pages and may include different filters. Each row
records scope and UTC generation time so reviewers can interpret it correctly.

## Verify

```cmd
python -m unittest discover -s tests -p test_business_insights.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

Open all six dashboards and scroll to Business insights & recommended actions.
Change provider/date filters, drill-downs, allocation method, anomaly detection
policy and optimization assumptions; verify the displayed insights and export
metadata change accordingly. After visiting six valid pages, download the
combined 6/6 report. Original CSV and database are unchanged.
