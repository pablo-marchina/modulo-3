#!/usr/bin/env python3
"""Explain how the Artifact 8 final model (the stratified rate table) makes its decisions (#180).

The out-of-time lock (`assets/final_model/out_of_time_lock_2025.json`) selected
`stratified_rate_benchmark`, the exposure-weighted mean `rate_per_1000` per state x service x age
bucket x sex stratum, because no challenger beat it by more than the registered margin in enough
months. This script turns that model into traceable numbers and figures, so the Markdown report can
cite every value instead of recomputing it:

- **attribute effects**: for each attribute, the rate each level implies once the other three
  attributes are held at the July development exposure mix (direct standardization). The
  standardized rate of a level is `sum_o T_(v,o) W(o) / sum_o W(o)`, where `o` ranges over the
  other three keys, `T` is the fitted table and `W(o) = sum_v' E_(v',o)` is the marginal exposure
  of that combination. A level present in only part of the support is renormalized over the strata
  it actually has; nothing is imputed.
- **service rate summary**: the same standardized effect for `category`, beside the observed
  exposure-weighted July development rate, the row count, the exposure and the stratum count.
- **out-of-time errors**: the rate table's primary (`exposure_weighted_mae`) and secondary
  (`event_count_mae`) errors per test month and per service, copied verbatim from the lock with a
  `lock:results[i]` pointer, so the numbers are provably the frozen ones. The best challenger's
  errors are carried too, because the error figures overlay them.
- **decision summary**: the lock's selected model, its reason and every challenger's pooled error
  and months won.

The rate table is refitted exactly as the out-of-time test fit it (`scoring.fit_rate_table` on the
July development rows) and the fit file's LF-normalized sha256 is checked against the hash the lock
recorded, so the explanation provably describes the scored model. This script only reads the lock.

Usage
    pixi run explain-final-model
    python scripts/build_final_model_explainability.py --selfcheck   # synthetic, reads no project data

Outputs
    assets/final_model/explainability_final_202507.json             every number the report cites
    assets/final_model/figures/explainability_final_attribute_effects_202507.png
    assets/final_model/figures/explainability_final_rate_by_service_202507.png
    assets/final_model/figures/explainability_final_error_by_month_2025.png
    assets/final_model/figures/explainability_final_error_by_service_2025.png
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
# `scoring` puts src/evaluation on sys.path itself, exactly as notebook 7 and the other scripts do.
if str(REPO_ROOT / "src" / "final_model") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src" / "final_model"))

import config  # noqa: E402  (fit month, services, the shared column names)
import decision_rule  # noqa: E402  (the AutoML challenger's candidate name)
import out_of_time as oot  # noqa: E402  (the July development fit frame, and the LF-normalized hash)
import scoring  # noqa: E402  (the single scoring path that fits the rate table)

# The four attributes the rate table is indexed by. The panel order matters: it is the panel order
# of the four-panel figure and the key order of the `attribute_effects` block.
ATTRIBUTE_FACTORS = ("SG_UF_BENEFICIARIO", "category", "age_bucket", "SEXO")

# Canonical level order per attribute, so the tables and figures do not drift with groupby order.
LEVEL_ORDER = {
    "SG_UF_BENEFICIARIO": list(oot.STATES),
    "category": list(config.SERVICES),
    "age_bucket": list(oot.AGE_BUCKETS),
    "SEXO": list(oot.SEXES),
}

# The explicit scopes the out-of-time errors are extracted for, in output order.
ERROR_MONTHS = (*config.TEST_MONTHS, oot.POOLED)
ERROR_SERVICES = (oot.ALL, *config.SERVICES)
ERROR_METRICS = (
    config.PRIMARY_METRIC,
    config.SECONDARY_METRICS[0],
)  # exposure_weighted_mae, event_count_mae

EXPLAINABILITY_JSON_PATH = Path("assets/final_model/explainability_final_202507.json")
FIGURES_DIR = Path("assets/final_model/figures")
ATTRIBUTE_FIGURE_PATH = (
    FIGURES_DIR / "explainability_final_attribute_effects_202507.png"
)
SERVICE_FIGURE_PATH = FIGURES_DIR / "explainability_final_rate_by_service_202507.png"
ERROR_MONTH_FIGURE_PATH = FIGURES_DIR / "explainability_final_error_by_month_2025.png"
ERROR_SERVICE_FIGURE_PATH = (
    FIGURES_DIR / "explainability_final_error_by_service_2025.png"
)

# The band the standardizer renormalizes over: the other three keys of a factor.
RATE_BASELINE_NOTE = (
    "exposure-weighted mean of the fitted table: sum_s T_s * E_s / sum_s E_s over the July "
    "development strata"
)
EFFECT_NOTE = (
    "direct standardization: effect(A=v) = sum_o T_(v,o) * W(o) / sum_o W(o), where o ranges over "
    "the other three attributes and W(o) = sum_v' E_(v',o); a level present in only part of the "
    "support is renormalized over the strata it has, with no imputation"
)
EXPOSURE_GRAIN_NOTE = (
    "exposure is one value per (municipality, age bucket, sex) cell, copied into all five service "
    "rows: beneficiary_links counts each distinct cell once, while exposure_weight_sum is the raw "
    "five-service row sum that the exposure-weighted metrics weight by"
)


def _month_label(month: str) -> str:
    return "pooled" if month == oot.POOLED else f"{month[:4]}-{month[4:]}"


# --- fitting and standardization ----------------------------------------------------------------
def _level_order(factor: str, present) -> list[str]:
    """Canonical order first, then any level the table has that the canonical list does not."""
    present = [str(value) for value in present]
    ordered = [value for value in LEVEL_ORDER.get(factor, []) if value in present]
    ordered += sorted(value for value in present if value not in ordered)
    return ordered


def exposure_weighted_baseline(table: scoring.RateTable) -> float:
    """`sum_s T_s * E_s / sum_s E_s` over the fitted table's strata."""
    exposure = table.support["exposure"].to_numpy(dtype=float)
    if not (exposure > 0).all():
        raise ValueError(
            "the fitted table has a stratum with non-positive exposure; the baseline is undefined"
        )
    rates = table.rates.to_numpy(dtype=float)
    return float((rates * exposure).sum() / exposure.sum())


def attribute_effects(
    table: scoring.RateTable, factor: str, baseline: float
) -> list[dict]:
    """The standardized rate each level of `factor` implies, with the other three held at the mix.

    Returns one record per level in `_level_order`: the standardized `effect_rate_per_1000`, its
    `shift` against and `ratio` to the baseline, the number of other-key combinations actually
    present (`n_strata_present`) and the exposure weight the effect was renormalized over.
    """
    if factor not in scoring.STRATUM_KEYS:
        raise KeyError(
            f"{factor!r} is not one of the rate table's stratum keys {scoring.STRATUM_KEYS}"
        )
    other = [key for key in scoring.STRATUM_KEYS if key != factor]

    frame = table.rates.rename("rate").to_frame()
    frame["exposure"] = table.support["exposure"]
    frame = frame.reset_index()
    marginal = frame.groupby(other, observed=True)["exposure"].sum()
    if (marginal <= 0).any():
        raise ValueError(
            "a combination of the other three attributes has non-positive exposure"
        )

    records = []
    for value in _level_order(factor, frame[factor].unique()):
        present = frame[frame[factor] == value]
        weights = marginal.reindex(pd.MultiIndex.from_frame(present[other])).to_numpy(
            dtype=float
        )
        if not np.isfinite(weights).all():
            raise ValueError(
                f"{factor}={value!r} references an other-key combination absent from the table"
            )
        effect = float(
            (present["rate"].to_numpy(dtype=float) * weights).sum() / weights.sum()
        )
        records.append(
            {
                "level": str(value),
                "effect_rate_per_1000": effect,
                "shift": effect - baseline,
                "ratio": effect / baseline,
                "n_strata_present": int(len(present)),
                "renormalized_exposure": float(weights.sum()),
            }
        )
    return records


def service_rate_summary(
    table: scoring.RateTable, category_levels: list[dict], fit_df: pd.DataFrame
) -> list[dict]:
    """Observed July development rate per service beside its standardized `category` effect.

    The observed rate is `1000 * sum(claim_count) / sum(exposure)` on the same development rows the
    table was fit on, so it is directly comparable to the standardized effect.
    """
    observed = fit_df.groupby("category", observed=True).agg(
        n_rows=("category", "size"),
        exposure=(config.EXPOSURE_COLUMN, "sum"),
        claim_count=("claim_count", "sum"),
    )
    observed["observed_rate_per_1000"] = (
        observed["claim_count"] / observed["exposure"] * scoring.RATE_SCALE
    )
    effect_by_level = {record["level"]: record for record in category_levels}

    rows = []
    for service in config.SERVICES:
        if service not in observed.index or service not in effect_by_level:
            raise ValueError(
                f"the July development rows or the fitted table are missing service {service!r}"
            )
        record = effect_by_level[service]
        rows.append(
            {
                "service": service,
                "observed_rate_per_1000": float(
                    observed.loc[service, "observed_rate_per_1000"]
                ),
                "standardized_rate_per_1000": record["effect_rate_per_1000"],
                "standardized_shift": record["shift"],
                "standardized_ratio": record["ratio"],
                "n_rows": int(observed.loc[service, "n_rows"]),
                "exposure": float(observed.loc[service, "exposure"]),
                "n_strata": record["n_strata_present"],
            }
        )
    return rows


# --- lock extraction ----------------------------------------------------------------------------
def extract_out_of_time_errors(lock: dict, candidate: str) -> list[dict]:
    """Copy the frozen errors for `candidate` verbatim, each with a `lock:results[i]` pointer.

    The scope is fixed by `ERROR_MONTHS` x `ERROR_SERVICES` x `ERROR_METRICS` on the `all`
    population. A missing combination raises, so a truncated or reshaped lock cannot quietly
    produce a short table.
    """
    results = lock.get("results")
    if not results:
        raise ValueError(
            "the lock carries no results[] block; the out-of-time errors are unavailable"
        )
    month_index = {month: i for i, month in enumerate(ERROR_MONTHS)}
    service_index = {service: i for i, service in enumerate(ERROR_SERVICES)}
    metric_index = {metric: i for i, metric in enumerate(ERROR_METRICS)}

    matches = [
        (row, index)
        for index, row in enumerate(results)
        if row.get("candidate") == candidate
        and row.get("population") == oot.ALL
        and row.get("service") in service_index
        and row.get("month") in month_index
        and row.get("metric") in metric_index
    ]
    matches.sort(
        key=lambda item: (
            month_index[item[0]["month"]],
            service_index[item[0]["service"]],
            metric_index[item[0]["metric"]],
        )
    )

    entries = [
        {
            "candidate": candidate,
            "month": row["month"],
            "population": row["population"],
            "service": row["service"],
            "metric": row["metric"],
            "value": float(row["value"]),
            "source": f"lock:results[{index}]",
        }
        for row, index in matches
    ]
    expected = len(ERROR_MONTHS) * len(ERROR_SERVICES) * len(ERROR_METRICS)
    if len(entries) != expected:
        raise ValueError(
            f"{candidate}: expected {expected} frozen error rows, found {len(entries)}; "
            "the lock's results[] does not cover the required month/service/metric scope"
        )
    return entries


def decision_summary(lock: dict) -> dict:
    """The lock's selected model, reason and challenger record, plus the best challenger by pooled error.

    The AutoML champion's estimator (`histgb`) is carried from the lock's `automl_search` block, so the
    report can cite the challenger model that the error figures overlay.
    """
    decision = lock["decision"]
    champion_estimator = (lock.get("automl_search") or {}).get("estimator")
    challengers = {
        name: {
            "pooled": float(entry["pooled"]),
            "improvement": float(entry["improvement"]),
            "months_won": int(entry["months_won"]),
            "qualifies": bool(entry["qualifies"]),
        }
        for name, entry in decision["challengers"].items()
    }
    if champion_estimator is not None and decision_rule.AUTOML in challengers:
        challengers[decision_rule.AUTOML]["estimator"] = str(champion_estimator)

    summary = {
        "selected": decision["selected"],
        "reference": decision["reference"],
        "reason": decision["reason"],
        "margin": float(decision["margin"]),
        "n_months": int(decision["n_months"]),
        "required_wins": int(decision["required_wins"]),
        "months": list(decision["months"]),
        "reference_pooled": float(decision["reference_pooled"]),
        "challengers": challengers,
        "best_challenger": min(
            challengers, key=lambda name: challengers[name]["pooled"]
        ),
    }
    if champion_estimator is not None:
        summary["best_challenger_estimator"] = str(champion_estimator)
    return summary


# --- figures ------------------------------------------------------------------------------------
def _import_pyplot():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def plot_attribute_effects(
    attribute_effects_map: dict, baseline: float, figure_path: Path
) -> Path:
    """Four panels: the standardized rate of each level, with the baseline as a reference line."""
    plt = _import_pyplot()
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(15, 9))

    for ax, factor in zip(axes.ravel(), ATTRIBUTE_FACTORS):
        records = attribute_effects_map[factor]
        x = np.arange(len(records))
        rates = [record["effect_rate_per_1000"] for record in records]
        ax.bar(x, rates, color="#1f4e79", alpha=0.85)
        ax.axhline(
            baseline,
            color="#c0392b",
            linestyle="--",
            linewidth=1.2,
            label=f"baseline {baseline:.3f}",
        )
        ax.set_xticks(x)
        ax.set_xticklabels(
            [record["level"] for record in records], rotation=45, ha="right"
        )
        ax.set_title(f"{factor} ({len(records)} levels)")
        ax.set_ylabel("standardized rate per 1,000")
        ax.grid(True, axis="y", alpha=0.3)
        ax.legend(fontsize=8)

    fig.suptitle(
        "Standardized rate by attribute level (others held at the July 2025 exposure mix)"
    )
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return figure_path


def plot_rate_by_service(
    service_summary: list[dict], baseline: float, figure_path: Path
) -> Path:
    """Observed versus standardized rate per service, with the baseline as a reference line."""
    plt = _import_pyplot()
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    services = [record["service"] for record in service_summary]
    observed = [record["observed_rate_per_1000"] for record in service_summary]
    standardized = [record["standardized_rate_per_1000"] for record in service_summary]
    x = np.arange(len(services))
    width = 0.38

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(x - width / 2, observed, width, label="observed (July dev)", color="#2e8b57")
    ax.bar(
        x + width / 2, standardized, width, label="standardized effect", color="#1f4e79"
    )
    ax.axhline(
        baseline,
        color="#c0392b",
        linestyle="--",
        linewidth=1.2,
        label=f"baseline {baseline:.3f}",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [service.replace("_", " ") for service in services], rotation=20, ha="right"
    )
    ax.set_ylabel("rate per 1,000")
    ax.set_title("Rate by service: observed July development vs standardized effect")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return figure_path


def _month_series(lock: dict, candidate: str, months) -> list[float]:
    """The candidate's `exposure_weighted_mae` on `all` municipalities and `all` services, by month."""
    by_month = {
        row["month"]: float(row["value"])
        for row in lock["results"]
        if row["candidate"] == candidate
        and row["population"] == oot.ALL
        and row["service"] == oot.ALL
        and row["metric"] == config.PRIMARY_METRIC
    }
    missing = [month for month in months if month not in by_month]
    if missing:
        raise ValueError(
            f"{candidate} has no frozen {config.PRIMARY_METRIC} for {missing}"
        )
    return [by_month[month] for month in months]


def plot_error_by_month(lock: dict, decision: dict, figure_path: Path) -> Path:
    """The primary error per test month for the rate table and the best challenger."""
    plt = _import_pyplot()
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    months = list(config.TEST_MONTHS)
    rate = _month_series(lock, decision["selected"], months)
    challenger = _month_series(lock, decision["best_challenger"], months)
    x = np.arange(len(months))

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(
        x, rate, marker="o", color="#1f4e79", linewidth=2, label=decision["selected"]
    )
    ax.plot(
        x,
        challenger,
        marker="s",
        color="#c0392b",
        linewidth=2,
        linestyle="--",
        label=decision["best_challenger"],
    )
    ax.set_xticks(x)
    ax.set_xticklabels([_month_label(month) for month in months])
    ax.set_ylabel("exposure-weighted MAE (events per 1,000)")
    ax.set_title("Out-of-time error by month: rate table vs best challenger")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return figure_path


def _service_values(lock: dict, candidate: str, month: str) -> dict:
    """The candidate's pooled `exposure_weighted_mae` per service on all municipalities."""
    return {
        row["service"]: float(row["value"])
        for row in lock["results"]
        if row["candidate"] == candidate
        and row["population"] == oot.ALL
        and row["month"] == month
        and row["metric"] == config.PRIMARY_METRIC
        and row["service"] in config.SERVICES
    }


def plot_error_by_service(lock: dict, decision: dict, figure_path: Path) -> Path:
    """The pooled primary error per service for the rate table and the best challenger."""
    plt = _import_pyplot()
    figure_path.parent.mkdir(parents=True, exist_ok=True)
    services = list(config.SERVICES)
    rate_by_service = _service_values(lock, decision["selected"], oot.POOLED)
    challenger_by_service = _service_values(
        lock, decision["best_challenger"], oot.POOLED
    )
    missing = [
        service
        for service in services
        if service not in rate_by_service or service not in challenger_by_service
    ]
    if missing:
        raise ValueError(f"the lock has no pooled per-service error for {missing}")

    x = np.arange(len(services))
    width = 0.38
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(
        x - width / 2,
        [rate_by_service[s] for s in services],
        width,
        label=decision["selected"],
        color="#1f4e79",
    )
    ax.bar(
        x + width / 2,
        [challenger_by_service[s] for s in services],
        width,
        label=decision["best_challenger"],
        color="#c0392b",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(
        [service.replace("_", " ") for service in services], rotation=20, ha="right"
    )
    ax.set_ylabel("pooled exposure-weighted MAE (events per 1,000)")
    ax.set_title("Out-of-time error by service: rate table vs best challenger (pooled)")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return figure_path


# --- payload ------------------------------------------------------------------------------------
def build_payload(
    lock: dict, fit_df: pd.DataFrame, table: scoring.RateTable, fit_hash: str
) -> dict:
    """Assemble every number the report cites into one JSON payload."""
    baseline = exposure_weighted_baseline(table)
    observed_weighted = float(
        (fit_df[config.TARGET_COLUMN] * fit_df[config.EXPOSURE_COLUMN]).sum()
        / fit_df[config.EXPOSURE_COLUMN].sum()
    )
    if not np.isclose(baseline, observed_weighted, rtol=1e-9, atol=0):
        raise AssertionError(
            f"the fitted-table baseline {baseline!r} does not reproduce the observed July development "
            f"exposure-weighted mean {observed_weighted!r}; the rate table changed"
        )

    # Exposure is one value per (municipality, age bucket, sex) cell shared by the five services, so the
    # raw row sum counts every beneficiary link once per service (5x). `beneficiary_links` counts the
    # distinct cells; `exposure_weight_sum` keeps the raw row sum the model weights by, named for what
    # it is instead of being mislabelled as a link count.
    exposure_cells = [config.GROUP_COLUMN, "age_bucket", "SEXO"]
    beneficiary_links = float(
        fit_df.drop_duplicates(exposure_cells)[config.EXPOSURE_COLUMN].sum()
    )
    exposure_weight_sum = float(fit_df[config.EXPOSURE_COLUMN].sum())

    effects = {
        factor: attribute_effects(table, factor, baseline)
        for factor in ATTRIBUTE_FACTORS
    }
    services = service_rate_summary(table, effects["category"], fit_df)
    decision = decision_summary(lock)
    if decision["selected"] != config.BENCHMARK:
        raise ValueError(
            f"the lock selected {decision['selected']!r}, not {config.BENCHMARK!r}; this script only "
            "explains the rate table"
        )

    return {
        "artifact": "explainability_final",
        "issue": "#180",
        "model_version": config.FIT_MONTH,
        "explained_model": {
            "selected": decision["selected"],
            "label": "stratified state x service x age bucket x sex rate table",
            "role": "the Artifact 8 final model",
            "selection_rule": "the pre-registered out-of-time decision rule",
            "selection_reason": decision["reason"],
            "best_challenger": decision["best_challenger"],
            "best_challenger_estimator": decision.get("best_challenger_estimator"),
        },
        "fitted_rate_table": {
            "fit_recipe": "src/final_model/scoring.py fit_rate_table(fit_df, model_version=f'{config.FIT_MONTH}')",
            "model_version": table.model_version,
            "fit_month": config.FIT_MONTH,
            "stratum_keys": list(scoring.STRATUM_KEYS),
            "operational": bool(table.operational),
            "n_strata": int(len(table.rates)),
            "fallback_rate_per_1000": float(table.fallback_rate),
            "source": {
                "path": str(oot.FIT_FILE),
                "sha256_lf": fit_hash,
                "rows": int(len(fit_df)),
                "municipalities": int(fit_df[config.GROUP_COLUMN].nunique()),
                "beneficiary_links": beneficiary_links,
                "exposure_weight_sum": exposure_weight_sum,
                "exposure_grain": EXPOSURE_GRAIN_NOTE,
            },
            "lock_source_sha256_lf": lock["fit"]["source_sha256_lf"],
            "matches_lock_source_hash": fit_hash == lock["fit"]["source_sha256_lf"],
        },
        "attribute_effects": {
            "method": EFFECT_NOTE,
            "baseline_rate_per_1000": baseline,
            "baseline_definition": RATE_BASELINE_NOTE,
            "factors": {
                factor: {
                    "n_levels": len(records),
                    "levels": records,
                }
                for factor, records in effects.items()
            },
        },
        "service_rate_summary": services,
        "out_of_time_errors": {
            "candidate": decision["selected"],
            "population": oot.ALL,
            "months": list(ERROR_MONTHS),
            "services": list(ERROR_SERVICES),
            "metrics": list(ERROR_METRICS),
            "entries": extract_out_of_time_errors(lock, decision["selected"]),
        },
        "challenger_out_of_time_errors": {
            "candidate": decision["best_challenger"],
            "population": oot.ALL,
            "months": list(ERROR_MONTHS),
            "services": list(ERROR_SERVICES),
            "metrics": list(ERROR_METRICS),
            "entries": extract_out_of_time_errors(lock, decision["best_challenger"]),
        },
        "decision_summary": decision,
    }


def write_outputs(repo: Path, payload: dict, lock: dict) -> tuple[Path, list[Path]]:
    """Write the JSON and the four figures; return their paths.

    `lock` is passed in rather than read back from the JSON because the two error figures plot the
    raw `results[]` (candidate x month x service x metric), which the payload deliberately does not
    duplicate: the payload keeps only the extracted rows.
    """
    json_path = repo / EXPLAINABILITY_JSON_PATH
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    effects_map = {
        factor: block["levels"]
        for factor, block in payload["attribute_effects"]["factors"].items()
    }
    baseline = payload["attribute_effects"]["baseline_rate_per_1000"]
    figures = [
        plot_attribute_effects(effects_map, baseline, repo / ATTRIBUTE_FIGURE_PATH),
        plot_rate_by_service(
            payload["service_rate_summary"], baseline, repo / SERVICE_FIGURE_PATH
        ),
        plot_error_by_month(
            lock, payload["decision_summary"], repo / ERROR_MONTH_FIGURE_PATH
        ),
        plot_error_by_service(
            lock, payload["decision_summary"], repo / ERROR_SERVICE_FIGURE_PATH
        ),
    ]
    return json_path, figures


# --- selfcheck ----------------------------------------------------------------------------------
def _additive_effects() -> dict[str, dict[str, float]]:
    """One per-level effect map per stratum key, over the real canonical level sets.

    SEXO is deliberately flat (0 for every level) so the selfcheck can assert that a no-effect factor
    standardizes to the baseline. The other factors use distinct values, whose exact size is
    irrelevant: the selfcheck derives the expected standardized rate from these maps.
    """
    return {
        "SG_UF_BENEFICIARIO": {state: float(i) for i, state in enumerate(oot.STATES)},
        "category": {service: 2.0 * i for i, service in enumerate(config.SERVICES)},
        "age_bucket": {bucket: 0.5 * i for i, bucket in enumerate(oot.AGE_BUCKETS)},
        "SEXO": {sex: 0.0 for sex in oot.SEXES},
    }


def _additive_frame() -> pd.DataFrame:
    """A fully crossed, equal-exposure synthetic frame whose rate is exactly additive in the four keys.

    With constant exposure and full crossing the standardized effect of every level of a factor is
    the baseline plus that level's effect minus the factor's mean effect, and a factor with no effect
    standardizes to the baseline. That is what `_selfcheck` asserts. The category levels are the real
    `config.SERVICES`, so `service_rate_summary` exercises its full five-service path.
    """
    effects = _additive_effects()
    keys = pd.MultiIndex.from_product(
        [list(effects[key]) for key in scoring.STRATUM_KEYS], names=scoring.STRATUM_KEYS
    ).to_frame(index=False)
    rate = sum(keys[key].map(effects[key]) for key in scoring.STRATUM_KEYS)
    exposure = 1000.0
    return keys.assign(
        **{
            config.GROUP_COLUMN: "SYNTH",  # one synthetic municipality; only its count is reported
            config.EXPOSURE_COLUMN: exposure,
            config.TARGET_COLUMN: rate,
            "claim_count": rate,  # exposure * rate / 1000, so the observed rate equals the stratum rate
            config.SPLIT_COLUMN: "development",
        }
    )


def _synthetic_lock(best: str = "automl_champion") -> dict:
    """A minimal lock covering the error scope, plus a decoy row that must be filtered out."""
    results = []
    for candidate in ("stratified_rate_benchmark", best):
        for month in ERROR_MONTHS:
            for service in ERROR_SERVICES:
                for metric in ERROR_METRICS:
                    results.append(
                        {
                            "candidate": candidate,
                            "month": month,
                            "population": oot.ALL,
                            "service": service,
                            "metric": metric,
                            "value": 0.5,
                        }
                    )
    # Decoys: a sealed population row and an unrequested candidate/metric must never reach the table.
    results.append(
        {
            "candidate": "stratified_rate_benchmark",
            "month": "202508",
            "population": oot.SEALED,
            "service": oot.ALL,
            "metric": config.PRIMARY_METRIC,
            "value": 99.0,
        }
    )
    results.append(
        {
            "candidate": "other",
            "month": "202508",
            "population": oot.ALL,
            "service": oot.ALL,
            "metric": config.PRIMARY_METRIC,
            "value": 99.0,
        }
    )
    return {
        "fit": {"source_sha256_lf": "synthetic"},
        "results": results,
        "decision": {
            "selected": "stratified_rate_benchmark",
            "reference": "stratified_rate_benchmark",
            "reason": "no challenger beats the rate table by more than the margin and in enough months",
            "margin": 0.04,
            "n_months": 5,
            "required_wins": 4,
            "months": list(config.TEST_MONTHS),
            "reference_pooled": 0.665,
            "challengers": {
                best: {
                    "pooled": 0.668,
                    "improvement": -0.003,
                    "months_won": 2,
                    "qualifies": False,
                },
                "random_forest": {
                    "pooled": 0.855,
                    "improvement": -0.19,
                    "months_won": 0,
                    "qualifies": False,
                },
            },
        },
    }


def _partial_support_table() -> scoring.RateTable:
    """A hand-built table where one category is missing from one other-key stratum.

    The standardization must weight a level by the marginal exposure of the strata it actually has,
    not by the flat mean of its rates. Category `c1` is absent from the first other-key combination
    and the strata it has carry different exposures, so its standardized effect is the
    exposure-weighted mean `310 / 135`, not the flat mean `2.0`. At each shared combination the two
    categories' exposures sum to the marginal the other-key combination carries (`25`, `45`, `65`),
    and the combination `c1` is absent from carries only `c2` (marginal `10`).
    """
    state = oot.STATES[0]
    rows = [
        # (category, age_bucket, sex, rate, exposure)
        ("c2", "<40", "Feminino", 0.5, 10.0),
        ("c1", "<40", "Masculino", 1.0, 24.0),
        ("c2", "<40", "Masculino", 0.5, 1.0),
        ("c1", "40-49", "Feminino", 2.0, 44.0),
        ("c2", "40-49", "Feminino", 0.5, 1.0),
        ("c1", "40-49", "Masculino", 3.0, 64.0),
        ("c2", "40-49", "Masculino", 0.5, 1.0),
    ]
    index = pd.MultiIndex.from_tuples(
        [(state, category, age, sex) for category, age, sex, _, _ in rows],
        names=scoring.STRATUM_KEYS,
    )
    rates = pd.Series([rate for *_, rate, _ in rows], index=index)
    support = pd.DataFrame(
        {
            "n_rows": [1] * len(rows),
            "exposure": [exposure for *_, exposure in rows],
        },
        index=index,
    )
    return scoring.RateTable(
        rates=rates,
        support=support,
        fallback_rate=float(rates.mean()),
        model_version=config.FIT_MONTH,
        operational=False,
    )


def _selfcheck() -> int:
    """Run every data-free invariant on synthetic inputs and write the figures to a temp directory.

    Reads no project data: the frame, the lock and the payload are built here. The additive frame
    makes the standardization exact, which is the part a real run cannot check from the JSON alone.
    """
    import tempfile

    frame = _additive_frame()
    level_effects = _additive_effects()
    table = scoring.fit_rate_table(frame, model_version=config.FIT_MONTH)
    baseline = exposure_weighted_baseline(table)

    expected_baseline = float(
        sum(np.mean(list(level_effects[key].values())) for key in scoring.STRATUM_KEYS)
    )
    if not np.isclose(baseline, expected_baseline, atol=1e-9):
        raise AssertionError(
            f"additive baseline: expected {expected_baseline!r}, got {baseline!r}"
        )

    effects = {
        factor: attribute_effects(table, factor, baseline)
        for factor in ATTRIBUTE_FACTORS
    }
    for factor, records in effects.items():
        if {record["level"] for record in records} != set(LEVEL_ORDER[factor]):
            raise AssertionError(
                f"{factor}: levels {[r['level'] for r in records]} do not match the table"
            )
        expected_strata = int(
            np.prod(
                [len(LEVEL_ORDER[key]) for key in scoring.STRATUM_KEYS if key != factor]
            )
        )
        factor_mean = float(np.mean(list(level_effects[factor].values())))
        for record in records:
            if record["n_strata_present"] != expected_strata:
                raise AssertionError(
                    f"{factor}={record['level']}: expected {expected_strata} other-key strata"
                )
            expected_effect = (
                baseline + level_effects[factor][record["level"]] - factor_mean
            )
            if not np.isclose(
                record["effect_rate_per_1000"], expected_effect, atol=1e-12
            ):
                raise AssertionError(
                    f"{factor}={record['level']}: standardized rate "
                    f"{record['effect_rate_per_1000']} != baseline + effect - factor mean "
                    f"({expected_effect})"
                )
            if not np.isclose(
                record["shift"], record["effect_rate_per_1000"] - baseline, atol=1e-12
            ):
                raise AssertionError(
                    f"{factor}={record['level']}: shift is not effect - baseline"
                )
            if not np.isclose(
                record["ratio"], record["effect_rate_per_1000"] / baseline, atol=1e-12
            ):
                raise AssertionError(
                    f"{factor}={record['level']}: ratio is not effect / baseline"
                )

    # SEXO is flat in the additive frame, so every sex level standardizes to the baseline.
    for record in effects["SEXO"]:
        if not np.isclose(record["effect_rate_per_1000"], baseline, atol=1e-12):
            raise AssertionError(
                f"SEXO={record['level']}: a no-effect factor must standardize to the baseline"
            )

    # Renormalization: a level missing from part of the support is weighted by the marginal exposure
    # of the strata it has, not by the flat mean of its rates.
    partial_effects = {
        record["level"]: record
        for record in attribute_effects(
            _partial_support_table(), "category", baseline=1.0
        )
    }
    c1 = partial_effects["c1"]
    expected_c1 = (1.0 * 25 + 2.0 * 45 + 3.0 * 65) / 135
    if c1["n_strata_present"] != 3 or c1["renormalized_exposure"] != 135.0:
        raise AssertionError(
            f"c1: expected 3 strata over exposure 135, got {c1['n_strata_present']} / "
            f"{c1['renormalized_exposure']}"
        )
    if not np.isclose(c1["effect_rate_per_1000"], expected_c1, atol=1e-12):
        raise AssertionError(
            f"c1: renormalized rate {c1['effect_rate_per_1000']} != weighted mean {expected_c1}"
        )
    if np.isclose(c1["effect_rate_per_1000"], np.mean([1.0, 2.0, 3.0]), atol=1e-12):
        raise AssertionError(
            "c1: the renormalized rate equals the naive mean; the marginal exposure was not applied"
        )
    c2 = partial_effects["c2"]
    if c2["n_strata_present"] != 4 or c2["renormalized_exposure"] != 145.0:
        raise AssertionError(
            f"c2: expected 4 strata over exposure 145, got {c2['n_strata_present']} / "
            f"{c2['renormalized_exposure']}"
        )

    services = service_rate_summary(table, effects["category"], frame)
    if [record["service"] for record in services] != list(config.SERVICES):
        raise AssertionError("service_rate_summary lost or reordered a service")
    expected_rows = int(
        np.prod(
            [len(LEVEL_ORDER[key]) for key in scoring.STRATUM_KEYS if key != "category"]
        )
    )
    for record in services:
        if not np.isclose(
            record["observed_rate_per_1000"],
            record["standardized_rate_per_1000"],
            atol=1e-12,
        ):
            raise AssertionError(
                f"{record['service']}: additive frame observed != standardized"
            )
        if record["n_rows"] != expected_rows or record["n_strata"] != expected_rows:
            raise AssertionError(f"{record['service']}: unexpected n_rows/n_strata")

    for candidate in ("stratified_rate_benchmark", "automl_champion"):
        entries = extract_out_of_time_errors(_synthetic_lock(), candidate)
        expected = len(ERROR_MONTHS) * len(ERROR_SERVICES) * len(ERROR_METRICS)
        if len(entries) != expected:
            raise AssertionError(
                f"{candidate}: expected {expected} entries, got {len(entries)}"
            )
        if any(entry["value"] == 99.0 for entry in entries):
            raise AssertionError(
                f"{candidate}: a decoy row leaked into the extracted errors"
            )
        if not all(entry["source"].startswith("lock:results[") for entry in entries):
            raise AssertionError(
                f"{candidate}: an entry carries no lock:results pointer"
            )

    decision = decision_summary(_synthetic_lock())
    if decision["best_challenger"] != "automl_champion":
        raise AssertionError(
            "best_challenger must be the challenger with the lowest pooled error"
        )

    payload = build_payload(_synthetic_lock(), frame, table, fit_hash="synthetic")
    json.dumps(payload)  # the payload must serialise without numpy scalars

    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        json_path, figures = write_outputs(repo, payload, lock=_synthetic_lock())
        if not json_path.is_file():
            raise AssertionError(f"{json_path} was not written")
        if len(figures) != 4 or not all(path.is_file() for path in figures):
            raise AssertionError(f"expected 4 figures, got {figures}")

    print("build_final_model_explainability selfcheck OK")
    print(
        f"  baseline {baseline:.4f}; every level matches baseline + effect - factor mean; "
        "SEXO (flat) standardizes to it; a partial-support level renormalizes by marginal exposure"
    )
    print(
        f"  {len(services)} services; "
        f"{len(extract_out_of_time_errors(_synthetic_lock(), 'stratified_rate_benchmark'))} frozen errors extracted"
    )
    print("  synthetic JSON serialised and 4 figures written to a temporary directory")
    return 0


# --- entry point --------------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument(
        "--selfcheck",
        action="store_true",
        help="run the data-free invariants on synthetic inputs; reads no project data",
    )
    args = parser.parse_args()
    if args.selfcheck:
        return _selfcheck()

    repo = args.repo.resolve()
    lock_path = repo / config.OUT_OF_TIME_LOCK_PATH
    if not lock_path.is_file():
        raise SystemExit(
            f"The out-of-time lock is missing ({config.OUT_OF_TIME_LOCK_PATH}); the final model cannot "
            "be explained without it. Run `pixi run evaluate-out-of-time` to produce it."
        )
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    if lock.get("decision", {}).get("selected") != config.BENCHMARK:
        raise SystemExit(
            f"The lock selected {lock.get('decision', {}).get('selected')!r}, not {config.BENCHMARK!r}; "
            "this script only explains the stratified rate table."
        )

    fit_df = oot.load_fit_frame(repo)
    fit_hash = oot.sha256_lf(repo / oot.FIT_FILE)
    if fit_hash != lock["fit"]["source_sha256_lf"]:
        raise SystemExit(
            f"The July development file hash {fit_hash} does not match the lock's "
            f"{lock['fit']['source_sha256_lf']}; refusing to explain a different fit frame."
        )

    table = scoring.fit_rate_table(fit_df, model_version=config.FIT_MONTH)
    payload = build_payload(lock, fit_df, table, fit_hash)
    json_path, figures = write_outputs(repo, payload, lock=lock)

    baseline = payload["attribute_effects"]["baseline_rate_per_1000"]
    print(
        f"Explaining {config.BENCHMARK} v{config.FIT_MONTH}: {len(table.rates)} fitted strata, "
        f"{len(fit_df):,} July development rows, baseline {baseline:.4f} per 1,000"
    )
    shifts = sorted(
        (
            (record["shift"], factor, record["level"])
            for factor, block in payload["attribute_effects"]["factors"].items()
            for record in block["levels"]
        ),
    )
    print("  largest negative shifts:")
    for shift, factor, level in shifts[:3]:
        print(f"    {factor}={level:<24} {shift:+.4f}")
    print("  largest positive shifts:")
    for shift, factor, level in shifts[-3:]:
        print(f"    {factor}={level:<24} {shift:+.4f}")
    print(f"  json    -> {json_path.relative_to(repo)}")
    for figure in figures:
        print(f"  figure  -> {figure.relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
