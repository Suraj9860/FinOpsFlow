# FinOpsFlow v0.4.5 — ML dependency resilience

Windows may block native DLLs used by scikit-learn. FinOpsFlow does not change
Windows security settings, replace DLLs or attempt to bypass App Control.
When Isolation Forest cannot be imported, the Anomaly Detection dashboard
displays a warning and only offers Robust baseline. Normal and combined ML
methods remain unchanged in a working environment. Explicit ML requests
raise an informative error; the engine never silently substitutes a model.

Tests for statistical detection continue to run without scikit-learn.
Four existing ML tests are explicitly marked skipped when their dependency
cannot load, with the dependency error recorded in the skip reason. These
skips are not evidence of successful local ML validation. Two new tests
verify robust-only operation and explicit errors for unavailable ML.

For full local ML validation, ask the device administrator to review the
Windows CodeIntegrity log and approve a trusted Python/scikit-learn environment.
Reboot the application after any authorized environment repair.
