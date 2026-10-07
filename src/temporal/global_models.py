"""Global count models for the temporal extension follow-up (fork A).

The local per-series AutoETS lost because the data is sparse **counts** and one year cannot estimate
seasonality (a future month of the same year never appears in its own training window). This module
changes the family to a single **global** model that pools across series (like the benchmark) *and*
learns the month effect from **previous years**, so it adds the temporal structure the official
model ignores.

Models, all forecasting the target month for every series:
- `benchmark`: exposure-weighted pooled rate of the training window (the official level).
- `seasonal_factor`: benchmark x a global per-service seasonal index estimated on all training months.
- `poisson_glm`: Poisson GLM on counts, log-exposure offset, service x month interactions plus
  state/age/sex effects.
- `seasonal_naive`: the same month one year earlier (needs a previous cycle in the training window).

All of these need at least two years to beat the benchmark: with one year the month effect for a
future month is unknown and every model falls back to the benchmark level.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .metrics import pooled_wmae, win_rate
from .panel import build_series_panel
from .protocol import (
    CLAIM_COUNT_COLUMN,
    EXPOSURE_COLUMN,
    MONTH_COLUMN,
    RATE_SCALE,
    SERIES_KEYS,
    TARGET_COLUMN,
    Protocol,
)
from .splits import build_windows

BENCHMARK = "benchmark"
SEASONAL_FACTOR = "seasonal_factor"
POISSON_GLM = "poisson_glm"
SEASONAL_NAIVE = "seasonal_naive"
GLOBAL_MODELS = (BENCHMARK, SEASONAL_FACTOR, POISSON_GLM)

STATE_COLUMN = "SG_UF_BENEFICIARIO"
SERVICE_COLUMN = "category"
AGE_COLUMN = "age_bucket"
SEX_COLUMN = "SEXO"
RATE_COLUMN = "rate_per_1000"
CALENDAR_MONTH = "calendar_month"


def series_long(panel, series_keys=SERIES_KEYS) -> pd.DataFrame:
    """Series-month long frame with exposure, counts and the pooled rate, plus the calendar month."""
    frame = build_series_panel(panel, series_keys).rename(columns={TARGET_COLUMN: RATE_COLUMN})
    frame[CALENDAR_MONTH] = frame[MONTH_COLUMN].astype(str).str[-2:]
    return frame


def _series_index(frame) -> pd.MultiIndex:
    return pd.MultiIndex.from_frame(frame[list(SERIES_KEYS)])


def benchmark_series_rate(train: pd.DataFrame) -> pd.Series:
    """Exposure-weighted pooled rate per series over the training window."""
    grouped = train.groupby(list(SERIES_KEYS), observed=True)
    claims = grouped[CLAIM_COUNT_COLUMN].sum()
    exposure = grouped[EXPOSURE_COLUMN].sum()
    rate = (claims / exposure.where(exposure > 0) * RATE_SCALE).fillna(0.0)
    rate.name = BENCHMARK
    return rate


def seasonal_index(train: pd.DataFrame) -> pd.Series:
    """Global seasonal index per (service, calendar month), pooled across states.

    `rate(month) / mean rate of the service`, where the rate is pooled over series and over all years
    present in the training window. Borrows strength instead of estimating a noisy index per series.
    """
    by = train.groupby([SERVICE_COLUMN, CALENDAR_MONTH], observed=True).agg(
        **{"_c": (CLAIM_COUNT_COLUMN, "sum"), "_e": (EXPOSURE_COLUMN, "sum")}
    )
    rate = by["_c"] / by["_e"].where(by["_e"] > 0) * RATE_SCALE
    mean_by_service = rate.groupby(level=SERVICE_COLUMN, observed=True).mean()
    index = rate / mean_by_service
    index.name = "seasonal_index"
    return index


def _service_of(index_series) -> pd.Index:
    return pd.Index([key[1] for key in index_series], name=SERVICE_COLUMN)


def forecast_benchmark(train, target_month, index_series) -> pd.Series:
    return benchmark_series_rate(train).reindex(index_series, fill_value=0.0)


def forecast_seasonal_factor(train, target_month, index_series) -> pd.Series:
    """Benchmark x the target month's seasonal index; months with no history fall back to 1.0."""
    base = benchmark_series_rate(train).reindex(index_series).fillna(0.0)
    target_calendar = str(target_month)[-2:]
    index = seasonal_index(train)
    factor = pd.Series(
        [index.get((svc, target_calendar), 1.0) for svc in _service_of(index_series)],
        index=index_series,
    )
    return (base * factor).fillna(0.0)


def forecast_seasonal_naive(panel, train, target_month, index_series):
    """The same calendar month one year earlier, per series; NaN where no previous year exists."""
    previous = f"{int(str(target_month)[:4]) - 1}{str(target_month)[4:]}"
    history = series_long(panel)
    prior = history[history[MONTH_COLUMN] == previous].set_index(list(SERIES_KEYS))[RATE_COLUMN]
    return prior.reindex(index_series)


def forecast_poisson_glm(train, target_month, index_series) -> pd.Series:
    """Poisson GLM on counts with a log-exposure offset, service x month plus state/age/sex.

    A month with no occurrence in the training window has no coefficient, so the model cannot
    extrapolate; it falls back to the benchmark level there (which is exactly the one-year case).
    """
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    base = benchmark_series_rate(train).reindex(index_series).fillna(0.0)
    frame = train.copy()
    frame["_log_exposure"] = np.log(frame[EXPOSURE_COLUMN].clip(lower=1e-9))
    target_calendar = str(target_month)[-2:]
    if target_calendar not in set(frame[CALENDAR_MONTH]):
        return base
    formula = (
        f"{CLAIM_COUNT_COLUMN} ~ C({SERVICE_COLUMN}) * C({CALENDAR_MONTH}) "
        f"+ C({STATE_COLUMN}) + C({AGE_COLUMN}) + C({SEX_COLUMN})"
    )
    try:
        model = smf.glm(formula, data=frame, family=sm.families.Poisson(), offset=frame["_log_exposure"]).fit()
    except Exception:  # noqa: BLE001
        return base
    # one covariate template per series (last training row), with the calendar month set to target
    last = frame.sort_values(MONTH_COLUMN).groupby(list(SERIES_KEYS), observed=True).tail(1).copy()
    last[CALENDAR_MONTH] = target_calendar
    last["_log_exposure"] = frame.groupby(list(SERIES_KEYS), observed=True)["_log_exposure"].last().reindex(_series_index(last)).to_numpy()
    try:
        mu = model.predict(last, offset=last["_log_exposure"])
    except Exception:  # noqa: BLE001
        return base
    exposure = np.exp(last["_log_exposure"].to_numpy())
    rate = pd.Series(mu.to_numpy() / np.clip(exposure, 1e-9, None) * RATE_SCALE, index=_series_index(last))
    rate = rate.reindex(index_series)
    return rate.where(rate.notna() & np.isfinite(rate), base).clip(lower=0.0)


def poisson_deviance(actual_count, pred_count) -> float:
    """Mean Poisson deviance on counts; the right loss for sparse event data."""
    y = np.clip(np.asarray(actual_count, dtype=float), 0.0, None)
    mu = np.clip(np.asarray(pred_count, dtype=float), 1e-9, None)
    with np.errstate(divide="ignore", invalid="ignore"):
        term = np.where(y > 0, y * np.log(y / mu), 0.0) - (y - mu)
    return float(np.mean(2.0 * term))


def evaluate_validation(panel, protocol: Protocol) -> pd.DataFrame:
    """Score the global models over the validation windows of the protocol."""
    long = series_long(panel)
    windows = [w for w in build_windows(protocol) if w.partition == "validation"]
    rows = []
    for window in windows:
        target_month = window.target_months[0]
        train = long[long[MONTH_COLUMN].isin(window.train_months)]
        target = long[long[MONTH_COLUMN] == target_month]
        index_series = _series_index(target)
        actual_rate = pd.Series(target[RATE_COLUMN].to_numpy(), index=index_series)
        actual_count = pd.Series(target[CLAIM_COUNT_COLUMN].to_numpy(), index=index_series)
        origin_exposure = (
            long[long[MONTH_COLUMN] == window.origin_month]
            .set_index(list(SERIES_KEYS))[EXPOSURE_COLUMN]
            .reindex(index_series)
            .fillna(0.0)
        )
        forecasts = {
            BENCHMARK: forecast_benchmark(train, target_month, index_series),
            SEASONAL_FACTOR: forecast_seasonal_factor(train, target_month, index_series),
            POISSON_GLM: forecast_poisson_glm(train, target_month, index_series),
        }
        naive = forecast_seasonal_naive(panel, train, target_month, index_series)
        if naive.notna().any():
            forecasts[SEASONAL_NAIVE] = naive
        base = forecasts[BENCHMARK]
        base_wmae = pooled_wmae(actual_rate, base, origin_exposure)
        base_dev = poisson_deviance(actual_count, base * origin_exposure / RATE_SCALE)
        for name, forecast in forecasts.items():
            forecast = forecast.reindex(index_series).fillna(0.0)
            wmae = pooled_wmae(actual_rate, forecast, origin_exposure)
            rows.append(
                {
                    "model": name,
                    "partition": "validation",
                    "origin_month": window.origin_month,
                    "target_month": target_month,
                    "wmae": wmae,
                    "wmae_base": base_wmae,
                    "relative_improvement": (base_wmae - wmae) / base_wmae if base_wmae else np.nan,
                    "poisson_deviance": poisson_deviance(actual_count, forecast * origin_exposure / RATE_SCALE),
                    "poisson_deviance_base": base_dev,
                    "delta_poisson_deviance": base_dev - poisson_deviance(actual_count, forecast * origin_exposure / RATE_SCALE),
                    "win_rate_weighted": win_rate(actual_rate, forecast, base, weight=origin_exposure)["weighted"],
                }
            )
    return pd.DataFrame(rows)


def _panel_two_years():
    rows = []
    for state in ("AC", "RO"):
        for year in (2024, 2025):
            for month in range(1, 13):
                reference = f"{year}{month:02d}"
                exposure = 1000 + (50 if state == "RO" else 0)
                seasonal = 2.0 if month in (11, 12) else 1.0
                claims = int(round(exposure / 1000 * 10 * seasonal))
                rows.append(
                    {
                        MONTH_COLUMN: reference,
                        STATE_COLUMN: state,
                        SERVICE_COLUMN: "breast_imaging",
                        AGE_COLUMN: "40-49",
                        SEX_COLUMN: "Feminino",
                        EXPOSURE_COLUMN: exposure,
                        CLAIM_COUNT_COLUMN: claims,
                    }
                )
    return pd.DataFrame(rows)


def _selfcheck() -> None:
    panel = _panel_two_years()
    long = series_long(panel)
    idx = pd.MultiIndex.from_product([["AC", "RO"], ["breast_imaging"], ["40-49"], ["Feminino"]])
    train = long[long[MONTH_COLUMN] <= "202510"]
    bench = forecast_benchmark(train, "202511", idx)
    seasonal = forecast_seasonal_factor(train, "202511", idx)
    glm = forecast_poisson_glm(train, "202511", idx)
    naive = forecast_seasonal_naive(panel, train, "202511", idx)
    assert (bench > 0).all()
    # 202511 has a 2024-11 counterpart in training, so the seasonal index lifts the peak months
    assert (seasonal >= bench - 1e-9).all(), (seasonal, bench)
    index = seasonal_index(train)
    assert index.get(("breast_imaging", "11")) > 1.5, index.get(("breast_imaging", "11"))
    assert glm.notna().all() and (glm >= 0).all()
    assert naive.notna().all()
    # one-year panel: the target month is unseen, so the seasonal model falls back to the benchmark
    one_year = long[long[MONTH_COLUMN].str[:4] == "2025"]
    train1 = one_year[one_year[MONTH_COLUMN] <= "202508"]
    assert np.allclose(
        forecast_seasonal_factor(train1, "202511", idx).to_numpy(),
        forecast_benchmark(train1, "202511", idx).to_numpy(),
    )
    assert poisson_deviance([10, 10], [10, 10]) < 1e-9
    assert poisson_deviance([10], [5]) > 0
    print("global_models self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
