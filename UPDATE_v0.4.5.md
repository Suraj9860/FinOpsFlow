# FinOpsFlow v0.4.5 — Budget planning and cloud-cost forecasting

Adds a planning section at the bottom of Executive Overview without changing the other five dashboards, original CSV, database source or cloud bootstrap.

- Uses the selected billing currency, provider scope, dates and billed/effective cost basis.
- Aggregates observed daily net cost using the existing DuckDB query layer. Only calendar months with every day observed qualify; this is a coverage check, not invoice completeness verification. Uses the latest consecutive complete months.
- Compare a trailing three-month mean with a six-month least-squares linear trend. Choose one to six forecast months and a hypothetical ±50% scenario change.
- Forecast periods begin after the last complete month. A partial selected month can overlap a forecast period but is not used to fit the model.
- Compare with a user-entered positive monthly budget, see monthly and aggregate variances, and export the scenario with currency, cost basis, provider scope and assumptions.
- Historical rolling one-step-ahead MAE is computed without using future observations. It is not a probability, confidence bound or guarantee. Net credits remain signed. Negative predictions should be reviewed before planning.
- All source billing is synthetic. Budgets are user scenarios, not approved company budgets or savings. No live cloud APIs are added.

Run:
```cmd
python -m unittest discover -s tests -p test_budget_forecast.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

Verify Executive Overview: choose the full 2025 range, set an example monthly budget, compare both models, change the adjustment, and export. Test a short date range and confirm that insufficient history is handled. Push the changed application source and test files on the existing deployment branch. Do not commit the installer or its backup. No new dependencies are required.
