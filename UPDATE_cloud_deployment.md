# FinOpsFlow cloud deployment initialization (v0.4.4)

The app now builds database/finopsflow.duckdb from the existing synthetic billing source on first startup when the database does not exist. A non-empty local warehouse is preserved. The process uses the existing src/build_warehouse.py with the repository as its working directory and validates the newly built billing table. Startup failures give a cloud-friendly message; detailed output is available in the runtime logs.

Deploy the feature/executive-cloud-cost branch with app.py as the entry point. Ensure data/FinOpsFlow_Billing.csv, src/build_warehouse.py and requirements.txt are tracked in the deployed branch. Do not publish private billing data; this project uses synthetic development records. There is no need to track the generated DuckDB database merely to deploy.

Run python -m unittest discover -s tests before committing. Verify all six dashboards in the cloud after pushing.
