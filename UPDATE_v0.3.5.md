# v0.3.5 - Resource drill-down
Apply over v0.3.4. Review app.py before replacing if team navigation changed.
Run python -m unittest discover -s tests -p test_drilldown.py, then python -m streamlit run app.py.
Cloud Cost Analysis adds cascading service, region, business unit and resource filters, a resource-group summary and export, and positive net cost concentration. Existing charts use the narrowed context. No warehouse rebuild needed. Synthetic data; no verified savings claims.
