"""Metrics for the temporal study (plan §7).

Primary: WMAE, the pooled ratio `sum(w_i |y_i - yhat_i|) / sum(w_i)`, with `w_i` the series exposure
known at the origin. Complements: unweighted mean absolute error, relative improvement, MASE,
RelMAE, win rate (weighted and unweighted, ties = 0.5), and gain concentration.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _arrays(*series) -> tuple[np.ndarray, ...]:
    return tuple(np.asarray(s, dtype=float) for s in series)


def pooled_wmae(actual, forecast, weight) -> float:
    y, f, w = _arrays(actual, forecast, weight)
    mask = np.isfinite(y) & np.isfinite(f) & np.isfinite(w)
    if not mask.any() or w[mask].sum() == 0:
        return float("nan")
    return float(np.sum(w[mask] * np.abs(y[mask] - f[mask])) / np.sum(w[mask]))


def mean_absolute_error(actual, forecast) -> float:
    y, f = _arrays(actual, forecast)
    mask = np.isfinite(y) & np.isfinite(f)
    return float(np.mean(np.abs(y[mask] - f[mask]))) if mask.any() else float("nan")


def relative_improvement(wmae_base: float, wmae_model: float) -> float:
    if not np.isfinite(wmae_base) or wmae_base == 0:
        return float("nan")
    return (wmae_base - wmae_model) / wmae_base


def mase(actual, forecast, train_rates, season_length: int = 1) -> float:
    """Mean over series of |actual - forecast| / in-sample naive error (scale-free)."""
    y, f = _arrays(actual, forecast)
    scales = []
    for series in train_rates.index:
        history = np.asarray(train_rates.loc[series], dtype=float)
        history = history[np.isfinite(history)]
        if len(history) <= season_length:
            scales.append(np.nan)
            continue
        naive = np.abs(history[season_length:] - history[:-season_length])
        scales.append(float(np.mean(naive)) if naive.size else np.nan)
    scale = np.asarray(scales, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(scale > 0, np.abs(y - f) / scale, np.nan)
    return float(np.nanmean(ratio)) if np.isfinite(ratio).any() else float("nan")


def relmae(actual, forecast, base_forecast) -> float:
    """Geometric mean over series of the model/base absolute-error ratio (base error > 0)."""
    y, f, b = _arrays(actual, forecast, base_forecast)
    err_model = np.abs(y - f)
    err_base = np.abs(y - b)
    mask = np.isfinite(err_model) & np.isfinite(err_base) & (err_base > 0)
    if not mask.any():
        return float("nan")
    return float(np.exp(np.mean(np.log(err_model[mask] / err_base[mask]))))


def win_rate(actual, forecast, base_forecast, weight=None, epsilon: float = 0.0) -> dict:
    """Share of series the model beats the benchmark; ties (|diff| <= epsilon) count as 0.5."""
    y, f, b = _arrays(actual, forecast, base_forecast)
    err_model = np.abs(y - f)
    err_base = np.abs(y - b)
    mask = np.isfinite(err_model) & np.isfinite(err_base)
    diff = err_base - err_model  # positive = model better
    ties = np.abs(diff) <= epsilon
    wins = (diff > epsilon) & mask
    ties = ties & mask
    decisive = mask & ~ties
    unweighted = (wins.sum() + 0.5 * ties.sum()) / mask.sum() if mask.any() else float("nan")
    out = {"unweighted": float(unweighted), "n_series": int(mask.sum()), "n_ties": int(ties.sum())}
    if weight is not None:
        w = np.asarray(weight, dtype=float)
        wmask = mask & np.isfinite(w) & (w > 0)
        total = w[wmask].sum()
        out["weighted"] = float((w[wins & wmask].sum() + 0.5 * w[ties & wmask].sum()) / total) if total > 0 else float("nan")
    _ = decisive
    return out


def gain_concentration(actual, forecast, base_forecast, weight=None, top_share: float = 0.05) -> float:
    """Share of the total WMAE improvement coming from the top `top_share` of series by improvement."""
    y, f, b = _arrays(actual, forecast, base_forecast)
    w = np.ones_like(y) if weight is None else np.asarray(weight, dtype=float)
    improvement = w * (np.abs(y - b) - np.abs(y - f))
    mask = np.isfinite(improvement) & (improvement > 0)
    total = improvement[mask].sum()
    if total <= 0:
        return float("nan")
    k = max(1, int(np.ceil(top_share * len(improvement))))
    top = np.sort(np.where(mask, improvement, 0.0))[-k:]
    return float(top.sum() / total)


def summarize_window(actual, forecast, weight, base_forecast, train_rates, season_length=1, tie_epsilon=0.0) -> dict:
    wmae = pooled_wmae(actual, forecast, weight)
    wmae_base = pooled_wmae(actual, base_forecast, weight)
    rates = win_rate(actual, forecast, base_forecast, weight=weight, epsilon=tie_epsilon)
    return {
        "wmae": wmae,
        "wmae_base": wmae_base,
        "relative_improvement": relative_improvement(wmae_base, wmae),
        "mae": mean_absolute_error(actual, forecast),
        "mae_base": mean_absolute_error(actual, base_forecast),
        "mase": mase(actual, forecast, train_rates, season_length),
        "relmae": relmae(actual, forecast, base_forecast),
        "win_rate_unweighted": rates["unweighted"],
        "win_rate_weighted": rates.get("weighted", float("nan")),
        "n_ties": rates["n_ties"],
        "gain_concentration_top5": gain_concentration(actual, forecast, base_forecast, weight),
    }


def _selfcheck() -> None:
    y = pd.Series([10.0, 20.0, 0.0, 4.0])
    f = pd.Series([11.0, 18.0, 1.0, 4.0])
    b = pd.Series([9.0, 21.0, 1.0, 4.0])
    w = pd.Series([1.0, 1.0, 1.0, 1.0])
    assert abs(pooled_wmae(y, f, w) - (1 + 2 + 1 + 0) / 4) < 1e-9
    assert abs(mean_absolute_error(y, f) - 1.0) < 1e-9
    assert abs(relative_improvement(2.0, 1.5) - 0.25) < 1e-9
    # s1 (err 1 vs 1), s3 (1 vs 1) and s4 (0 vs 0) are ties; s2 favours the benchmark -> 3 ties
    wr = win_rate(y, f, b, weight=w, epsilon=0.0)
    assert abs(wr["unweighted"] - (0 + 0.5 * 3) / 4) < 1e-9, wr
    # MASE with a monotone training series has a finite, positive scale
    train = pd.DataFrame([[1, 2, 3, 4], [4, 3, 2, 1]], index=["a", "b"], dtype=float)
    assert np.isfinite(mase(pd.Series([5.0, 0.0], index=["a", "b"]), pd.Series([5.0, 0.0], index=["a", "b"]), train))
    # concentration: one series carries all the improvement -> 1.0
    y2 = pd.Series([0.0, 0.0]); f2 = pd.Series([0.0, 0.0]); b2 = pd.Series([1.0, 0.0]); w2 = pd.Series([1.0, 1.0])
    assert abs(gain_concentration(y2, f2, b2, w2, top_share=0.5) - 1.0) < 1e-9
    print("metrics self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
