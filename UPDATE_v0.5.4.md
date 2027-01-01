# FinOpsFlow v0.5.4 — Interactive Analytics & Performance

## What's new

### Executive Overview: provider comparison
- Select **Provider comparison** in the existing Spend / Forecast view.
- Compare up to eight selected providers using billed or net effective cost.
- Daily, monthly or yearly trend buckets adapt to the selected billing period.
  Gaps are not zero cost. Hover details show observed-day coverage and charge rows;
  the summary table shows total billed/effective costs and coverage.
- Export the underlying observed buckets as CSV. The management report includes
  the comparison assumptions and provider totals when this view is selected.
  Portfolio cards and the effective-cost distribution remain in the global scope.

### Cloud Cost Analysis: Interactive Cost Explorer
- Explore providers, services, regions, departments, resources or charge categories.
- Rank signed net amounts by highest cost, absolute net cost or lowest cost.
- Click a displayed bar or choose a displayed category from the menu; a menu
  selection overrides chart selection. Category investigation shows signed cost,
  billing rows, a provider/service or provider/region breakdown and recommended
  checks. Export the full category ranking or selected category detail.
- The explorer uses the current global billing and resource drill-down filters.
  It is a supplementary investigation and does not change the management report
  scope. High spend or negative cost alone is not confirmed waste or savings.

### Shared presentation and performance
- Theme-consistent filters, tab styling, focus outlines, tables and chart tooltips.
- Only the active explorer category is queried and rendered (default Cloud Cost
  Analysis builds five rather than nine chart elements).
- Explorer interactions rerun just that fragment; selected report/explorer exports
  download without forcing a full dashboard rerun.
- Bounded synthetic query cache; no shared cache for imported billing. No new
  dependencies, database migration or changes to the original billing dataset.

## Existing six dashboards (unchanged navigation)

1. Executive Overview
2. Cloud Cost Analysis
3. Unit Economics
4. Cost Allocation
5. Anomaly Detection
6. Cost Optimization

The existing premium theme, company logo, sidebar thought, user billing imports,
data quality monitoring and v0.5.3 scope-checked management reporting remain.

## Installation (from v0.5.3, Windows CMD)

Place the update installer in the repository root:

```cmd
python FinOps054.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```

The installer checks the approved navigation and file versions, backs up modified
files outside the repository, and refuses unidentified local changes. It does
not modify your data or dependency versions. It can be rerun safely.

## Verification

- Verify six sidebar dashboards and four cover KPI cards on each.
- Compare AWS, Azure and GCP in Executive Overview; change the cost basis and
  compare a subset without changing the global portfolio KPIs.
- Change explorer dimension and ranking, inspect a category by clicking the
  chart or using the category menu and export the details.
- Apply a narrower resource filter; confirm that the full management report
  still excludes narrowly scoped dashboard snapshots.
- Visit all six dashboards with matching filters; consolidated reporting
  should reach 6/6 for the complete demo dataset.

Suggested commit: `feat: v0.5.4 - Interactive analytics and dashboard performance`
