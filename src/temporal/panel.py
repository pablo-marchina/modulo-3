"""Load the 2025 monthly panel and build the state-grain series (plan §3, §5.1).

The modeling panel is `municipality x category x age_bucket x SEXO` per `reference_month`; the
temporal series are the benchmark's own strata, `state x category x age_bucket x SEXO`, with the
pooled rate `sum(claim_count) / sum(exposure) * 1000`. Pooling over municipalities inside a strata
is exactly the official benchmark's aggregation, so a series and its benchmark forecast live at the
same grain.

Exposure is copied across the five services in the panel, but a series fixes `category`, so summing
exposure over the municipalities of one series counts it once.
"""

from __future__ import annotations

from pathlib import Path

from .protocol import (
    CLAIM_COUNT_COLUMN,
    EXPOSURE_COLUMN,
    MONTH_COLUMN,
    RATE_SCALE,
    REPO_ROOT,
    SERIES_KEYS,
    TARGET_COLUMN,
)

PANEL_REL = Path("data/interim/panel_2025/modeling_panel_v2_2025.csv")
REQUIRED_COLUMNS = [
    MONTH_COLUMN,
    "CD_MUNICIPIO_BENEFICIARIO",
    "SG_UF_BENEFICIARIO",
    "category",
    "age_bucket",
    "SEXO",
    EXPOSURE_COLUMN,
    CLAIM_COUNT_COLUMN,
    TARGET_COLUMN,
]


def load_panel(repo: Path = REPO_ROOT, path: Path | None = None) -> "object":
    """Read a stacked panel, asserting the columns the study needs.

    `path` overrides the default 2025 panel, so the multi-year panel can be loaded too.
    """
    import pandas as pd

    path = Path(path) if path is not None else (Path(repo) / PANEL_REL)
    if not path.exists():
        raise FileNotFoundError(
            f"panel missing: {path}. Build it with the panel commands in 'Running the Project' in "
            "README.md (`pixi run build-panel-v2-2025` for 2025; `panel-multi`, then `panel-multi-v2`, "
            "for the multi-year panels)."
        )
    frame = pd.read_csv(
        path,
        dtype={
            "CD_MUNICIPIO_BENEFICIARIO": "string",
            "SG_UF_BENEFICIARIO": "string",
            "category": "string",
            "age_bucket": "string",
            "SEXO": "string",
        },
    )
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise KeyError(f"{path} is missing column(s): {', '.join(missing)}")
    # The CSV stores the month as an integer (202501); the protocol works in "YYYYMM" strings.
    frame[MONTH_COLUMN] = frame[MONTH_COLUMN].astype("int64").astype(str).str.zfill(6)
    return frame


def build_series_panel(panel, series_keys=SERIES_KEYS):
    """Pool the municipality panel to the series grain: one row per (month, series).

    Returns columns `reference_month`, the series keys, `QT_BENEFICIARIO_ATIVO`, `claim_count`,
    `rate_per_1000` (pooled over the series' municipalities).
    """
    import pandas as pd

    keys = list(series_keys)
    grouped = (
        panel.groupby([MONTH_COLUMN, *keys], as_index=False, observed=True)
        .agg(**{EXPOSURE_COLUMN: (EXPOSURE_COLUMN, "sum"), CLAIM_COUNT_COLUMN: (CLAIM_COUNT_COLUMN, "sum")})
    )
    exposure = grouped[EXPOSURE_COLUMN].astype(float)
    grouped[TARGET_COLUMN] = (
        grouped[CLAIM_COUNT_COLUMN].astype(float) / exposure.where(exposure > 0) * RATE_SCALE
    )
    grouped[TARGET_COLUMN] = grouped[TARGET_COLUMN].fillna(0.0)
    return grouped


def series_matrix(series_panel, value_column, series_keys=SERIES_KEYS):
    """Pivot to a matrix indexed by series tuple, columns = months, values = `value_column`."""
    keys = list(series_keys)
    matrix = series_panel.pivot_table(
        index=keys, columns=MONTH_COLUMN, values=value_column, aggfunc="sum", observed=True
    )
    matrix = matrix.sort_index(axis=1)
    return matrix


def origin_weights(exposure_matrix, origin_month):
    """Per-series WMAE weight known at the origin: the series' exposure in `origin_month`."""
    if origin_month not in exposure_matrix.columns:
        raise KeyError(f"{origin_month} is not an exposure column")
    return exposure_matrix[origin_month].astype(float)


def _selfcheck() -> None:
    import pandas as pd

    panel = pd.DataFrame(
        [
            # state AC, breast_imaging, 40-49, F: two municipalities, two months
            {"reference_month": "202501", "CD_MUNICIPIO_BENEFICIARIO": "110001", "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", EXPOSURE_COLUMN: 100, CLAIM_COUNT_COLUMN: 1},
            {"reference_month": "202501", "CD_MUNICIPIO_BENEFICIARIO": "110002", "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", EXPOSURE_COLUMN: 300, CLAIM_COUNT_COLUMN: 3},
            {"reference_month": "202502", "CD_MUNICIPIO_BENEFICIARIO": "110001", "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", EXPOSURE_COLUMN: 200, CLAIM_COUNT_COLUMN: 0},
        ]
    )
    series = build_series_panel(panel)
    assert len(series) == 2
    jan = series.loc[series.reference_month == "202501"].iloc[0]
    assert jan[EXPOSURE_COLUMN] == 400
    assert jan[CLAIM_COUNT_COLUMN] == 4
    assert abs(jan[TARGET_COLUMN] - 10.0) < 1e-9  # 4/400*1000
    rates = series_matrix(series, TARGET_COLUMN)
    assert rates.shape == (1, 2)
    expo = series_matrix(series, EXPOSURE_COLUMN)
    weights = origin_weights(expo, "202501")
    assert float(weights.iloc[0]) == 400.0
    print("panel self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
