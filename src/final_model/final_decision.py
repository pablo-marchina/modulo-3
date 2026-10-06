#!/usr/bin/env python3
"""The Artifact 8 final-model decision and the operational model, built from the out-of-time lock.

The final model was chosen by the pre-registered one-shot out-of-time test, which wrote
`assets/final_model/out_of_time_lock_2025.json`. This module reads that lock and the frozen Artifact 7
files and writes three things. It rescores nothing and decides nothing: the decision is the lock's.

1. `assets/final_model/final_model_decision_art8.json` and `.md`: the one estimator, with the evidence
   kept apart by what it can and cannot show (development out of fold, the consumed sealed holdout, the
   out-of-time test), the challengers, the reported-not-deciding analyses, and the operational version.
2. `assets/final_model/operational_rate_table_2025.json`: the selected estimator refit on all twelve 2025
   months and all municipalities through `scoring.fit_rate_table(..., operational=True)`, as the
   pre-registration's operational policy says. Aggregated rates only, with the hash of every panel month.
3. `outputs/prediction_base_operational_2025.csv` (git-ignored, like every data file): every row of the 2025
   panel scored by that table, `prediction_origin = OPERATIONAL`, with a git-ignored build log beside it.

Operational predictions are in-sample by construction: the table saw every row it scores. They are for
the prediction base and the dashboard and are never quoted as independent evidence; no operational metric
is computed or reported anywhere (the predicted and observed totals are invariant output).

Usage
    pixi run build-final-decision
    python src/final_model/final_decision.py --repo /path/to/g03
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import scoring  # noqa: E402

LOCK_PATH = config.OUT_OF_TIME_LOCK_PATH
PANEL_DIR = Path("data/interim/panel_2025")
STACKED_PANEL = PANEL_DIR / "modeling_panel_v2_2025.csv"
MONTH_FILE = "modeling_dataset_v2_{month}.csv"
DECISION_JSON = Path("assets/final_model/final_model_decision_art8.json")
DECISION_MD = Path("assets/final_model/final_model_decision_art8.md")
OPERATIONAL_TABLE = Path("assets/final_model/operational_rate_table_2025.json")
OPERATIONAL_BASE = Path("outputs/prediction_base_operational_2025.csv")
OPERATIONAL_BUILD_LOG = Path("outputs/prediction_base_operational_2025_build.csv")  # git-ignored: the hash and time of the local build
OPERATIONAL_VERSION = "2025"
OPERATIONAL_ORIGIN = "OPERATIONAL"
PANEL_COLUMNS = ["reference_month", config.GROUP_COLUMN, config.STATE_COLUMN, "category", "age_bucket", "SEXO",
                 config.EXPOSURE_COLUMN, "claim_count", "rate_per_link", config.TARGET_COLUMN, config.SPLIT_COLUMN]
CONSERVATION_TOLERANCE = 1e-6
ISSUE = "#237"  # this record; the lock it reads is #203 and the pre-registration is #188


def sha256_lf(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read_json(repo: Path, relative: Path) -> dict:
    return json.loads((repo / relative).read_text(encoding="utf-8"))


# --- inputs --------------------------------------------------------------------------------------
def load_lock(repo: Path) -> dict:
    """The out-of-time lock, checked to be the complete one-shot run this decision rests on."""
    lock = read_json(repo, LOCK_PATH)
    if lock.get("artifact") != "out_of_time_lock":
        raise ValueError(f"{LOCK_PATH} is not an out-of-time lock")
    if lock["blocked_months"]:
        raise ValueError(f"months were blocked in the lock: {[b['month'] for b in lock['blocked_months']]}")
    if lock["decision"]["months"] != list(config.TEST_MONTHS):
        raise ValueError("the lock does not cover the five registered test months")
    return lock


def load_panel(repo: Path) -> pd.DataFrame:
    """The stacked 2025 panel, checked to hold all twelve months and the expected columns."""
    panel = pd.read_csv(repo / STACKED_PANEL, dtype={config.GROUP_COLUMN: str, "reference_month": str})
    missing = [c for c in PANEL_COLUMNS if c not in panel.columns]
    if missing:
        raise ValueError(f"{STACKED_PANEL} lacks the columns {missing}")
    if sorted(panel["reference_month"].unique()) != list(config.SEASONALITY_MONTHS):
        raise ValueError(f"{STACKED_PANEL} does not hold exactly the twelve months of 2025")
    return panel


def panel_hashes(repo: Path) -> dict:
    """sha256 of the stacked panel and of every month file it was stacked from."""
    hashes = {"stacked": {"path": str(STACKED_PANEL), "sha256_lf": sha256_lf(repo / STACKED_PANEL)}, "months": {}}
    for month in config.SEASONALITY_MONTHS:
        path = PANEL_DIR / MONTH_FILE.format(month=month)
        hashes["months"][month] = {"path": str(path), "sha256_lf": sha256_lf(repo / path)}
    return hashes


# --- the operational model -----------------------------------------------------------------------
def fit_operational(panel: pd.DataFrame) -> scoring.RateTable:
    """The selected estimator refit on every 2025 row, all municipalities, through the one scoring path."""
    return scoring.fit_rate_table(panel, model_version=OPERATIONAL_VERSION, operational=True)


def load_operational_table(repo: Path) -> scoring.RateTable:
    """The committed operational rate table, read back as a `scoring.RateTable` without refitting, so a fresh month is scored by the exact table the prediction base used. This is the read side of `operational_table_payload`: it rebuilds the object `scoring.predict` expects and raises if the file is not the operational table this module wrote."""
    payload = read_json(repo, OPERATIONAL_TABLE)
    declared = {"artifact": ("operational_rate_table_2025", payload.get("artifact")), "model_id": (config.BENCHMARK, payload.get("model_id")),
                "prediction_origin": (OPERATIONAL_ORIGIN, payload.get("prediction_origin")), "model_version": (OPERATIONAL_VERSION, payload.get("model_version")),
                "stratum_keys": (list(scoring.STRATUM_KEYS), list(payload.get("stratum_keys", [])))}
    drifted = {name: {"expected": expected, "found": found} for name, (expected, found) in declared.items() if expected != found}
    if drifted:
        raise ValueError(f"{OPERATIONAL_TABLE} is not the operational rate table: {drifted}")
    if not payload.get("strata"):
        raise ValueError(f"{OPERATIONAL_TABLE} holds no strata")
    if "fallback_rate_per_1000" not in payload:
        raise ValueError(f"{OPERATIONAL_TABLE} lacks the fallback rate")

    strata = pd.DataFrame(payload["strata"])
    required = [*scoring.STRATUM_KEYS, "rate_per_1000", "training_rows", "training_exposure"]
    missing = [column for column in required if column not in strata.columns]
    if missing:
        raise ValueError(f"{OPERATIONAL_TABLE} strata lack the columns {missing}")
    indexed = strata.set_index(scoring.STRATUM_KEYS)
    if indexed.index.has_duplicates:
        raise ValueError(f"{OPERATIONAL_TABLE} repeats a stratum")
    support = indexed[["training_rows", "training_exposure"]].rename(columns={"training_rows": "n_rows", "training_exposure": "exposure"})
    return scoring.RateTable(rates=indexed["rate_per_1000"].astype(float), support=support, fallback_rate=float(payload["fallback_rate_per_1000"]), model_version=str(payload["model_version"]), operational=True)


def operational_table_payload(table: scoring.RateTable, panel: pd.DataFrame, hashes: dict) -> dict:
    """Aggregated rates only: one rate per state x service x age bucket x sex stratum, never a row of data."""
    strata = table.rates.rename("rate_per_1000").reset_index().merge(table.support.reset_index(), on=scoring.STRATUM_KEYS)
    strata = strata.rename(columns={"n_rows": "training_rows", "exposure": "training_exposure"})
    return {
        "artifact": "operational_rate_table_2025",
        "model_id": config.BENCHMARK,
        "model_version": OPERATIONAL_VERSION,
        "prediction_origin": OPERATIONAL_ORIGIN,
        "status": "in-sample by construction: fit on every 2025 row, all municipalities. For the prediction base and the dashboard only; never quoted as independent evidence.",
        "fit": {"months": list(config.SEASONALITY_MONTHS), "rows": int(len(panel)),
                "municipalities": int(panel[config.GROUP_COLUMN].nunique()), "sealed_rows_included": True},
        "stratum_keys": list(scoring.STRATUM_KEYS),
        "fallback_rate_per_1000": float(table.fallback_rate),
        "fallback_rule": "a stratum the table never saw gets the unweighted mean of the table's stratum rates (the Artifact 7 fallback)",
        "strata": strata.round({"rate_per_1000": 12, "training_exposure": 6}).to_dict("records"),
        "panel": hashes,
    }


def score_operational(panel: pd.DataFrame, table: scoring.RateTable) -> pd.DataFrame:
    """Every panel row scored by the operational table, with the scoring contract's columns."""
    scored = scoring.predict(panel, table, OPERATIONAL_ORIGIN)
    base = pd.DataFrame({
        "period": panel["reference_month"].str[:4] + "-" + panel["reference_month"].str[4:],
        "reference_month": panel["reference_month"].to_numpy(),
        "municipality_code": panel[config.GROUP_COLUMN].to_numpy(),
        "state": panel[config.STATE_COLUMN].to_numpy(),
        "service": panel["category"].to_numpy(),
        "age_bucket": panel["age_bucket"].to_numpy(),
        "sex": panel["SEXO"].to_numpy(),
        "exposure_active_beneficiaries": panel[config.EXPOSURE_COLUMN].to_numpy(),
        "observed_claim_count": panel["claim_count"].to_numpy(),
        "observed_rate_per_1000": panel[config.TARGET_COLUMN].to_numpy(),
    }, index=panel.index)
    return pd.concat([base, scored.drop(columns=["model_version"], errors="ignore"), pd.Series(OPERATIONAL_VERSION, index=panel.index, name="model_version"),
                      pd.Series(config.BENCHMARK, index=panel.index, name="model_id")], axis=1)


def check_operational(panel: pd.DataFrame, table: scoring.RateTable, base: pd.DataFrame) -> dict:
    """Invariants of the operational scoring; raises on any violation. Nothing here is a model metric."""
    keys = [config.STATE_COLUMN, "category", "age_bucket", "SEXO"]
    predictions = base[["predicted_rate_per_1000", "predicted_expected_events"]].to_numpy(dtype=float)
    if len(base) != len(panel) or not np.isfinite(predictions).all():
        raise AssertionError("the operational base does not cover every panel row with finite predictions")
    if (base["prediction_origin"] != OPERATIONAL_ORIGIN).any():
        raise AssertionError("every operational row must carry prediction_origin OPERATIONAL")
    if base.duplicated(["reference_month", "municipality_code", "service", "age_bucket", "sex"]).any():
        raise AssertionError("the operational base repeats a month, municipality, service, age bucket and sex cell")
    if not np.allclose(base["predicted_expected_events"], base["predicted_rate_per_1000"] / 1000 * base["exposure_active_beneficiaries"]):
        raise AssertionError("predicted_expected_events must equal predicted_rate_per_1000 / 1000 x exposure")
    # A rate table is the exposure-weighted mean rate of its stratum, so over the rows it was fit on the
    # expected events of every stratum add up to that stratum's observed claims exactly.
    names = ["state", "service", "age_bucket", "sex"]
    predicted = base.groupby(names)["predicted_expected_events"].sum().rename("predicted")
    observed = panel.groupby(keys)["claim_count"].sum().rename("observed")
    observed.index = observed.index.set_names(names)  # same key names, so the join below matches cells by value
    joined = pd.concat([predicted, observed], axis=1)
    if joined.isna().any().any():
        raise AssertionError("the predicted and observed strata do not cover the same cells")
    gap = float((joined["predicted"] - joined["observed"]).abs().max())
    if gap > CONSERVATION_TOLERANCE:
        raise AssertionError(f"conservation fails: a stratum's expected events differ from its observed claims by {gap}")
    refit = fit_operational(panel)
    if not refit.rates.equals(table.rates):
        raise AssertionError("refitting the operational table gives a different table")
    unseen = int((base["fallback_level"] != scoring.FALLBACK_STRATUM).sum())
    return {"rows": int(len(base)), "strata": int(len(table.rates)), "max_stratum_conservation_gap": gap,
            "refit_identical": True, "table_mean_fallback_rows": unseen, "total_expected_events": float(base["predicted_expected_events"].sum()),
            "total_observed_claims": int(panel["claim_count"].sum())}


# --- the decision --------------------------------------------------------------------------------
def _lookup(results: list[dict], candidate: str, month: str, metric: str, population: str = "all", service: str = "all") -> float:
    for row in results:
        if (row["candidate"], row["month"], row["metric"], row["population"], row["service"]) == (candidate, month, metric, population, service):
            return float(row["value"])
    raise KeyError((candidate, month, metric, population, service))


def decision_payload(lock: dict, art7_rule: dict, art7_sealed: dict, operational: dict, checks: dict) -> dict:
    """The final-model decision record: values come from the lock and the frozen Artifact 7 files, never recomputed."""
    decision, results, selected = lock["decision"], lock["results"], lock["decision"]["selected"]
    reference = decision["reference"]
    months = decision["months"]
    secondary = {m: _lookup(results, reference, "pooled", m) for m in config.SECONDARY_METRICS}
    sealed = art7_sealed["sealed_metrics"][reference]
    reported = lock["reported_not_deciding"]
    volume_all = {r["month"]: round(r["ratio_to_reference"], 4) for r in reported["volume_diagnostics"]["rows"] if r["state"] == "ALL"}
    return {
        "artifact": "final_model_decision_art8",
        "issue": ISSUE,
        "inputs": {"lock_issue": lock["issue"], "preregistration_issue": "#188"},
        "decision": {
            "selected_estimator": selected,
            "model_id": config.BENCHMARK,
            "rule": "the pre-registered one-shot out-of-time rule, applied once by scripts/evaluate_out_of_time_once.py",
            "margin": decision["margin"],
            "required_wins": decision["required_wins"],
            "months": months,
            "reason": decision["reason"],
            "lock": {"path": str(LOCK_PATH), "sha256_lf": None, "created_utc": lock["created_utc"], "git_commit": lock["git"]["commit"]},
            "challengers": decision["challengers"],
        },
        "evaluation_version": {
            "model_version": config.FIT_MONTH,
            "fit": f"stratified rate table fit on the {lock['fit']['rows']:,} July 2025 development rows ({lock['fit']['municipalities']} municipalities); frozen; nothing is refit or tuned on any later month",
            "evidence_kept_apart": {
                "development_out_of_fold": {
                    "source": f"{config.DECISION_RULE_PATH} (Artifact 7)",
                    "exposure_weighted_mae": art7_rule["benchmark_development_cv_test_mae"],
                    "fold_std": art7_rule["benchmark_development_cv_mae_std"],
                    "reads_as": "development, municipality-grouped folds; the margin 0.1 x this std chose the out-of-time bar",
                },
                "sealed_municipality_holdout": {
                    "source": f"{config.SEALED_LOCK_PATH} (Artifact 7)",
                    "exposure_weighted_mae": sealed["sealed_exposure_weighted_mae"],
                    "event_count_mae": sealed["sealed_event_count_mae"],
                    "reads_as": "consumed once in Artifact 7; it did not choose this model and cannot be scored again",
                },
                "out_of_time_aug_dec_2025": {
                    "source": str(LOCK_PATH),
                    "exposure_weighted_mae_pooled": decision["reference_pooled"],
                    "exposure_weighted_mae_by_month": {m: _lookup(results, reference, m, config.PRIMARY_METRIC) for m in months},
                    "secondary_pooled": secondary,
                    "reads_as": "the one-shot test the final choice rests on; all municipalities, pooled over the five months",
                },
            },
        },
        "operational_version": {
            "model_version": OPERATIONAL_VERSION,
            "prediction_origin": OPERATIONAL_ORIGIN,
            "fit": f"the same estimator refit on all {operational['fit']['rows']:,} rows of the twelve 2025 months, all {operational['fit']['municipalities']} municipalities, through scoring.fit_rate_table(operational=True)",
            "table": str(OPERATIONAL_TABLE),
            "prediction_base": {"path": str(OPERATIONAL_BASE), "git_ignored": True, "checks": checks},
            "never_quoted_as_evidence": True,
            "reads_as": "in-sample by construction; no operational performance metric is computed or reported (the predicted and observed totals are invariant output, not evidence)",
        },
        "reported_not_deciding": {
            "aug_oct_sensitivity_selected": reported["sensitivity"]["decision"]["selected"],
            "aug_oct_months": reported["sensitivity"]["months"],
            "volume_flagged_state_months": int(sum(1 for r in reported["volume_diagnostics"]["rows"] if r["flagged"])),
            "volume_ratio_to_aug_oct_all_states": volume_all,
        },
        "limitations": [
            "The target is a claims-based utilization proxy, not a count of patients.",
            "November and December 2025 look partly incomplete: the all-states claim volume is "
            f"{volume_all.get('202511')} and {volume_all.get('202512')} of the Aug-Oct average. They stay in the registered decision and in the operational fit; the Aug-Oct sensitivity analysis, which was chosen after that drop was seen, selects the same model and is not independent confirmation.",
            "One year of one source (ANS TISS): no stable seasonal law is claimed, and nothing beyond the North Region or beyond December 2025.",
            "No tuned or automatic challenger beat the transparent rate table, so the estimate is a lookup of observed rates by state, service, age bucket and sex.",
        ],
    }


def render_markdown(payload: dict) -> str:
    d, e, o = payload["decision"], payload["evaluation_version"]["evidence_kept_apart"], payload["operational_version"]
    oot = e["out_of_time_aug_dec_2025"]
    lines = [
        "# Final model decision (Artifact 8)",
        "",
        f"**Selected estimator: the stratified-rate benchmark** (`{d['model_id']}`). It is the final model by the pre-registered one-shot out-of-time test, "
        f"applied once to August to December 2025. {d['reason'][0].upper() + d['reason'][1:]}.",
        "",
        "## The decision rule and how each challenger fared",
        "",
        f"A challenger replaces the table only if its pooled exposure-weighted MAE is lower by more than {d['margin']:.6f} and it is strictly lower in at least "
        f"{d['required_wins']} of {len(d['months'])} months.",
        "",
        "| Challenger | Pooled MAE | Improvement over the table | Months won | Margin met | Wins met |",
        "|---|---:|---:|---:|:---:|:---:|",
    ]
    for name, c in sorted(d["challengers"].items(), key=lambda kv: kv[1]["pooled"]):
        lines.append(f"| {name} | {c['pooled']:.4f} | {c['improvement']:+.4f} | {c['months_won']} of {len(d['months'])} | "
                     f"{'yes' if c['margin_ok'] else 'no'} | {'yes' if c['wins_ok'] else 'no'} |")
    lines += [
        f"| **stratified_rate_benchmark (table)** | **{oot['exposure_weighted_mae_pooled']:.4f}** | reference | reference | | |",
        "",
        "A negative improvement means the challenger is worse than the table.",
        "",
        "## Evidence, kept apart",
        "",
        "The three numbers below answer different questions and must not be mixed.",
        "",
        "| Evidence | Exposure-weighted MAE | What it is |",
        "|---|---:|---|",
        f"| Development, out of fold (Artifact 7) | {e['development_out_of_fold']['exposure_weighted_mae']:.4f} (fold std {e['development_out_of_fold']['fold_std']:.4f}) | Municipality-grouped folds on the July development rows. |",
        f"| Sealed municipality holdout (Artifact 7) | {e['sealed_municipality_holdout']['exposure_weighted_mae']:.4f} | Consumed once; it did not choose this model and cannot be scored again. |",
        f"| Out of time, Aug-Dec 2025 (pooled) | {oot['exposure_weighted_mae_pooled']:.4f} | The one-shot test this decision rests on. |",
        "",
        "Out of time, by month: " + ", ".join(f"{m} {v:.4f}" for m, v in oot["exposure_weighted_mae_by_month"].items()) + ".",
        "",
        "## Evaluation version and operational version",
        "",
        f"- **Evaluation version (`{payload['evaluation_version']['model_version']}`)**: {payload['evaluation_version']['fit']}.",
        f"- **Operational version (`{o['model_version']}`, origin `{o['prediction_origin']}`)**: {o['fit']}. Its rates are in `{o['table']}` and its prediction base is `{o['prediction_base']['path']}` (git-ignored). "
        "It is in-sample by construction and is never quoted as evidence; no operational performance metric is reported.",
        "",
        "## Reported next to the decision, not deciding",
        "",
        f"- The Aug-Oct sensitivity analysis selects `{payload['reported_not_deciding']['aug_oct_sensitivity_selected']}` as well. "
        "That window was chosen after the November and December volume drop was seen, so this is not independent confirmation.",
        f"- The volume diagnostic flags {payload['reported_not_deciding']['volume_flagged_state_months']} state-months below 0.8 of their Aug-Oct average.",
        "",
        "## Limitations",
        "",
    ]
    lines += [f"- {text}" for text in payload["limitations"]]
    lines += ["", "## Reproduce", "", "`pixi run build-final-decision` reads the lock and the frozen Artifact 7 files and rescores nothing; the lock itself was written once by `pixi run evaluate-out-of-time`.", ""]
    return "\n".join(lines)


# --- run -----------------------------------------------------------------------------------------
def build(repo: Path) -> dict:
    lock = load_lock(repo)
    panel = load_panel(repo)
    hashes = panel_hashes(repo)
    table = fit_operational(panel)
    operational = operational_table_payload(table, panel, hashes)
    base = score_operational(panel, table)
    checks = check_operational(panel, table, base)

    base_path = repo / OPERATIONAL_BASE
    base_path.parent.mkdir(parents=True, exist_ok=True)
    base.to_csv(base_path, index=False, lineterminator="\n")
    payload = decision_payload(lock, read_json(repo, config.DECISION_RULE_PATH), read_json(repo, config.SEALED_LOCK_PATH),
                               operational, checks)
    payload["decision"]["lock"]["sha256_lf"] = sha256_lf(repo / LOCK_PATH)
    # Nothing time-dependent or unverifiable is written to the committed record: the lock's own timestamp is in
    # decision.lock, and the hash and time of this local build go to a git-ignored log beside the csv.
    pd.DataFrame({"key": ["sha256_lf", "built_utc", "rows"],
                  "value": [sha256_lf(base_path), datetime.now(timezone.utc).isoformat(timespec="seconds"), len(base)]}
                 ).to_csv(repo / OPERATIONAL_BUILD_LOG, index=False, lineterminator="\n")

    (repo / OPERATIONAL_TABLE).write_text(json.dumps(operational, indent=2) + "\n", encoding="utf-8")
    (repo / DECISION_JSON).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (repo / DECISION_MD).write_text(render_markdown(payload), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=config.REPO_ROOT)
    args = parser.parse_args()
    repo = args.repo.resolve()
    payload = build(repo)
    checks = payload["operational_version"]["prediction_base"]["checks"]
    print(f"Selected estimator: {payload['decision']['selected_estimator']} (out-of-time pooled MAE "
          f"{payload['evaluation_version']['evidence_kept_apart']['out_of_time_aug_dec_2025']['exposure_weighted_mae_pooled']:.4f})")
    print(f"Operational table: {checks['strata']} strata, {checks['rows']:,} rows scored, max stratum conservation gap {checks['max_stratum_conservation_gap']:.2e}")
    for path in (DECISION_JSON, DECISION_MD, OPERATIONAL_TABLE, OPERATIONAL_BASE, OPERATIONAL_BUILD_LOG):
        print(f"  -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
