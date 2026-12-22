"""Time-aware daily billing anomaly screening, without future observations."""
from numbers import Real
import numpy as np
import pandas as pd
from functools import lru_cache


class MLUnavailableError(RuntimeError):
    """A required ML library could not be loaded in this environment."""


@lru_cache(maxsize=1)
def _load_isolation_forest():
    try:
        from sklearn.ensemble import IsolationForest
    except (ImportError, OSError) as exc:
        # Do not bypass local security policies or substitute a different model.
        return None, f"{type(exc).__name__}: {exc}"
    return IsolationForest, None


def isolation_forest_status():
    estimator, problem = _load_isolation_forest()
    return estimator is not None, problem

METHODS = ("Robust baseline", "Isolation Forest", "Combined (either)")
HISTORY_DAYS = 150
FEATURES = ["robust_score", "relative_delta", "relative_daily_change"]


def build_features(billing):
    """One observation per recorded calendar day. Do not invent missing costs."""
    if not {"day", "cost"}.issubset(billing):
        raise ValueError("Expected daily billing columns day and cost.")
    d = billing[["day","cost"]].copy()
    d["day"] = pd.to_datetime(d.day, errors="raise").dt.normalize()
    d["cost"] = pd.to_numeric(d.cost, errors="raise").astype(float)
    if d.day.isna().any() or d.day.duplicated().any() or not np.isfinite(d.cost).all():
        raise ValueError("Expected one finite billing total per observed day.")
    d = d.sort_values("day").reset_index(drop=True)
    metrics = []
    for i,r in enumerate(d.itertuples(index=False)):
        past = d.iloc[:i]
        recent = past.loc[past.day.ge(r.day-pd.Timedelta(days=28))]
        weekday = past.loc[past.day.ge(r.day-pd.Timedelta(days=56)) &
                           past.day.dt.dayofweek.eq(r.day.dayofweek)]
        if len(weekday) >= 4:
            values, reference = weekday.cost, "Same weekday (56 days)"
        elif len(recent) >= 14:
            values, reference = recent.cost, "Recent 28 calendar days"
        else:
            metrics.append((np.nan,np.nan,np.nan,np.nan,np.nan,len(recent),"Insufficient history"))
            continue
        base = float(values.median())
        mad = float((values-base).abs().median())
        # Practical floor avoids unstable scores on flat or near-zero costs.
        scale = max(1.4826*mad, abs(base)*.05, .01)
        relative_scale = max(abs(base), .01)
        delta = r.cost-base
        change = np.nan
        if i and d.day.iloc[i-1] == r.day-pd.Timedelta(days=1):
            change = (r.cost-d.cost.iloc[i-1])/relative_scale
        metrics.append((base, delta, delta/scale, delta/relative_scale, change, len(values), reference))
    names = ["baseline","delta","robust_score","relative_delta","relative_daily_change",
             "baseline_observations","baseline_method"]
    for j,name in enumerate(names):
        d[name] = [row[j] for row in metrics]
    return d


def walk_forward(features, contamination=.05, *, random_state=42):
    """Fit with past feature rows only; refit at most every 14 calendar days."""
    if not isinstance(contamination, Real) or not np.isfinite(contamination) or not .01 <= contamination <= .15:
        raise ValueError("Isolation Forest sensitivity must be 1–15%.")
    IsolationForest, problem = _load_isolation_forest()
    if IsolationForest is None:
        raise MLUnavailableError("Isolation Forest is unavailable: " + str(problem))
    d = features.copy()
    d["ml_score"] = np.nan
    d["ml_training_rows"] = 0
    d["ml_training_through"] = pd.NaT
    model, fit_date, through, n = None, None, None, 0
    for i,r in enumerate(d.itertuples(index=False)):
        row = d.loc[[i], FEATURES]
        if not np.isfinite(row.to_numpy(dtype=float)).all():
            continue
        if fit_date is None or (r.day-fit_date).days >= 14:
            prior = d.iloc[:i].loc[d.day.iloc[:i].ge(r.day-pd.Timedelta(days=90))]
            valid = np.isfinite(prior[FEATURES].to_numpy(dtype=float)).all(axis=1)
            train = prior.loc[valid]
            model = None
            if len(train) >= 28:
                model = IsolationForest(n_estimators=64, contamination=contamination,
                                        random_state=random_state, n_jobs=1)
                model.fit(train[FEATURES])
                fit_date, through, n = r.day, train.day.max(), len(train)
            else:
                fit_date, through, n = None, None, 0
        if model is not None:
            d.at[i,"ml_score"] = float(model.decision_function(row)[0])
            d.at[i,"ml_training_rows"] = n
            d.at[i,"ml_training_through"] = through
    return d


def detect(billing, method=METHODS[2], threshold=3.5, contamination=.05,
           direction="Increases only", minimum_delta=0.0):
    if method not in METHODS:
        raise ValueError("Unsupported method.")
    if direction not in ("Increases only","Increases and decreases"):
        raise ValueError("Unsupported direction.")
    if not np.isfinite(threshold) or threshold <= 0 or not np.isfinite(minimum_delta) or minimum_delta < 0:
        raise ValueError("Invalid threshold or minimum cost difference.")
    d = build_features(billing)
    if method != METHODS[0]:
        d = walk_forward(d, contamination)
    else:
        d["ml_score"], d["ml_training_rows"], d["ml_training_through"] = np.nan, 0, pd.NaT
    qualifies = d.delta.abs().ge(minimum_delta)
    qualifies &= d.delta.gt(0) if direction == "Increases only" else d.delta.ne(0)
    d["robust_flag"] = d.robust_score.abs().ge(threshold) & qualifies
    d["ml_flag"] = d.ml_score.lt(0) & qualifies
    if method == METHODS[0]:
        d["flag"] = d.robust_flag
        d["evaluated"] = d.robust_score.notna()
    elif method == METHODS[1]:
        d["flag"] = d.ml_flag
        d["evaluated"] = d.ml_score.notna()
    else:
        d["flag"] = d.robust_flag | d.ml_flag
        d["evaluated"] = d.robust_score.notna() | d.ml_score.notna()
    d["direction"] = np.select([d.delta.gt(0), d.delta.lt(0), d.delta.eq(0)],
                               ["Increase","Decrease","No change"],default="Unknown")
    robust_hit = d.robust_flag if method != METHODS[1] else pd.Series(False,index=d.index)
    ml_hit = d.ml_flag if method != METHODS[0] else pd.Series(False,index=d.index)
    d["reason"] = np.select([robust_hit & ml_hit, robust_hit, ml_hit],
                            ["Both methods","Robust threshold","Isolation Forest"],default="")
    d["severity"] = np.select([d.flag & ((robust_hit & ml_hit) | (robust_hit & d.robust_score.abs().ge(6))),
                                d.flag], ["High review priority","Review"], default="")
    d["status"] = np.select([d.flag,~d.evaluated],["Flagged","Insufficient history or features"],default="Not flagged")
    return d


def report(d, currency, scope, basis, method, threshold, contamination, direction, min_delta, start, end, providers):
    out = d.copy()
    metadata = {"currency":currency,"scope":scope,"cost_basis":basis,"detection_method":method,
                "robust_threshold":threshold,"if_contamination":contamination,"direction_policy":direction,
                "minimum_absolute_delta":min_delta,"selection_start":str(start),"selection_end":str(end),
                "providers":", ".join(providers),"data_provenance":"Synthetic development billing"}
    for k,v in metadata.items():
        out[k] = v
    return out
