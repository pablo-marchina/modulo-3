#!/usr/bin/env python3
"""Synchronize H2 narrative with the current region_comparison_202507.csv.

Run after re-executing `2_data_pipeline.ipynb` (which now refuses stale/untracked CONS) and
`5_hypotheses.ipynb`. This updates only static narrative that embeds H2 numbers; code-cell outputs
and the H2 figure come from the executed notebooks themselves.

By default it writes nothing: it recomputes the numbers and fails when the committed narrative,
notebook markdown or artifact no longer agree with them, so it can run as a check. Pass `--write`
to apply the synchronization.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

NORTH_STATES = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]
OTHER_STATES = ["BA", "GO", "MG", "RS"]


def metrics(repo: Path) -> dict:
    path = repo / "data/interim/region_comparison_202507.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing {path}; re-run notebooks/2_data_pipeline.ipynb first")
    rates = pd.read_csv(path)
    expected = NORTH_STATES + OTHER_STATES
    if rates["uf"].tolist() != expected:
        raise AssertionError(f"Unexpected H2 state order/scope: {rates['uf'].tolist()} != {expected}")

    north = rates[rates["region"] == "North"]
    other = rates[rates["region"] == "Other (sample)"]
    nm, nt = int(north["matched"].sum()), int(north["total_cons"].sum())
    om, ot = int(other["matched"].sum()), int(other["total_cons"].sum())
    nr = 100 * nm / nt
    orate = 100 * om / ot
    gap = orate / nr
    table = np.array([[nm, nt - nm], [om, ot - om]])
    chi2, p, _, _ = stats.chi2_contingency(table)
    n = int(table.sum())
    v = float(np.sqrt((chi2 / n) / (min(table.shape) - 1)))
    incidence_north = 27.73
    incidence_other = float(np.mean([42.11, 47.31, 52.83, 41.06]))
    incidence_gap = incidence_other / incidence_north
    return {
        "rates": rates,
        "north_matched": nm, "north_total": nt, "north_rate": nr,
        "other_matched": om, "other_total": ot, "other_rate": orate,
        "claims_gap": gap, "chi2": float(chi2), "p": float(p), "n": n, "cramers_v": v,
        "incidence_north": incidence_north, "incidence_other": incidence_other,
        "incidence_gap": incidence_gap,
    }


_SUPERSCRIPT = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def p_text(p: float) -> str:
    if p <= 0:
        return "< 1 × 10" + "-300".translate(_SUPERSCRIPT)

    mantissa, exponent = f"{p:.2e}".split("e")
    exponent_text = str(int(exponent)).translate(_SUPERSCRIPT)
    return f"{mantissa} × 10{exponent_text}"


def cell28_text(m: dict) -> str:
    rates = m["rates"].set_index("uf")
    pooled = m["other_rate"]
    comp = rates.loc[OTHER_STATES, "rate_pct"]
    north = rates.loc[NORTH_STATES, "rate_pct"]
    below_pooled = [uf for uf in NORTH_STATES if north[uf] < pooled]
    above_pooled = [uf for uf in NORTH_STATES if north[uf] >= pooled]
    comp_min_uf, comp_max_uf = comp.idxmin(), comp.idxmax()
    comp_min, comp_max = float(comp.min()), float(comp.max())
    below_all = [uf for uf in NORTH_STATES if north[uf] < comp_min]
    not_below_all = [uf for uf in NORTH_STATES if north[uf] >= comp_min]
    def names(xs): return ", ".join(xs) if xs else "none"
    return f"""**Finding:** North Region's pooled rate of breast-cancer-journey claims (per total AMBULATORIAL
consultation volume) is lower than the four-state comparison sample's pooled rate — a
{m['claims_gap']:.2f}x gap ({m['north_rate']:.2f}% vs. {m['other_rate']:.2f}%). Individually,
{len(below_pooled)} of seven North Region states fall below the **pooled** comparison rate
({m['other_rate']:.2f}%); the states at or above it are {names(above_pooled)}. Across individual
comparison states, rates span {comp_min:.2f}% ({comp_min_uf}) to {comp_max:.2f}% ({comp_max_uf}).
{len(below_all)} North states ({names(below_all)}) fall below every comparison state's rate, while
{names(not_below_all)} exceed at least the lowest comparison state. The category mix (screening
versus other categories) continues to show screening dominance across every state, North Region
and comparison alike, indicating that the gap is in overall claim volume rather than in which
stage of the journey is captured.

**Interpretation:** this observation is consistent with the demand estimation problem this project
addresses — a lower observed claim rate could reflect genuinely lower underlying demand, or it
could reflect access barriers (fewer specialists and imaging centers in North Region) suppressing
demand that exists but is not captured in claims data. This comparison alone cannot distinguish
between these explanations. Section 6.1 cross-checks against official incidence estimates, which
helps separate the two and substantially qualifies the \"hidden demand\" interpretation.
"""


def cell31_text(m: dict) -> str:
    relation = "smaller" if m["claims_gap"] < m["incidence_gap"] else "larger"
    return f"""**This finding qualifies rather than refutes the \"hidden demand\" interpretation proposed in
Section 6.** North Region's age-adjusted breast cancer incidence is genuinely lower than every
other region (27.73 versus 41–53 per 100,000 women, a gap of approximately 1.5–1.9x, averaging
{m['incidence_gap']:.2f}x) according to INCA's official estimate — an independent source, not the
claims data used elsewhere in this analysis — indicating that the lower observed burden in North
Region is at least partly attributable to genuinely lower incidence, not solely to under-detection.

The comparison that matters most is that the **observed-claims gap ({m['claims_gap']:.2f}x,
Section 6) is {relation} than the incidence gap ({m['incidence_gap']:.2f}x, here)**. These two gaps
come from different denominators and data-generating processes, so their magnitudes are not
rigorously comparable; the comparison is contextual rather than a formal residual-demand test.
What is well-supported is the direction: North Region has both lower observed claims and lower
estimated true incidence than the comparison regions. What is not established is whether the gap
between them represents additional hidden demand beyond epidemiological differences. Both points
should inform hypothesis formulation and the accompanying documentation.
"""


def _notebook_bytes(nb: dict) -> str:
    return json.dumps(nb, ensure_ascii=False, indent=1) + "\n"


def plan_notebook_markdown(repo: Path, m: dict) -> list[tuple[Path, str]]:
    """Return the notebook files the H2 narrative touches, with their re-rendered content."""
    targets = []

    p = repo / "notebooks/2_data_pipeline.ipynb"
    nb = json.loads(p.read_text(encoding="utf-8"))

    # Keep the notebook-level principal finding in sync with the executed Section 6 result.
    cell0 = "".join(nb["cells"][0]["source"])
    cell0, n = re.subn(
        r"North Region shows a consistently lower rate of breast-cancer-journey claims than a sample of\n"
        r"   other regions \(approximately .*?x, Section 6\)\. Cross-checking against official incidence\n"
        r"   estimates \(Section 6\.1\) shows this gap is .*? than the corresponding incidence gap\n"
        r"   \(approximately 1\.65x\), which qualifies rather than confirms a straightforward \"hidden demand\"\n"
        r"   interpretation\.",
        (
            "North Region shows a consistently lower rate of breast-cancer-journey claims than a sample of\n"
            f"   other regions (approximately {m['claims_gap']:.2f}x, Section 6). Cross-checking against official incidence\n"
            f"   estimates (Section 6.1) shows this gap is {'smaller' if m['claims_gap'] < m['incidence_gap'] else 'larger'} than the corresponding incidence gap\n"
            f"   (approximately {m['incidence_gap']:.2f}x), which qualifies rather than confirms a straightforward \"hidden demand\"\n"
            "   interpretation."
        ),
        cell0,
        count=1,
    )
    if n != 1:
        raise RuntimeError("Could not synchronize the notebook-level H2 principal finding")
    nb["cells"][0]["source"] = cell0.splitlines(keepends=True)
    nb["cells"][28]["source"] = cell28_text(m).splitlines(keepends=True)
    nb["cells"][31]["source"] = cell31_text(m).splitlines(keepends=True)
    targets.append((p, _notebook_bytes(nb)))

    p = repo / "notebooks/5_hypotheses.ipynb"
    nb = json.loads(p.read_text(encoding="utf-8"))
    cell10 = "".join(nb["cells"][10]["source"])
    cell10, n = re.subn(
        r"Hypothesis 2's negligible \d+\.\d+",
        f"Hypothesis 2's negligible {m['cramers_v']:.4f}",
        cell10,
        count=1,
    )
    if n != 1:
        raise RuntimeError("Could not synchronize the H1-to-H2 effect-size cross-reference")
    nb["cells"][10]["source"] = cell10.splitlines(keepends=True)
    nb["cells"][14]["source"] = (
        "**Figure — Claims gap vs. incidence gap, indexed to North Region = 1.0.** Both ratios use "
        "different underlying units (claims-per-consultation vs. cases-per-100k), so they are indexed "
        "to a common base rather than plotted on two axes; the point is the two bars' relative height, "
        f"not their absolute units. The claims gap is statistically significant but practically small "
        f"(Cramer's V = {m['cramers_v']:.4f}, a negligible effect size) — see the interpretation below "
        "for why these two readings do not contradict each other.\n"
    ).splitlines(keepends=True)
    targets.append((p, _notebook_bytes(nb)))
    return targets


def plan_documentation(repo: Path, m: dict) -> list[tuple[Path, str]]:
    """Return documents/documentation.md with its H2 paragraphs re-rendered."""
    p = repo / "documents/documentation.md"
    text = p.read_text(encoding="utf-8")

    h2_para = (
        f"North Region's pooled claim rate is {m['north_rate']:.3f}% "
        f"({m['north_matched']:,} of {m['north_total']:,} consultations), against "
        f"{m['other_rate']:.3f}% ({m['other_matched']:,} of {m['other_total']:,}) in a four-state "
        f"comparison sample (BA, GO, MG, RS). The difference is statistically significant "
        f"(chi2 = {m['chi2']:,.2f}, N = {m['n']:,}, p = {p_text(m['p'])}) and amounts to a "
        f"{m['claims_gap']:.2f}× gap. That is the full extent of what this test demonstrates: North "
        f"Region's claim rate is genuinely lower than the comparison sample's. INCA's age-adjusted "
        f"incidence estimates put the same comparison at {m['incidence_gap']:.2f}×, 27.73 cases per "
        f"100,000 women in the North against a {m['incidence_other']:.2f} mean across the four "
        "comparison regions [31], reported here as epidemiological context, not as proof of a residual "
        "\"hidden demand\" component, since the two ratios are methodologically different quantities "
        "(claims-per-consultation versus cases-per-100,000) and no test here isolates a "
        "demand-versus-capture effect from other reasons a region's claim rate can differ (provider "
        "network density, coding practices, plan mix)."
    )
    text, n = re.subn(
        r"North Region's pooled claim rate is .*?plan mix\)\.",
        h2_para,
        text,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise RuntimeError("Could not locate the main Hypothesis 2 documentation paragraph")

    h2_effect = (
        f"With a denominator in the millions, the p-value alone says little about how large this "
        f"difference actually is: at this sample size, even a trivial rate difference would clear any "
        f"conventional significance threshold. Cramér's V for this 2×2 table is {m['cramers_v']:.4f}, "
        f"negligible by any convention, meaning region explains very little of the row-to-row variation "
        f"in whether a consultation matches a breast-cancer-journey claim. The two readings do not "
        f"contradict each other: the difference is real, not sampling noise, but small in absolute terms, "
        f"exactly the kind of signal a demand model should use as one feature among several, not lean on "
        f"heavily by itself. What this hypothesis supports is treating region as a real predictive signal "
        f"distinct from a naive incidence-only baseline; establishing that a demand model needs region as "
        f"a feature is a materially smaller claim than establishing hidden demand, and is the one this test "
        f"actually licenses."
    )
    text, n = re.subn(
        r"With a denominator in the millions, the p-value alone says little.*?actually licenses\.",
        h2_effect,
        text,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise RuntimeError("Could not locate the H2 effect-size documentation paragraph")

    sguf = (
        f"**`SG_UF` (state) carries the geography axis.** North Region's states differ materially "
        f"in claim volume and provider network density (Section 4.2.1), and Hypothesis 2 confirmed "
        f"that this geography signal is real rather than assumed: North Region's pooled "
        f"breast-cancer-journey claim rate ({m['north_rate']:.3f}%) is statistically significantly "
        f"lower than a four-state comparison sample's ({m['other_rate']:.3f}%), a difference too large "
        f"to be sampling noise at a denominator in the millions [35]. That difference is small in "
        f"absolute effect size (Cramér's V = {m['cramers_v']:.4f}), so `SG_UF` is retained as one "
        f"signal among several rather than a feature the model should lean on heavily by itself, exactly "
        f"the role a stratum-level regression needs it to play, distinguishing genuine regional variation "
        f"from a naive incidence-only baseline without overstating how much of the outcome region alone "
        f"explains."
    )
    text, n = re.subn(
        r"\*\*`SG_UF` \(state\) carries the geography axis\.\*\*.*?region alone explains\.",
        sguf,
        text,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise RuntimeError("Could not locate the SG_UF documentation paragraph")

    # Remaining H2 cross-references contain only the effect size, not independent calculations.
    text = re.sub(
        r"Hypothesis 2's negligible \d+\.\d+",
        f"Hypothesis 2's negligible {m['cramers_v']:.4f}",
        text,
    )
    text = re.sub(
        r"Hypothesis 2's regional claim-rate gap is significant at N in the millions but has a negligible Cramér's V \(\d+\.\d+\)",
        f"Hypothesis 2's regional claim-rate gap is significant at N in the millions but has a negligible Cramér's V ({m['cramers_v']:.4f})",
        text,
    )
    text = re.sub(
        r"negligible Cramér's V \(\d+\.\d+\) \[35\]",
        f"negligible Cramér's V ({m['cramers_v']:.4f}) [35]",
        text,
    )
    return [(p, text)]


def plan_artifact(repo: Path, m: dict) -> list[tuple[Path, str]]:
    """Return assets/hypotheses/h2_region_comparison_202507.json re-rendered from the sidecars."""
    sidecars = {}
    base = repo / "data/raw/ans/tiss/ambulatorial/extracted"
    for uf in NORTH_STATES + OTHER_STATES:
        meta = base / f"{uf}_CONS" / f".{uf}_202507_AMB_CONS.zip.source.json"
        if not meta.exists():
            raise FileNotFoundError(f"Missing CONS freshness metadata for {uf}: {meta}")
        sidecars[uf] = json.loads(meta.read_text(encoding="utf-8"))
    artifact = {
        "reference_month": "202507",
        "scope": {"north": NORTH_STATES, "comparison": OTHER_STATES},
        "source_policy": "CONS freshness-checked against ANS remote validators; DET numerator unchanged unless missing and re-downloaded",
        "cons_sources": sidecars,
        "state_rates": m["rates"].to_dict(orient="records"),
        "pooled": {
            "north": {"matched": m["north_matched"], "total_cons": m["north_total"], "rate_pct": m["north_rate"]},
            "comparison": {"matched": m["other_matched"], "total_cons": m["other_total"], "rate_pct": m["other_rate"]},
        },
        "h2": {
            "claims_gap": m["claims_gap"], "chi2": m["chi2"], "n": m["n"],
            "p_value": m["p"], "cramers_v": m["cramers_v"],
            "incidence_gap_context": m["incidence_gap"],
        },
    }
    out = repo / "assets/hypotheses/h2_region_comparison_202507.json"
    return [(out, json.dumps(artifact, ensure_ascii=False, indent=2) + "\n")]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--write",
        action="store_true",
        help="apply the synchronization; without it only a check runs and any drift fails",
    )
    args = parser.parse_args()
    repo = args.repo.resolve()
    m = metrics(repo)
    targets = plan_notebook_markdown(repo, m) + plan_documentation(repo, m) + plan_artifact(repo, m)

    drifted = []
    for path, new_text in targets:
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == new_text:
            continue
        drifted.append(path)
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new_text, encoding="utf-8")

    if drifted and not args.write:
        print(
            "[FAIL] H2 narrative is out of sync with data/interim/region_comparison_202507.csv:",
            file=sys.stderr,
        )
        for path in drifted:
            print(f"  - {path.relative_to(repo).as_posix()}", file=sys.stderr)
        print("run `pixi run sync-h2-docs -- --write` (or `pixi run reproduce-h2`) to update it", file=sys.stderr)
        return 1

    if args.write:
        updated = ", ".join(p.relative_to(repo).as_posix() for p in drifted) or "no files needed updating"
        print(f"H2 narrative synchronized from data/interim/region_comparison_202507.csv (updated: {updated})")
    else:
        checked = ", ".join(p.relative_to(repo).as_posix() for p, _ in targets)
        print(f"H2 narrative in sync with data/interim/region_comparison_202507.csv (checked: {checked})")
    print(f"North:      {m['north_rate']:.3f}% ({m['north_matched']:,}/{m['north_total']:,})")
    print(f"Comparison: {m['other_rate']:.3f}% ({m['other_matched']:,}/{m['other_total']:,})")
    print(f"Gap:        {m['claims_gap']:.4f}x")
    print(f"chi2:       {m['chi2']:.2f}; p={p_text(m['p'])}; Cramer's V={m['cramers_v']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
