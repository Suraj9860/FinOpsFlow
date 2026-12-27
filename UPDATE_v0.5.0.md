# FinOpsFlow v0.5.0 — Enterprise Experience & Cloud Intelligence

## What's new
- Six original dashboard links only. Integrated FinOps Action Center tab on Cost Optimization; previous standalone page archived by installer.
- Original cloud/growth logo, navy gradient, colored navigation, daily rotation of 12 original motivational thoughts, developer credit, version, custom favicon and light/dark presentation themes.
- Executive Overview redesigned with top dataset/date controls, four cards, spend/forecast chart, provider share chart and two insights/recommendations panels. Financial values calculated from selected billing, never the illustrative mockup values. Set a selected-period budget in Executive assumptions; an unset budget shows an em dash. Savings estimate uses explicit hypothetical reduction on up to five largest positive net service groups from the latest fully observed selected month. Anomaly card counts historical upward flags using the robust baseline, not live alerts. Period comparisons require matching observed daily coverage for all selected providers. Full original detailed analysis is below the executive summary.
- Billing Data Hub in Cloud Cost Analysis. CSV/Parquet, manual source schema mapping, normalized/FOCUS-inspired subset aliases, signed cents validation, per-currency row/cost reconciliation summaries, duplicate detection (no silent deletion) and session-only dataset switching. 25 MB / 300k row limit. Imported values use a fresh in-memory query connection; the original warehouse is read-only. No live provider API or full FOCUS compliance. No confidential data on public demo deployment.
- Unit Economics remains available with demo 2025 telemetry only; no real-user efficiency claims on uploaded billing.
- Shared Plotly styling, spreadsheet-safe exports for applicable pages, and source labels. Native Streamlit widget/table styling may differ slightly from the generated mockup. Session action tracking and imports are not durable databases.

## Install on Windows
Stop Streamlit first (Ctrl+C). Save FinOps050.py next to app.py. In CMD:
```cmd
cd /d "C:\Users\suraj\OneDrive\Documents\FinOpsFlow\FinOpsFlow"
python FinOps050.py
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```
Review source files in GitHub Desktop; do not commit FinOps050.py, external backup, caches, imported data, credentials or generated database. Commit and push after local validation.

The installer verifies base file hashes, accepts the uploaded v0.4.8 or prior v0.4.9 installer state, backs up changes outside the repository, preserves the original CSV/database, and will stop rather than overwrite unidentified local edits. Keep the backup until testing is complete.
