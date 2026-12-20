# FinOpsFlow v0.4.3 — Time-aware anomaly detection

- Scope: selected portfolio, provider, provider/service or provider/resource, one series at a time.
- Cost basis: effective or billed net daily cost.
- Historical medians: 4+ same-weekday observations in preceding 56 calendar days, otherwise 14+ observed days in preceding 28 calendar days. Median absolute deviation with a practical 5% baseline / one-cent scale floor. Missing days are not zero-filled.
- Isolation Forest: 64 trees, fixed random seed, 1–15% configurable contamination. Features are signed robust deviation, relative baseline difference and relative day-over-day change. Train only on earlier eligible rows from previous 90 calendar days, minimum 28; refit when at least 14 days have elapsed. A nonconsecutive observation has no day-over-day feature, so may only be screened by the robust method.
- Select robust, Isolation Forest or union of both. Choose one-sided increases or both directions and minimum absolute difference. Negative decision scores indicate model outliers, not probabilities. Severity is a review-priority heuristic (both methods flag or robust method flags with absolute score >=6).
- Existing SQL warehouse supplies up to 150 prior calendar days for warmup, when available. Display only the review range; unassessed days reported separately.
- Cost composition drill-down on a chosen flagged day, not causal attribution. CSV exports include policy and training cutoff.
- No external webhook, live provider ingestion or labeled real incident dataset yet. Synthetic billing flags are investigation leads, not validated losses or savings.
- Adds scikit-learn to requirements if not already listed. All other dashboards and original billing data are preserved.

Validation:
```
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p test_anomaly_detection.py
python -m unittest discover -s tests
python -m streamlit run app.py --server.port 8502
```
