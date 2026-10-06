#!/usr/bin/env python3
"""Seasonally-adjusted level-ETS -- V6 and V7 (Addendum 03/04).

V6: deseasonalize each series' training rates with a pooled month factor (per service, ratio to the
year mean over prior years), fit a level-only ETS, then reseasonalize for the target month. This
fixes the gap where a plain level estimator tracks the autumn level and misses the December drop.

V7: the same, but the factor is shrunk toward 1 by ``lam`` (``factor' = 1 + lam*(factor - 1)``), i.e.
it uses the prior years more conservatively. ``lam`` is derived on discovery in `factor_reliability.py`
(0.5). With ``lam = 1`` this is exactly V6.

The audit also refuted these alternatives on discovery (kept here so we do not retry them): a
reliability guard / service eligibility (restricting services loses), a median level (loses) and a
blend with the benchmark (loses).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal.exploratory import ses_forecast  # noqa: E402
from temporal.hybrids import _long, corrected_seasonal_factor  # noqa: E402
from temporal.models import benchmark_forecast  # noqa: E402
from temporal.panel import build_series_panel, series_matrix  # noqa: E402

ALPHA = 0.3  # V6/V7 frozen
LAMBDA = 0.5  # V7 shrinkage, derived on discovery


def shrunk_factor(factor: pd.Series, lam: float) -> pd.Series:
    """`1 + lam*(factor - 1)`: lam=1 is V6 (no shrinkage); lam=0 removes the seasonal effect."""
    return 1.0 + lam * (factor - 1.0)


def forecast(train_rates, train_exposure, long_train, index, target, alpha=ALPHA, lam=1.0):
    """V6 (lam=1) / V7 (lam<1) forecast for one target month, aligned to `index`."""
    factor = corrected_seasonal_factor(long_train)
    service_of = [key[1] for key in index]
    des = train_rates.copy()
    for month in train_rates.columns:
        fm = pd.Series([factor.get((s, month[-2:]), 1.0) for s in service_of], index=train_rates.index)
        des[month] = des[month] / fm
    level = ses_forecast(des, alpha)
    tf = shrunk_factor(
        pd.Series([factor.get((s, target[-2:]), 1.0) for s in service_of], index=train_rates.index),
        lam,
    )
    return (level * tf).reindex(index)


def evaluate(panel, protocol, eval_years, alpha=ALPHA, lam=1.0, min_history=12):
    """Expanding-origin evaluation on `eval_years`; returns the per-series/month rows."""
    long = _long(panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, "rate_per_1000")
    exposure = series_matrix(series, "QT_BENEFICIARIO_ATIVO")
    months = sorted(rates.columns)
    frames = []
    for target in months:
        if target[:4] not in eval_years:
            continue
        train = [m for m in months if m < target]
        if len(train) < min_history:
            continue
        tr = rates[train]
        te = exposure.reindex_like(rates)[train]
        actual = rates[target]
        weight = exposure[train[-1]].astype(float)
        base = benchmark_forecast(tr, te).reindex(actual.index).fillna(0.0)
        cand = forecast(tr, te, long[long["ym"].isin(train)], actual.index, target, alpha, lam)
        index = actual.index
        frames.append(
            pd.DataFrame(
                {
                    "series": ["|".join(map(str, k)) for k in index],
                    "weight": weight.reindex(index).fillna(0.0).to_numpy(),
                    "actual": actual.to_numpy(dtype=float),
                    "base": base.to_numpy(dtype=float),
                    "cand": cand.reindex(index).fillna(0.0).to_numpy(dtype=float),
                    "service": [k[1] for k in index],
                    "calendar": target[-2:],
                    "window": target,
                }
            )
        )
    data = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    data["err_base"] = (data["actual"] - data["base"]).abs()
    data["err_cand"] = (data["actual"] - data["cand"]).abs()
    return data


def _selfcheck() -> None:
    rows = []
    for year in (2019, 2020):
        for m in range(1, 13):
            rate = 10.0 * (0.7 if m == 12 else 1.0)
            rows.append({"reference_month": f"{year}{m:02d}", "SG_UF_BENEFICIARIO": "AC",
                         "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino",
                         "QT_BENEFICIARIO_ATIVO": 1000.0, "claim_count": rate})
    panel = pd.DataFrame(rows)
    long = _long(panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, "rate_per_1000")
    exposure = series_matrix(series, "QT_BENEFICIARIO_ATIVO")
    train = [m for m in rates.columns if m < "202012"]
    tr = rates[train]
    te = exposure.reindex_like(rates)[train]
    idx = rates["202012"].index
    v6 = forecast(tr, te, long[long["ym"].isin(train)], idx, "202012", lam=1.0)
    v7 = forecast(tr, te, long[long["ym"].isin(train)], idx, "202012", lam=0.5)
    assert np.isfinite(v6).all() and np.isfinite(v7).all()
    # shrinkage pulls the December factor toward 1, so V7 predicts higher than V6 in a low December
    assert float(v7.iloc[0]) >= float(v6.iloc[0])
    f = corrected_seasonal_factor(long[long["ym"].isin(train)])
    assert abs(float(shrunk_factor(pd.Series([f.get(("breast_imaging", "12"))]), 1.0).iloc[0])
               - f.get(("breast_imaging", "12"))) < 1e-12
    print("seasonal_ets self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
