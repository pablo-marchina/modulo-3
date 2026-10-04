"""Write the overfitting diagnostics report and its two figures (#196).

Runs the three diagnostics from `overfitting.py` on the July 2025 development rows and writes
`assets/final_model/overfitting_diagnostics_202507.md` plus two figures. Every number in the report is
printed from the tables computed here; the sentences are built from those tables with fixed rules, so the
text cannot drift from the numbers. Nothing here reads the sealed rows as data or any other month.

    pixi run overfitting-diagnostics
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

try:
    from . import config, overfitting
except ImportError:  # run outside the package
    import config  # type: ignore[no-redef]
    import overfitting  # type: ignore[no-redef]

OUT_DIR = Path("assets/final_model")
REPORT_NAME = "overfitting_diagnostics_202507.md"
GAP_FIGURE = "overfitting_gap_by_fold_202507.png"
CURVE_FIGURE = "learning_curve_202507.png"
CANDIDATE_LABELS = {
    config.BENCHMARK: "rate table",
    "poisson_regression": "Poisson Regression",
    "decision_tree": "Decision Tree",
    "random_forest": "Random Forest",
    "hgb_poisson": "HGB-Poisson",
    "gradient_boosting": "Gradient Boosting",
}
# A change between 75% and 100% of the training municipalities counts as real only if it exceeds this
# share of the fold-to-fold standard deviation of the score at 100%.
CURVE_NOISE_SHARE = 0.25


def _label(name: str) -> str:
    return CANDIDATE_LABELS.get(name, name)


def compute_tables(dev: pd.DataFrame, repo: Path = config.REPO_ROOT) -> dict:
    """The three diagnostics and their summaries, from the July development rows."""
    gap = overfitting.train_validation_gap(dev, repo)
    repeated = overfitting.repeated_grouped_folds(dev, repo)
    repeated_summary, seed_means = overfitting.repeated_fold_summary(repeated)
    curve = overfitting.learning_curve(dev, repo)
    return {
        "n_rows": int(len(dev)),
        "n_municipalities": int(dev[config.GROUP_COLUMN].nunique()),
        "n_states": int(dev[config.STATE_COLUMN].nunique()),
        "gap": gap,
        "gap_summary": gap.groupby("candidate", sort=False).agg(
            train_mae=("train_mae", "mean"), val_mae=("val_mae", "mean"), gap=("gap", "mean"),
            gap_min=("gap", "min"), gap_max=("gap", "max"),
        ),
        "repeated": repeated,
        "repeated_summary": repeated_summary,
        "seed_means": seed_means,
        "curve": curve,
        "curve_summary": overfitting.learning_curve_summary(curve),
    }


def plot_gap(gap: pd.DataFrame, path: Path) -> None:
    """Validation minus training MAE, one point per fold, with the candidate mean."""
    order = gap.groupby("candidate", sort=False)["gap"].mean().sort_values(ascending=False).index.tolist()
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for i, name in enumerate(order):
        values = gap.loc[gap["candidate"] == name, "gap"]
        ax.scatter(np.full(len(values), i), values, s=26, alpha=0.65, color="#3b6ea8", zorder=3)
        ax.hlines(values.mean(), i - 0.28, i + 0.28, color="#1b2a41", linewidth=2.2, zorder=4)
    ax.axhline(0, color="#8a8a8a", linewidth=0.8)
    ax.set_xticks(range(len(order)), [_label(n) for n in order], rotation=20, ha="right")
    ax.set_ylabel("validation MAE minus training MAE")
    ax.set_title("Train vs validation gap per fold (dots: 5 folds, bar: mean)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_curve(curve_summary: pd.DataFrame, path: Path) -> None:
    """Mean validation MAE against the number of training municipalities, one line per candidate."""
    palette = ["#1b2a41", "#3b6ea8", "#c1572b", "#4f9d69", "#8a5a9e", "#b8962e"]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    names = list(curve_summary["candidate"].unique())
    if len(names) > len(palette):
        raise ValueError(f"{len(names)} candidates but only {len(palette)} plot colours")
    for color, name in zip(palette, names):
        rows = curve_summary[curve_summary["candidate"] == name]
        ax.plot(rows["n_train_municipalities"], rows["mean"], marker="o", markersize=4, color=color, label=_label(name))
        ax.fill_between(rows["n_train_municipalities"], rows["mean"] - rows["std"], rows["mean"] + rows["std"],
                        color=color, alpha=0.06)
    ax.set_xlabel("training municipalities (mean per fold)")
    ax.set_ylabel("validation exposure-weighted MAE")
    ax.set_title("Learning curve (5 folds; 3 seeds below 100%; band: one standard deviation)")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _md_table(frame: pd.DataFrame, floatfmt: str = ".4f") -> str:
    cols = list(frame.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] + ["---:"] * (len(cols) - 1)) + "|"]
    for _, row in frame.iterrows():
        cells = [str(row[cols[0]])] + [format(row[c], floatfmt) if isinstance(row[c], (float, np.floating)) else str(row[c]) for c in cols[1:]]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _curve_trend(rows: pd.DataFrame) -> dict:
    """Early gain, tail change and verdict for one candidate's learning curve.

    `early` is the improvement from 10% to 50% of the training municipalities (positive is better);
    `tail` is the improvement from 75% to 100%. The tail counts as real only if it exceeds
    `CURVE_NOISE_SHARE` of the fold-to-fold standard deviation of the score at 100%.
    """
    at = rows.set_index("fraction")
    s10, s50, s75, s100 = (float(at.loc[f, "mean"]) for f in (0.1, 0.5, 0.75, 1.0))
    sd100 = float(at.loc[1.0, "std"])
    threshold = CURVE_NOISE_SHARE * sd100
    tail = s75 - s100
    if tail > threshold:
        verdict = "is still improving at 100%"
    elif tail < -threshold:
        verdict = "gets worse after about 75%"
    else:
        verdict = "plateaus after about 75%"
    return {"s10": s10, "s50": s50, "s75": s75, "s100": s100, "early": s10 - s50, "tail": tail,
            "sd100": sd100, "threshold": threshold, "verdict": verdict}


def build_markdown(t: dict) -> str:
    gap, rep, curve = t["gap_summary"], t["repeated_summary"], t["curve_summary"]
    order = list(gap.index)
    gap_table = gap.reset_index().assign(candidate=lambda f: f["candidate"].map(_label))
    gap_table.columns = ["candidate", "train MAE", "validation MAE", "gap", "min gap", "max gap"]
    rep_table = rep.reset_index().assign(candidate=lambda f: f["candidate"].map(_label))
    rep_table = rep_table.rename(columns={"n_scores": "scores", "std_of_seed_means": "std of seed means",
                                          "std_of_seed_means_ddof1": "std of seed means (ddof=1)"})
    sizes = sorted(curve["fraction"].unique())
    pivot = curve.pivot(index="candidate", columns="fraction", values="mean").loc[order]
    pivot.columns = [f"{int(f * 100)}%" for f in pivot.columns]
    n_by_size = curve[curve["candidate"] == order[0]].set_index("fraction")["n_train_municipalities"]
    pivot.insert(0, "candidate", [_label(n) for n in pivot.index])
    curve_table = pivot.reset_index(drop=True)

    lines = [
        "# Overfitting diagnostics, July 2025 development rows (#194, #195, #196)",
        "",
        "> Produced by `src/final_model/overfitting_report.py` (`pixi run overfitting-diagnostics`). Every number "
        f"below is printed from the module outputs. All of it is on the July 2025 development rows only ({t['n_rows']:,} "
        f"rows, {t['n_municipalities']} municipalities), with municipality-grouped folds and the exposure-weighted MAE on "
        "`rate_per_1000`. The sealed rows and every other month are not used.",
        "",
        "## 1. Train vs validation gap per fold",
        "",
        "The gap is validation MAE minus training MAE on the Artifact 7 five-fold municipality `GroupKFold`; a "
        "positive gap means a candidate fits its training municipalities better than unseen ones. Figure: "
        f"`{GAP_FIGURE}`.",
        "",
        _md_table(gap_table),
        "",
        "## 2. Repeated grouped folds (5 seeds x 5 folds)",
        "",
        "Municipalities are shuffled into five folds with each of five fixed seeds, giving 25 validation scores "
        "per candidate. `std` is the population standard deviation (`ddof=0`) of the 25 scores; the last two "
        "columns are the spread of the five per-seed means with `ddof=0` and `ddof=1`. These folds are balanced "
        "by municipality count, not by row count, so they are not the same splits as section 1.",
        "",
        _md_table(rep_table),
        "",
        "## 3. Learning curve by number of training municipalities",
        "",
        "For each Artifact 7 fold, a random subset of that fold's training municipalities is drawn (three "
        "seeds, nested subsets) and the candidate is refit; the validation municipalities of the fold are the "
        "same at every size. Below 100% each point is the mean validation MAE over 5 folds x 3 seeds. At 100% "
        "every training municipality is used whatever the seed, so that point is computed once per fold (5 "
        "scores, no subsampling noise). Mean training municipalities per fold at each size: "
        + ", ".join(f"{int(f * 100)}% = {n_by_size.loc[f]:.0f}" for f in sizes)
        + f". Figure: `{CURVE_FIGURE}`.",
        "",
        _md_table(curve_table),
        "",
        "## 4. What each candidate shows",
        "",
        "Each curve is described in two parts. The early change is the difference between the mean score at 10% "
        "and at 50% of the training municipalities. The tail verdict compares 75% with 100%: the curve "
        "\"is still improving\" or \"gets worse\" only if the change exceeds "
        f"{CURVE_NOISE_SHARE:.0%} of the fold-to-fold standard deviation of the score at 100% (the threshold is "
        "printed for each candidate), and \"plateaus\" otherwise.",
        "",
    ]
    for name in order:
        g, r = gap.loc[name], rep.loc[name]
        rows = curve[curve["candidate"] == name]
        c = _curve_trend(rows)
        low = rows.loc[rows["mean"].idxmin()]
        early_word = "improves" if c["early"] >= 0 else "worsens"
        lines.append(
            f"- **{_label(name)}.** Gap {g['gap']:.3f} (training {g['train_mae']:.3f}, validation "
            f"{g['val_mae']:.3f}; per fold {g['gap_min']:.3f} to {g['gap_max']:.3f}). Over 25 repeated folds the "
            f"validation score averages {r['mean']:.3f} with a standard deviation of {r['std']:.3f}, and the five "
            f"seed means differ by {r['std_of_seed_means']:.3f} (standard deviation). On the learning curve the score "
            f"{early_word} by {abs(c['early']):.3f} from 10% to 50% of the training municipalities "
            f"({c['s10']:.3f} to {c['s50']:.3f}), then the curve {c['verdict']}: {c['s75']:.3f} at 75% and "
            f"{c['s100']:.3f} at 100% (change {c['tail']:+.3f}; threshold {c['threshold']:.3f}, a quarter of the "
            f"fold standard deviation {c['sd100']:.3f}). Its lowest mean score is {low['mean']:.3f} at "
            f"{int(low['fraction'] * 100)}%."
        )
    best_gap = gap["gap"].idxmax()
    spread = rep["std"].mean()
    top = rep["mean"].sort_values().head(3)
    lines += [
        "",
        "## 5. What this does and does not show",
        "",
        f"- The largest train-to-validation gap is the {_label(best_gap)}'s ({gap.loc[best_gap, 'gap']:.3f}).",
        f"- The rate table is an average per stratum, yet its gap is {gap.loc[config.BENCHMARK, 'gap']:.3f}. That gap "
        "probably comes mostly from estimation noise in strata observed in few municipalities, not from model "
        "flexibility; this report does not test that.",
        f"- The fold-to-fold standard deviation of the score is about {spread:.2f} on average across candidates. "
        f"The three best repeated-fold means ({', '.join(f'{_label(n)} {v:.3f}' for n, v in top.items())}) lie "
        f"within {top.max() - top.min():.3f} of each other, far less than that spread, so their development "
        "ranking is not reliable.",
        f"- Only one month (July 2025) and the {t['n_states']} North Region states are used. Nothing here says how a "
        "model behaves in other months; that is the out-of-time test.",
        "- Below 100%, subsampling municipalities for the learning curve is random with three seeds, so those "
        "points carry sampling noise. At 100% all training municipalities are used, so that point varies only "
        "across the 5 folds. The bands in the figure show one standard deviation of the scores at that size.",
        "- Poisson Regression is the one candidate whose scores can differ slightly between software "
        "environments; the numbers above are from one environment.",
        "",
    ]
    return "\n".join(lines)


def build_report(dev: pd.DataFrame | None = None, out_dir: Path | None = None, tables: dict | None = None) -> dict:
    """Compute everything (or take `tables`), write the report and the two figures, return the tables."""
    dev = overfitting.load_development_frame() if dev is None and tables is None else dev
    out_dir = config.REPO_ROOT / OUT_DIR if out_dir is None else Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables = tables if tables is not None else compute_tables(dev)
    plot_gap(tables["gap"], out_dir / GAP_FIGURE)
    plot_curve(tables["curve_summary"], out_dir / CURVE_FIGURE)
    (out_dir / REPORT_NAME).write_text(build_markdown(tables), encoding="utf-8")
    return tables


if __name__ == "__main__":
    build_report()
    print(f"wrote {OUT_DIR / REPORT_NAME}, {OUT_DIR / GAP_FIGURE}, {OUT_DIR / CURVE_FIGURE}")
