"""Interactive Colab explorer for the Artifact 8 prediction base (#181).

`build_explorer(base)` is the demo entry point: it returns an ``ipywidgets.VBox`` whose dropdowns
filter the prediction base and whose output panel shows the matching table and an
observed-versus-predicted bar chart. `explore(base, ...)` is the same filtering and charting without
widgets, and is the fallback when ``ipywidgets`` is not installed.

Input contract: `base` is the prediction base built by `scripts/build_prediction_base.py`; see
`BASE_COLUMNS` there for the full schema. Filtering is an AND over `state`, `municipality_code`,
`service`, `age_bucket` and `sex`, where the sentinel ``"All"`` means "no constraint".
`municipality_code` stays text so a leading zero survives selection.

The tool never invents a number and never averages a rate. Every bar aggregates counts over the
selection's exposure (`SUM(observed_claim_count) / SUM(exposure) * 1000`, and the same with
`predicted_expected_events`), and every row keeps the evidence labels the base already carries. The
enum values are read from `scoring.EVIDENCE_TYPES` and `scoring.PREDICTION_ORIGINS`, so a label shown
here is by construction the label in the data.

An empty or unknown selection is answered with an explanation, never a blank panel: `explore` returns
an `ExplorationResult` whose `status` is ``ok``, ``empty`` or ``unknown_value``, and whose `message` is
always set.

The widgets and the plotting library are imported lazily inside the functions that need them, so
importing this module pulls in neither ``ipywidgets`` nor ``matplotlib``.

Usage in a notebook::

    import colab_explorer
    colab_explorer.build_explorer(base)          # dropdowns; call display() on the result if needed
    result = colab_explorer.explore(base, state="AC")   # the no-widget fallback
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

# `scoring` is reached flat, the way notebook 7 and the scripts reach their sibling modules.
_MODULE_DIR = Path(__file__).resolve().parent
if str(_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULE_DIR))

import scoring  # noqa: E402  (enum labels and the single scoring path)

ALL = "All"

STATUS_OK = "ok"
STATUS_EMPTY = "empty"
STATUS_UNKNOWN = "unknown_value"

FILTER_COLUMNS = ("state", "municipality_code", "service", "age_bucket", "sex")
FILTER_LABELS = {
    "state": "State",
    "municipality_code": "Municipality",
    "service": "Service",
    "age_bucket": "Age",
    "sex": "Sex",
}
EVIDENCE_COLUMNS = (
    "observed_evidence_type",
    "predicted_evidence_type",
    "prediction_origin",
)
MEASURE_COLUMNS = (
    "exposure_active_beneficiaries",
    "observed_claim_count",
    "predicted_expected_events",
)
# Columns the table shows. The projection keeps only those present, so a reduced base still renders.
DISPLAY_COLUMNS = (
    "state",
    "municipality_code",
    "municipality_name",
    "service",
    "age_bucket",
    "sex",
    "exposure_active_beneficiaries",
    "observed_claim_count",
    "observed_rate_per_1000",
    "predicted_rate_per_1000",
    "predicted_expected_events",
    "utilization_benchmark_gap",
    "observed_evidence_type",
    "predicted_evidence_type",
    "prediction_origin",
)
# The columns `explore` reads. The evidence columns are required because the chart names them.
REQUIRED_COLUMNS = FILTER_COLUMNS + EVIDENCE_COLUMNS + MEASURE_COLUMNS
# The first of these that varies becomes the group axis. `state` is not a group: a per-state chart has
# too many bars to read and the state dropdown already narrows it.
GROUP_PRIORITY = ("service", "age_bucket", "sex", "municipality_code")
MAX_OPTIONS_IN_MESSAGE = 20

# The label names are read from `scoring`, but their meanings are prose taken from the authoritative
# column dictionary (`scripts/build_prediction_base.py`) and the dashboard evidence table
# (`dashboard/API.md`). Each tuple stays parallel to its scoring enum, so a renamed label cannot drift
# from the wording; `_bullet_legend` fails loudly if the two ever disagree in length.
_EVIDENCE_MEANINGS = (
    "a directly observed value, including observed zeros",
    "a value derived from observed data",
    "a model estimate",
    "a value adjusted after stratification",
    "a value allocated from a scenario",
)
_PREDICTION_ORIGIN_MEANINGS = (
    "scored out of fold by a rate table fit on the other municipality-grouped folds, so no development "
    "row is predicted by a table that saw its own municipality",
    "scored by a rate table fit on the development municipalities only, reproducing the one-shot sealed "
    "holdout evaluation; the sealed municipalities were never in any fitted table",
    "scored on the pre-registered out-of-time months 202508 to 202512, which no fit ever saw",
    "the selected estimator refit on all months and all municipalities; in-sample by construction and "
    "never quoted as independent evidence",
)


def _bullet_legend(labels: tuple, meanings: tuple) -> str:
    """One Markdown bullet per label, naming it exactly as `scoring` declares it."""
    if len(labels) != len(meanings):
        raise ValueError(
            f"label/meaning mismatch: {len(labels)} label(s), {len(meanings)} meaning(s)"
        )
    return "\n".join(
        f"- `{label}`: {meaning}." for label, meaning in zip(labels, meanings)
    )


INSTRUCTIONS_MD = f"""\
### How to use this explorer

1. Load the prediction base into `base` first: on Colab, run the loading cell above before calling
   `build_explorer(base)`.
2. Each dropdown filters the prediction base; the table and chart update as soon as you change one.
   `{ALL}` means "no constraint" on that field. Start with no filter to see the whole table.
3. Pick a `State` before a `Municipality`: the municipality list holds only the municipalities of the
   chosen state, so it refreshes every time the state changes.
4. Every row carries two evidence labels: `observed_evidence_type` labels the observed count and rate,
   and `predicted_evidence_type` labels the predicted rate and expected events. The chart legend
   prints exactly the label present in the selection, so you can tell a measurement from a model
   output.
5. `prediction_origin` says how independent the prediction is. The chart footnote lists the distinct
   origins in the selection.
6. If a filter combination has no rows, the panel says so and reports how many rows come back when
   each active filter is relaxed, so you can undo the one that is cutting the most.
7. Without dropdowns, or in a plain Python session, run the same query directly:

       result = explore(base, state="AC", service="breast_imaging")
       result.table
       result.figure

`explore` returns an `ExplorationResult` with `status`, `selection`, `rows`, `table`, `figure` and
`message`; `status` is `{STATUS_OK}`, `{STATUS_EMPTY}` or `{STATUS_UNKNOWN}`, and `message` always
explains the result.

#### Evidence labels (`scoring.EVIDENCE_TYPES`)

{_bullet_legend(scoring.EVIDENCE_TYPES, _EVIDENCE_MEANINGS)}

#### Prediction origins (`scoring.PREDICTION_ORIGINS`)

{_bullet_legend(scoring.PREDICTION_ORIGINS, _PREDICTION_ORIGIN_MEANINGS)}
"""


@dataclass(frozen=True)
class ExplorationResult:
    """The outcome of one `explore` call.

    `status` is ``ok``, ``empty`` or ``unknown_value``. `message` is always set and `figure` is None
    unless `status` is ``ok``. `figure` is a matplotlib `Figure` at runtime; it is typed loosely so
    this module does not import matplotlib.
    """

    status: str
    selection: dict
    rows: pd.DataFrame
    table: pd.DataFrame
    figure: object
    message: str


def validate_prediction_base(base: pd.DataFrame) -> None:
    """Raise ValueError unless `base` carries every column `explore` reads.

    The checked columns are the filter dimensions, the three evidence columns and the three measures
    the chart aggregates. Display-only columns are projected when present and skipped when not.
    """
    if not isinstance(base, pd.DataFrame):
        raise ValueError(
            f"prediction base must be a pandas DataFrame, got {type(base).__name__}"
        )
    missing = [column for column in REQUIRED_COLUMNS if column not in base.columns]
    if missing:
        raise ValueError(f"prediction base is missing required column(s): {missing}")


def available_values(base: pd.DataFrame, column: str) -> tuple[str, ...]:
    """The dropdown options for `column`: the `All` sentinel first, then the sorted unique values.

    Values are returned as text so a municipality code keeps its leading zero. Raises ValueError if
    `column` is not in `base`.
    """
    if column not in base.columns:
        raise ValueError(f"unknown filter column: {column!r}")
    values = base[column].dropna().astype(str).unique()
    return (ALL, *sorted(values))


def select_rows(base: pd.DataFrame, active: dict) -> pd.DataFrame:
    """The rows matching every key in `active`, with AND semantics.

    A key whose value is `All`, None or "" imposes no constraint. Values are compared as text, so a
    municipality code keeps its leading zero.
    """
    mask = pd.Series(True, index=base.index)
    for column, value in active.items():
        if not _is_active(value):
            continue
        mask &= base[column].astype(str) == str(value)
    return base.loc[mask]


def municipality_options(
    base: pd.DataFrame, state: str = ALL
) -> tuple[tuple[str, str], ...]:
    """Dropdown options for the municipality field: `(label, value)` pairs with `All` first.

    The value is the IBGE code kept as text, so a leading zero survives selection. The label pairs the
    code with its `municipality_name`, or shows the bare code when that name is blank or absent. `state`
    narrows the list the way the state dropdown does, and the list is sorted by name.
    """
    subset = select_rows(base, {"state": state}) if _is_active(state) else base
    names = _municipality_names(subset)
    codes = (str(code) for code in subset["municipality_code"].dropna().unique())
    labeled = sorted(
        (f"{names[code]} ({code})", code) if code in names else (code, code)
        for code in codes
    )
    return ((ALL, ALL), *labeled)


def build_table(rows: pd.DataFrame) -> pd.DataFrame:
    """Project the display columns of `rows`, keeping the evidence labels unchanged.

    The three evidence columns are copied from the base, never re-derived, so the label shown is the
    label in the data. Only the display columns present in `rows` are returned.
    """
    columns = [column for column in DISPLAY_COLUMNS if column in rows.columns]
    return rows.loc[:, columns]


def build_bar_chart(rows: pd.DataFrame):
    """Observed-versus-predicted rate per group, aggregated from counts over the selection's exposure.

    The group axis is the first column of `GROUP_PRIORITY` that varies in `rows`; if none varies, the
    single bar pair is labelled with the pinned filters. Both rates are exposure-weighted totals
    (`SUM(observed_claim_count) / SUM(exposure) * 1000` and the predicted counterpart), never averages
    of per-row rates. A group with zero exposure shows rate 0 and is named in the caption. The legend
    labels come from `evidence_badges` and the footnote lists the distinct `prediction_origin` values.
    Raises ValueError on an empty selection or an unknown evidence label.
    """
    from matplotlib.figure import Figure

    if rows.empty:
        raise ValueError("cannot chart an empty selection")
    badges = evidence_badges(rows)

    group_column = next(
        (column for column in GROUP_PRIORITY if rows[column].astype(str).nunique() > 1),
        None,
    )
    if group_column is None:
        plot_group = pd.Series(_pinned_label(rows), index=rows.index)
    else:
        plot_group = rows[group_column].astype(str)
    grouped = rows.assign(_plot_group=plot_group).groupby("_plot_group", sort=True)

    exposure = grouped["exposure_active_beneficiaries"].sum()
    observed = (grouped["observed_claim_count"].sum() / exposure * 1000).mask(
        exposure <= 0, 0.0
    )
    predicted = (grouped["predicted_expected_events"].sum() / exposure * 1000).mask(
        exposure <= 0, 0.0
    )

    labels = [str(key) for key in observed.index]
    positions = list(range(len(labels)))
    width = 0.38

    figure = Figure(figsize=(max(6.0, 1.1 * len(labels)), 4.8))
    axis = figure.subplots()
    axis.bar(
        [p - width / 2 for p in positions],
        observed.to_numpy(),
        width,
        label=badges["observed"],
    )
    axis.bar(
        [p + width / 2 for p in positions],
        predicted.to_numpy(),
        width,
        label=badges["predicted"],
    )
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, rotation=30, ha="right")
    axis.set_ylabel("claims per 1,000 beneficiaries")
    axis.set_title(f"Observed vs predicted rate per 1,000 ({_pinned_label(rows)})")
    axis.legend(title="Evidence type")

    notes = ["prediction_origin: " + ", ".join(badges["origins"])]
    zero_groups = [str(key) for key in exposure.index if exposure.loc[key] <= 0]
    if zero_groups:
        notes.append(
            "no exposure denominator for "
            + ", ".join(zero_groups)
            + "; rate shown as 0"
        )
    figure.subplots_adjust(bottom=0.30)
    figure.text(0.01, 0.02, " | ".join(notes), fontsize=8, ha="left")
    return figure


def evidence_badges(rows: pd.DataFrame) -> dict:
    """The distinct evidence labels in `rows`, validated against the scoring enums.

    Fails closed: an observed or predicted label outside `scoring.EVIDENCE_TYPES`, or an origin
    outside `scoring.PREDICTION_ORIGINS`, raises ValueError. Exactly one observed and one predicted
    label must be present, because the chart legend prints them by name. Returns the two labels and
    the sorted distinct origins.
    """
    observed = _single_label(rows, "observed_evidence_type", scoring.EVIDENCE_TYPES)
    predicted = _single_label(rows, "predicted_evidence_type", scoring.EVIDENCE_TYPES)
    origins = tuple(sorted(rows["prediction_origin"].astype(str).unique()))
    unknown = [origin for origin in origins if origin not in scoring.PREDICTION_ORIGINS]
    if unknown:
        raise ValueError(
            f"prediction_origin carries value(s) outside {scoring.PREDICTION_ORIGINS}: {unknown}"
        )
    return {"observed": observed, "predicted": predicted, "origins": origins}


def explore(
    base: pd.DataFrame,
    *,
    state: str = ALL,
    municipality_code: str = ALL,
    service: str = ALL,
    age_bucket: str = ALL,
    sex: str = ALL,
) -> ExplorationResult:
    """Filter the prediction base and return the table, the chart and an explanation.

    `status` is ``ok`` (table and figure populated), ``empty`` (a valid selection matches no row; the
    message reports what relaxing each filter recovers) or ``unknown_value`` (a filter value is not in
    the base; the message names it and lists the available values). `message` is always set and
    `figure` is None unless `status` is ``ok``.
    """
    validate_prediction_base(base)
    requested = {
        "state": state,
        "municipality_code": municipality_code,
        "service": service,
        "age_bucket": age_bucket,
        "sex": sex,
    }
    active = {column: value for column, value in requested.items() if _is_active(value)}

    for column, value in active.items():
        options = available_values(base, column)
        if str(value) not in options:
            return ExplorationResult(
                status=STATUS_UNKNOWN,
                selection=dict(active),
                rows=base.iloc[0:0],
                table=build_table(base.iloc[0:0]),
                figure=None,
                message=(
                    f"{column}={value!r} is not a value in this prediction base. "
                    f"Available {column} values: {_format_options(options)}."
                ),
            )

    rows = select_rows(base, active)
    if rows.empty:
        return ExplorationResult(
            status=STATUS_EMPTY,
            selection=dict(active),
            rows=rows,
            table=build_table(rows),
            figure=None,
            message=_empty_message(base, active),
        )

    return ExplorationResult(
        status=STATUS_OK,
        selection=dict(active),
        rows=rows,
        table=build_table(rows),
        figure=build_bar_chart(rows),
        message=f"{len(rows)} of {len(base)} rows match the selection ({_pinned_label(rows)}).",
    )


def build_explorer(base: pd.DataFrame):
    """Interactive explorer: an ``ipywidgets.VBox``, or None when ipywidgets is unavailable.

    When ipywidgets cannot be imported, the instructions and the exact fallback call are printed and
    the function returns None, so the notebook degrades to `explore` instead of failing. Otherwise the
    view holds the instructions (rendered as Markdown from `INSTRUCTIONS_MD`), the five filter
    dropdowns and the output panel. The municipality list follows the state and labels each code with
    its municipality name, and a single handler renders `explore`'s table and figure, or its message
    when the selection is empty or unknown, so the panel is never blank.
    """
    try:
        import ipywidgets as widgets
    except ImportError:
        print(INSTRUCTIONS_MD)
        print("No dropdown support in this environment. Run the same query directly:")
        print("    result = explore(base)")
        return None

    from IPython.display import Markdown, display

    validate_prediction_base(base)

    dropdowns = {}
    for column in FILTER_COLUMNS:
        options = (
            municipality_options(base)
            if column == "municipality_code"
            else available_values(base, column)
        )
        dropdowns[column] = widgets.Dropdown(
            options=options,
            value=ALL,
            description=FILTER_LABELS[column],
            style={"description_width": "120px"},
        )
    instructions_output = widgets.Output()
    with instructions_output:
        display(Markdown(INSTRUCTIONS_MD))
    output = widgets.Output()
    refreshing = {"active": False}

    def refreshing_municipalities() -> None:
        options = municipality_options(base, dropdowns["state"].value)
        municipality = dropdowns["municipality_code"]
        # The dropdown value is the code string, so compare it against the option values, not the
        # (label, value) pairs.
        if municipality.value not in tuple(value for _, value in options):
            municipality.value = ALL
        municipality.options = options

    def render() -> None:
        output.clear_output(wait=True)
        try:
            selection = {column: widget.value for column, widget in dropdowns.items()}
            result = explore(base, **selection)
            with output:
                if result.status != STATUS_OK:
                    print(result.message)
                    return
                display(result.message)
                display(result.table)
                if result.figure is not None:
                    display(result.figure)
        except Exception as error:
            # An exception must reach the panel, never stay silent.
            with output:
                print(f"explore failed: {error!r}")

    def on_change(change) -> None:
        if refreshing["active"]:
            return
        if change["owner"] is dropdowns["state"]:
            refreshing["active"] = True
            refreshing_municipalities()
            refreshing["active"] = False
        render()

    for widget in dropdowns.values():
        widget.observe(on_change, names="value")

    view = widgets.VBox([instructions_output, *dropdowns.values(), output])
    render()
    return view


def _municipality_names(subset: pd.DataFrame) -> dict:
    """Map each municipality code to its name, skipping a missing, blank or absent name column.

    A name is display only, so a code without one still gets an option, labelled with the code.
    """
    if "municipality_name" not in subset.columns:
        return {}
    pairs = subset[["municipality_code", "municipality_name"]].dropna()
    return {
        str(code): str(name).strip()
        for code, name in pairs.itertuples(index=False)
        if str(name).strip()
    }


def _pinned_label(rows: pd.DataFrame) -> str:
    """A human label for the filters that are constant in `rows` (the pinned selection)."""
    parts = [
        f"{FILTER_LABELS[column]}={rows[column].astype(str).unique()[0]}"
        for column in FILTER_COLUMNS
        if rows[column].astype(str).nunique() == 1
    ]
    return ", ".join(parts) if parts else "all rows"


def _is_active(value) -> bool:
    """True when `value` is a real filter constraint, i.e. not the no-constraint sentinel."""
    return value is not None and str(value) != "" and str(value) != ALL


def _single_label(rows: pd.DataFrame, column: str, allowed: tuple) -> str:
    """The one value of `column`, validated against `allowed`; ValueError otherwise."""
    values = tuple(rows[column].astype(str).unique())
    unknown = [value for value in values if value not in allowed]
    if unknown:
        raise ValueError(f"{column} carries label(s) outside {allowed}: {unknown}")
    if len(values) != 1:
        raise ValueError(f"{column} must carry exactly one label, found {list(values)}")
    return values[0]


def _format_options(values: tuple) -> str:
    """Join option strings, capping the list at `MAX_OPTIONS_IN_MESSAGE` with a trailing count."""
    shown = list(values[:MAX_OPTIONS_IN_MESSAGE])
    text = ", ".join(shown)
    remaining = len(values) - len(shown)
    if remaining:
        text += f", ... ({remaining} more of {len(values)})"
    return text


def _empty_message(base: pd.DataFrame, active: dict) -> str:
    """Explain an empty conjunction: per-filter recovery counts with the best relaxation named."""
    if not active:
        return f"No rows match the selection: the prediction base has {len(base)} rows."
    listings = []
    best_column, best_count = None, -1
    for column in active:
        relaxed = {key: value for key, value in active.items() if key != column}
        recovered = len(select_rows(base, relaxed))
        listings.append(f"drop {column} -> {recovered} row(s)")
        if recovered > best_count:
            best_column, best_count = column, recovered
    selection_text = ", ".join(
        f"{column}={value!r}" for column, value in active.items()
    )
    return (
        f"No rows match {selection_text}. Relaxing one filter: {'; '.join(listings)}. "
        f"Relax {best_column} for the most rows ({best_count})."
    )
