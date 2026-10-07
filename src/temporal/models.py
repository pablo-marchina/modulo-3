"""Candidate forecasters and the sanitization/fallback protocol (plan §5, §6).

Local models come from `statsforecast` (AutoETS/AutoARIMA default configuration, `season_length=1`
because 12 months is fewer than two seasonal cycles). The benchmark is the stratified pooled rate
computed on the training window. Every forecast passes through the same sanitization and, on a
failure or ineligibility, falls back to the benchmark.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .protocol import Protocol

# Model names, in the main-round order of plan §5.2.
BENCHMARK = "stratified_rate"
NAIVE = "naive"
SEASONAL_NAIVE = "seasonal_naive"
AUTOETS = "autoets"
AUTOARIMA = "autoarima"
CROSTON_TSB = "croston_tsb"
SIMPLE_AVERAGE = "average_benchmark_autoets"
MAIN_ROUND = (BENCHMARK, NAIVE, AUTOETS, AUTOARIMA, SIMPLE_AVERAGE)
CONDITIONAL = (SEASONAL_NAIVE, CROSTON_TSB)

STATUS_OK = "ok"
STATUS_FALLBACK = "fallback"
STATUS_INELIGIBLE = "ineligible"


@dataclass(frozen=True)
class ModelForecast:
    name: str
    values: pd.Series  # one forecast per series, indexed like the rate matrix' index
    status: pd.Series  # "ok" | "fallback" | "ineligible" per series


def _make_local(name: str, season_length: int):
    from statsforecast.models import AutoARIMA, AutoETS, Naive, SeasonalNaive, TSB, CrostonClassic

    if name == AUTOETS:
        return AutoETS(season_length=season_length)
    if name == AUTOARIMA:
        return AutoARIMA(season_length=season_length)
    if name == NAIVE:
        return Naive()
    if name == SEASONAL_NAIVE:
        return SeasonalNaive(season_length=season_length)
    if name == CROSTON_TSB:
        return TSB(alpha_d=0.1, alpha_p=0.1)
    if name == "croston_classic":
        return CrostonClassic()
    raise KeyError(name)


def benchmark_forecast(train_rates: pd.DataFrame, train_exposure: pd.DataFrame) -> pd.Series:
    """Exposure-weighted pooled rate over the training window, per series.

    `sum(exposure * rate) / sum(exposure)` equals the benchmark's pooled rate `sum(claims)/sum(exposure)`
    in rate units, computed month by month within the training window.
    """
    rates = train_rates.to_numpy(dtype=float)
    exposure = train_exposure.reindex_like(train_rates).to_numpy(dtype=float)
    weights = np.where(np.isfinite(exposure) & (exposure > 0), exposure, 0.0)
    numer = np.nansum(weights * rates, axis=1)
    denom = weights.sum(axis=1)
    values = np.divide(numer, denom, out=np.full(len(rates), np.nan), where=denom > 0)
    # A series with no exposure in the window falls back to the unweighted mean of its rates.
    fallback = np.nanmean(rates, axis=1)
    values = np.where(np.isfinite(values), values, fallback)
    values = np.where(np.isfinite(values), values, 0.0)
    return pd.Series(values, index=train_rates.index, name=BENCHMARK)


def _sanitize(value: float, history_max: float, cap: float | None, non_negative: bool = True) -> float:
    """Clip/validate a single forecast; NaN/inf are invalid, and a value above the cap is invalid."""
    if not np.isfinite(value):
        return np.nan
    if non_negative:
        value = max(value, 0.0)
    if cap is not None and np.isfinite(history_max) and history_max > 0 and value > cap * history_max:
        return np.nan
    return value


def local_forecast(
    name: str,
    train_rates: pd.DataFrame,
    history_max: pd.Series,
    protocol: Protocol,
    min_observations: int | None,
) -> ModelForecast:
    """Fit `name` per series on the training window and forecast one step; sanitize, no fallback yet."""
    model = _make_local(name, protocol.season_length)
    effective_min = min_observations if min_observations is not None else 1
    values = []
    statuses = []
    for series in train_rates.index:
        history = train_rates.loc[series].to_numpy(dtype=float)
        history = history[np.isfinite(history)]
        if len(history) < effective_min:
            values.append(np.nan)
            statuses.append(STATUS_INELIGIBLE)
            continue
        try:
            raw = model.fit(history).predict(h=protocol.horizon)["mean"]
            forecast = float(np.asarray(raw, dtype=float).reshape(-1)[0])
            clean = _sanitize(forecast, float(history_max.loc[series]), protocol.sanity_cap_k)
        except Exception:  # noqa: BLE001 - a fitting failure is a fallback, not a crash
            clean = np.nan
        if np.isfinite(clean):
            values.append(clean)
            statuses.append(STATUS_OK)
        else:
            values.append(np.nan)
            statuses.append(STATUS_FALLBACK)
        # a fresh model per series: AutoETS/AutoARIMA keep fitted state
        model = _make_local(name, protocol.season_length)
    return ModelForecast(name, pd.Series(values, index=train_rates.index), pd.Series(statuses, index=train_rates.index))


def forecast_all(
    train_rates: pd.DataFrame,
    train_exposure: pd.DataFrame,
    protocol: Protocol,
    models=None,
) -> dict[str, ModelForecast]:
    """Every requested model, with failure/ineligibility falling back to the benchmark.

    Returns a dict name -> ModelForecast. The benchmark is always computed; the simple average is
    `(benchmark + autoets) / 2` where both are finite, else the benchmark.
    """
    models = tuple(models) if models is not None else MAIN_ROUND
    history_max = train_rates.max(axis=1, skipna=True)
    benchmark = ModelForecast(
        BENCHMARK,
        benchmark_forecast(train_rates, train_exposure),
        pd.Series([STATUS_OK] * len(train_rates), index=train_rates.index),
    )
    out: dict[str, ModelForecast] = {}
    for name in models:
        if name == BENCHMARK:
            out[name] = benchmark
            continue
        if name in (SEASONAL_NAIVE, CROSTON_TSB, SIMPLE_AVERAGE):
            # Conditional models (enough seasonal cycles / intermittency, both `[FILL IN]`) and the
            # simple average are handled outside the per-series local loop.
            continue
        local = local_forecast(name, train_rates, history_max, protocol, protocol.min_observations)
        # fallback: any non-ok series gets the benchmark forecast
        values = local.values.where(local.status == STATUS_OK, benchmark.values)
        out[name] = ModelForecast(name, values, local.status)
    if SIMPLE_AVERAGE in models:
        autoets = out.get(AUTOETS)
        values = benchmark.values.copy()
        if autoets is not None:
            both = np.isfinite(benchmark.values) & np.isfinite(autoets.values)
            values = pd.Series(
                np.where(both, (benchmark.values + autoets.values) / 2.0, benchmark.values),
                index=benchmark.values.index,
            )
        out[SIMPLE_AVERAGE] = ModelForecast(
            SIMPLE_AVERAGE, values, pd.Series([STATUS_OK] * len(values), index=values.index)
        )
    return out


def _selfcheck() -> None:
    index = pd.Index([("AC", "breast_imaging", "40-49", "Feminino"), ("RO", "biopsy_diagnostic", "70+", "Masculino")])
    months = [f"2025{m:02d}" for m in range(1, 9)]
    rates = pd.DataFrame(
        [[10, 11, 12, 11, 13, 12, 14, 13], [0, 0, 0, 0, 0, 0, 0, 0]], index=index, columns=months, dtype=float
    )
    exposure = pd.DataFrame([[100] * 8, [50] * 8], index=index, columns=months, dtype=float)
    proto = Protocol()
    forecasts = forecast_all(rates, exposure, proto)
    for name in MAIN_ROUND:
        assert name in forecasts, name
        assert forecasts[name].values.notna().all(), name
    # benchmark equals the exposure-weighted pooled rate (here all weights equal -> plain mean)
    assert abs(forecasts[BENCHMARK].values.iloc[0] - 12.0) < 1e-9, forecasts[BENCHMARK].values.iloc[0]
    assert abs(forecasts[BENCHMARK].values.iloc[1] - 0.0) < 1e-9
    # the all-zero series is forecast 0 by the benchmark; local models fall back to it
    assert abs(forecasts[NAIVE].values.iloc[1] - 0.0) < 1e-9
    # simple average lies between benchmark and autoets
    avg = forecasts[SIMPLE_AVERAGE].values.iloc[0]
    assert min(forecasts[BENCHMARK].values.iloc[0], forecasts[AUTOETS].values.iloc[0]) - 1e-9 <= avg
    assert avg <= max(forecasts[BENCHMARK].values.iloc[0], forecasts[AUTOETS].values.iloc[0]) + 1e-9
    # sanitization: NaN is invalid, negative is clipped, cap rejects an absurd value
    assert np.isnan(_sanitize(np.nan, 10.0, 5.0))
    assert _sanitize(-3.0, 10.0, 5.0) == 0.0
    assert np.isnan(_sanitize(100.0, 10.0, 5.0))
    assert _sanitize(100.0, 10.0, None) == 100.0
    print("models self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
