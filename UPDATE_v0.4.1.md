# FinOpsFlow v0.4.1 — Advanced Unit Economics
Updates only the Unit Economics dashboard; existing navigation, premium theme,
other dashboards, CSV and DuckDB database remain unchanged.

## Model and constraints
- Existing deterministic synthetic 2025 telemetry (22% premium user-days,
  42 requests per active user-day). No real customer data is implied.
- Allocate daily effective cost by standard user-days and premium user-days
  multiplied by a configurable relative intensity (1–5; default 2).
- Daily financial allocations use integer cents, half-up rounding for the
  premium amount and a residual standard amount. Signed credits are retained.
- Ratios use summed costs and activity over each observed period. Missing
  billing days are excluded, never silently filled with zeros. Weekly groups
  begin on Mondays; calendar month and week completeness refers to observed
  dates, not proof that every expected resource record was received.
- MoM deltas compare the last two consecutive fully observed months in the
  selection, not necessarily the current calendar month.
- Provider subsets use partial cloud costs with all-business simulated
  telemetry; revenue contribution is disabled for subsets/non-USD.
- Premium revenue per user-day is a hypothetical USD input. Revenue minus
  allocated cloud cost is not customer profitability.
- CSV export carries scenario assumptions, currency and provider scope.

## Test and run
```cmd
python -m unittest discover -s tests -p test_unit_economics.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```
15 new calculation tests; 41 combined with the uploaded v0.4.0 suite.
Full browser/warehouse integration testing is required on the user's laptop.
