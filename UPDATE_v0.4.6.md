# FinOpsFlow v0.4.6 — Monthly cost variance and cost drivers

## What changed
- New **Monthly cost variance & drivers** section on Executive Overview.
- Choose a comparison month, effective/billed cost and group by cloud provider,
  service, region or business unit.
- Compare consecutive, fully selected months only. Check every calendar day for
  each selected provider; reject an incomplete month rather than imputing zero.
- Attribute changes in exact integer cents. Reconcile category cost and record
  counts independently against provider totals; preserve signed credits.
- Waterfall shows the eight largest absolute movements; omitted increases and
  decreases are kept as separate subtotals. Export the full result, including
  period, provider scope, currency, grouping and cost measure.
- Highlight largest upward/downward contributors and investigation suggestions;
  absent categories are explicitly identified. No claimed causal explanation,
  realized savings, or normalized daily comparison.
- Updated repository README for six dashboards and the live project.
- Original CSV, warehouse, forecast, cost allocation, budget monitoring, ML
  fallback and other dashboards are unchanged. No new dependencies.

## Verify after installation

```cmd
python -m unittest discover -s tests -p test_cost_variance.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

Open Executive Overview with the entire 2025 date range selected. Compare
December to November, switch cost basis and grouping, test a single provider,
and export the variance CSV. Select a range with fewer than two full months
and confirm that the app displays a guidance message. Check the other five
dashboard pages. Commit the updated project files but not the temporary installer.
