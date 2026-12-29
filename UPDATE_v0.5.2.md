# FinOpsFlow v0.5.2 — Smart Analytics & Dashboard Controls

This incremental update keeps the original six dashboards, their visual identity,
existing analytical reports, imports and exports. No new page, schema migration,
library dependency, billing file change or model replacement.

## What's new
- **Smart date presets:** all available data, trailing 7/30/90 days, latest
  observed month, quarter and year, and custom dates. Presets use the last
  available billing day for the selected dataset, currency and providers.
  Shorter histories are clipped to their available bounds. The filter panel
  is a popover so it does not push the dashboard down. Spend and cloud-cost
  charts use daily buckets for selections up to 62 days; unit economics has
  an adaptive Auto trend option, with manual intervals retained.
- **Reset billing filters:** reset the selected dataset's currency, providers,
  date range and the resource drill-down to their defaults. Keeps the current
  dataset, appearance, scenario settings and saved action/report state.
- **Comparable KPI changes:** previous immediately adjacent, equal-length
  period; same provider(s), currency, cost basis, drill filters and applicable
  model assumptions. No percentage if daily observation coverage or a positive
  finite baseline is unavailable. Prior dates are displayed in Billing filters.
  Spend/unit-cost changes use coral/teal; count/model changes are neutral.
  Anomaly comparisons additionally require every day evaluated in both windows
  under the same policy, with its own prior-only historical training data.
  Modeled savings, budget utilization and signed credit amounts retain their
  explicit scope/assumption notes instead of incomparable prior percentages.
- **Cleaner sidebar:** removes the Analytics Workspace heading/footer status
  and version label; retains the logo, six links, thought of the day, dark/light
  setting and developer credit.

## Install on the existing v0.5.1 project
Stop Streamlit and place the installer next to app.py. In Windows CMD:
```cmd
python FinOps052.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

The installer refuses unidentified source edits, backs up changed files outside
the repository, and is safe to run again. It does not modify billing data.
Review the changes and test all six dashboards before committing in GitHub
Desktop. A full-year selection may have no earlier comparable billing data;
select a shorter scope, such as Last 30 days, to see a valid comparison.
