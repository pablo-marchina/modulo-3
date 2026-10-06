"""Tests for the final-report figure build (#182), data-free.

The six source files are written into a synthetic repo here, so nothing reads the committed
`assets/final_model/` results and CI runs this without project data:
    python -m unittest discover -s tests -p test_final_figures.py

A single contract test over the real repo runs only when the committed figures and manifest
exist; otherwise it skips.
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use(
    "Agg"
)  # headless; style.py sets the same backend before its pyplot import

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colors as mcolors  # noqa: E402
from matplotlib.container import BarContainer  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.final_model import config, decision_rule, overfitting_report  # noqa: E402
from src.reporting.final_figures import build as build_mod  # noqa: E402
from src.reporting.final_figures import captions, style  # noqa: E402
from src.reporting.final_figures.manifest import (  # noqa: E402
    MANIFEST_FILENAME,
    OUTPUT_DIR,
    content_sha256,
)
from src.reporting.final_figures.sources import SOURCE_PATHS, load_sources  # noqa: E402

SERVICES = list(config.SERVICES)
MODELS = [config.BENCHMARK, *config.ART7_FROZEN_KEY_ORDER]
METRIC = config.PRIMARY_METRIC
IMAGING = "breast_imaging"

MONTHS = [f"2025{month:02d}" for month in range(1, 13)]
MONTH_LABELS = [f"2025-{month:02d}" for month in range(1, 13)]
DECISION_MONTHS = ["202508", "202509", "202510", "202511", "202512"]
POOLED_MONTH = "pooled"

SEGMENT_LABELS = ["S1", "S2", "S3"]
EXPOSURE_BANDS = ["1 - 3", "3 - 7", "7 - 17", "17 - 63", "63+"]

# Fixed connector words captions.py assembles around the data values. Everything else a caption
# names must be a substring of that figure's own source text.
ALLOWED_CONNECTORS = frozenset(
    {
        "by",
        "test",
        "and",
        "of",
        "to",
        "the",
        "vs",
        "over",
        "against",
        "per",
        "positive",
        "better",
        "Pooled",
        "challenger",
        "MAE",
        "relative",
        "Seasonal",
        "annual",
        "average",
        "1,000",
        "Municipality",
        "sizes",
        "Observed",
        "service",
        "events",
        "Prediction",
        "active",
        "beneficiaries",
        "share",
    }
)

# Alphanumeric tokens: words/underscored ids, or numeric literals (keeping `.` and `,`).
_TOKEN_RE = re.compile(r"[A-Za-z_]+|\d+(?:[.,]\d+)*")


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _overfitting_markdown() -> str:
    """The two tables the category-2 charts parse, with the real section headings and columns."""
    gap_rows = [
        "| rate table | 0.3331 | 1.1023 | 0.7692 | 0.2899 | 1.5611 |",
        "| Poisson Regression | 0.5005 | 1.1385 | 0.6380 | 0.2936 | 1.3780 |",
        "| Decision Tree | 0.3641 | 1.2541 | 0.8900 | 0.2208 | 1.5626 |",
        "| Random Forest | 0.7198 | 1.3503 | 0.6305 | -0.1254 | 1.0841 |",
        "| HGB-Poisson | 0.3620 | 1.1070 | 0.7450 | 0.2199 | 1.5385 |",
        "| Gradient Boosting | 0.8823 | 1.5407 | 0.6584 | 0.4431 | 1.2641 |",
    ]
    curve_rows = [
        "| rate table | 2.5029 | 1.6636 | 1.2565 | 1.1127 | 1.1023 |",
        "| Poisson Regression | 1.4843 | 1.2809 | 1.2125 | 1.1565 | 1.1385 |",
        "| Decision Tree | 1.4532 | 1.3501 | 1.2677 | 1.1756 | 1.2541 |",
        "| Random Forest | 2.4839 | 1.6857 | 1.2620 | 1.2685 | 1.3503 |",
        "| HGB-Poisson | 1.4422 | 1.3196 | 1.2149 | 1.1103 | 1.1070 |",
        "| Gradient Boosting | 1.9996 | 1.4822 | 1.5099 | 1.5333 | 1.5407 |",
    ]
    return "\n".join(
        [
            "# Overfitting diagnostics, July 2025 development rows",
            "",
            "The exposure-weighted MAE is measured per candidate on the development rows.",
            "",
            "## 1. Train vs validation gap per fold",
            "",
            "The gap is validation MAE minus training MAE on the municipality folds.",
            "",
            "| candidate | train MAE | validation MAE | gap | min gap | max gap |",
            "|---|---:|---:|---:|---:|---:|",
            *gap_rows,
            "",
            "## 3. Learning curve by number of training municipalities",
            "",
            "Each point is the mean validation MAE over the folds.",
            "",
            "| candidate | 10% | 25% | 50% | 75% | 100% |",
            "|---|---:|---:|---:|---:|---:|",
            *curve_rows,
            "",
        ]
    )


def _out_of_time_lock() -> dict:
    challengers = {
        name: {
            "pooled": round(0.68 + 0.01 * index, 4),
            "improvement": round(-0.01 * (index + 1), 4),
            "margin_ok": False,
            "months_won": index,
            "wins_ok": False,
            "qualifies": False,
        }
        for index, name in enumerate(config.ART7_FROZEN_KEY_ORDER)
    }
    results = [
        {
            "candidate": candidate,
            "month": month,
            "population": "all",
            "service": "all",
            "metric": METRIC,
            "value": round(0.4 + 0.01 * candidate_index + 0.001 * month_index, 6),
        }
        for candidate_index, candidate in enumerate(MODELS)
        for month_index, month in enumerate([*DECISION_MONTHS, POOLED_MONTH])
    ]
    return {
        "artifact": "out_of_time_lock",
        "decision": {
            "reference": config.BENCHMARK,
            "margin": 0.0407,
            "n_months": len(DECISION_MONTHS),
            "months": list(DECISION_MONTHS),
            "blocked_months": [],
            "required_wins": 4,
            "reference_pooled": 0.6652,
            "challengers": challengers,
            "selected": config.BENCHMARK,
            "reason": "synthetic fixture",
        },
        "results": results,
    }


def _metrics_by_service() -> dict:
    records = []
    for model_index, model in enumerate(MODELS):
        for service_index, service in enumerate(SERVICES):
            records.append(
                {
                    "model": model,
                    "role": "benchmark" if model == config.BENCHMARK else "challenger",
                    "service": service,
                    "exposure_weighted_mae": round(
                        0.5 + 0.05 * model_index + 0.01 * service_index, 6
                    ),
                    "mae_to_observed_rate": round(
                        0.3 + 0.02 * service_index + 0.01 * model_index, 6
                    ),
                    "observed_rate_per_1000": round(1.0 + service_index, 4),
                    "observed_events": 100 + service_index,
                }
            )
    return {
        "artifact": "metrics_by_service",
        "reference_month": "202507",
        "primary_metric": METRIC,
        "benchmark": config.BENCHMARK,
        "services": SERVICES,
        "interpretation": {
            "imaging_service": IMAGING,
            "imaging_event_share_pct": 98.3,
            "imaging_exposure_share_pct": 20.0,
        },
        "records": records,
    }


def _seasonality() -> dict:
    seasonal_values = {
        service: {
            month: round(1.0 + 0.01 * service_index + 0.001 * month_index, 6)
            for month_index, month in enumerate(MONTHS)
        }
        for service_index, service in enumerate(SERVICES)
    }
    monthly_values = [
        {
            "reference_month": month,
            "category": IMAGING,
            "SG_UF_BENEFICIARIO": "ALL",
            "QT_BENEFICIARIO_ATIVO": 100000.0,
            "claim_count": 1000.0,
            "rate_per_1000": round(10.0 + 0.1 * month_index, 4),
            "annual_rate_per_1000": 10.5,
            "expected_count": 1000.0,
            "z": 0.0,
            "index": 1.0,
        }
        for month_index, month in enumerate(MONTHS)
    ]
    return {
        "artifact": "seasonality_2025",
        "months": MONTHS,
        "month_labels": MONTH_LABELS,
        "method": "descriptive monthly rate scan against a constant-rate Poisson null",
        "seasonal_index": {"values": seasonal_values},
        "monthly_rates": {"values": monthly_values},
        "october_imaging_check": {
            "category": IMAGING,
            "reference_month": "202510",
            "rate_per_1000": 11.3190,
            "index": 1.0836,
            "band_center_per_1000": 10.4454,
            "band_lower_per_1000": 10.3052,
            "band_upper_per_1000": 10.5856,
            "clears_noise_band": True,
        },
    }


def _municipality_segmentation() -> dict:
    segments = []
    for segment_index, label in enumerate(SEGMENT_LABELS):
        segment = {
            "segment_label": label,
            "n_municipalities": 100 + 10 * segment_index,
            "exposure_share": round(0.5 - 0.1 * segment_index, 4),
            "mean_gap": round(0.01 * (segment_index + 1), 5),
        }
        for service_index, service in enumerate(SERVICES):
            segment[f"gap_{service}"] = round(
                0.01 * (segment_index + 1) * (service_index + 1), 5
            )
            segment[f"observed_rate_{service}"] = round(1.0 + service_index, 4)
            segment[f"predicted_rate_{service}"] = round(0.9 + service_index, 4)
        segments.append(segment)
    return {
        "artifact": "municipality_segmentation",
        "reference_month": "202507",
        "segments": segments,
    }


def _uncertainty() -> dict:
    return {
        "artifact": "prediction_dispersion_ranges",
        "reference_month": "202507",
        "reference_month_iso": "2025-07",
        "label": "model_dispersion_range",
        "terminology": "dispersion range, not a confidence interval",
        "coverage": {
            "overall": {"row_coverage": 0.8383, "exposure_weighted_coverage": 0.7871},
            "by_service": [
                {
                    "service": service,
                    "row_coverage": round(0.8 - 0.01 * index, 4),
                    "exposure_weighted_coverage": round(0.75 - 0.01 * index, 4),
                }
                for index, service in enumerate(SERVICES)
            ],
            "by_exposure_band": [
                {
                    "exposure_band": band,
                    "row_coverage": 0.7,
                    "exposure_weighted_coverage": 0.65,
                }
                for band in EXPOSURE_BANDS
            ],
        },
    }


def write_synthetic_repo(root: Path) -> None:
    """Write the six schema-compatible source files under `root`, mirroring SOURCE_PATHS."""
    payloads = {
        "out_of_time_lock": _out_of_time_lock(),
        "metrics_by_service": _metrics_by_service(),
        "seasonality": _seasonality(),
        "municipality_segmentation": _municipality_segmentation(),
        "uncertainty": _uncertainty(),
    }
    for name, payload in payloads.items():
        _write_json(root / SOURCE_PATHS[name], payload)
    markdown = root / SOURCE_PATHS["overfitting_diagnostics"]
    markdown.parent.mkdir(parents=True, exist_ok=True)
    markdown.write_text(_overfitting_markdown(), encoding="utf-8")


def _flatten_caption_strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [
            item for entry in value.values() for item in _flatten_caption_strings(entry)
        ]
    if isinstance(value, (list, tuple)):
        return [item for entry in value for item in _flatten_caption_strings(entry)]
    raise AssertionError(f"unexpected caption value {value!r}")


def _legend_handle_color(handle) -> str:
    """The drawn colour of a legend handle as a hex string, unwrapping a bar container."""
    if isinstance(handle, BarContainer):
        handle = handle[0]
    getter = getattr(handle, "get_color", None)
    color = getter() if getter is not None else handle.get_facecolor()
    return mcolors.to_hex(color)


class SyntheticBuildTests(unittest.TestCase):
    """Build once into a synthetic repo, then assert over the produced PNGs and manifest."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        write_synthetic_repo(cls.root)
        build_mod.build(repo_root=cls.root)
        cls.out = cls.root / OUTPUT_DIR
        cls.manifest = json.loads(
            (cls.out / MANIFEST_FILENAME).read_text(encoding="utf-8")
        )
        cls.records = cls.manifest["records"]

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_build_writes_twelve_pngs_and_exactly_one_manifest(self):
        written = sorted(path.name for path in self.out.iterdir())
        pngs = sorted(name for name in written if name.endswith(".png"))
        self.assertEqual(len(pngs), 12)
        self.assertEqual(len(self.records), 12)
        self.assertEqual(written, sorted([*pngs, MANIFEST_FILENAME]))

    def test_every_record_figure_exists_and_hashes_to_its_recorded_sha256(self):
        for record in self.records:
            figure = self.root / record["figure"]
            self.assertTrue(figure.is_file(), f"missing figure {record['figure']}")
            self.assertEqual(record["sha256"], content_sha256(figure))

    def test_every_recorded_source_exists_and_hashes_to_its_recorded_sha256(self):
        for record in self.records:
            self.assertTrue(record["sources"], f"{record['figure']} lists no source")
            for source in record["sources"]:
                source_path = self.root / source["path"]
                self.assertTrue(
                    source_path.is_file(), f"missing source {source['path']}"
                )
                self.assertEqual(source["sha256"], content_sha256(source_path))

    def test_manifest_lists_no_csv(self):
        paths = [
            source["path"] for record in self.records for source in record["sources"]
        ] + [record["figure"] for record in self.records]
        offenders = [path for path in paths if path.endswith(".csv")]
        self.assertEqual(offenders, [])

    def test_two_builds_into_two_temp_dirs_are_byte_identical(self):
        with (
            tempfile.TemporaryDirectory() as first,
            tempfile.TemporaryDirectory() as second,
        ):
            first_root, second_root = Path(first), Path(second)
            write_synthetic_repo(first_root)
            write_synthetic_repo(second_root)
            build_mod.build(repo_root=first_root)
            build_mod.build(repo_root=second_root)

            first_out, second_out = first_root / OUTPUT_DIR, second_root / OUTPUT_DIR
            self.assertEqual(
                sorted(path.name for path in first_out.iterdir()),
                sorted(path.name for path in second_out.iterdir()),
            )
            for name in sorted(path.name for path in first_out.glob("*.png")):
                self.assertEqual(
                    (first_out / name).read_bytes(),
                    (second_out / name).read_bytes(),
                    f"{name} is not byte-identical across builds",
                )
            self.assertEqual(
                (first_out / MANIFEST_FILENAME).read_bytes(),
                (second_out / MANIFEST_FILENAME).read_bytes(),
            )

    def test_caption_tokens_come_from_the_figure_own_source_text(self):
        for record in self.records:
            corpus = "\n".join(
                (self.root / source["path"]).read_text(encoding="utf-8")
                for source in record["sources"]
            )
            for value in _flatten_caption_strings(record["captions"]):
                for token in _TOKEN_RE.findall(value):
                    self.assertTrue(
                        token in corpus or token in ALLOWED_CONNECTORS,
                        f"{record['figure']}: token {token!r} from {value!r} is neither in "
                        "the source text nor an allowed connector",
                    )

    def test_category_6_captions_never_call_the_range_a_confidence_interval(self):
        terminology = _uncertainty()["terminology"]
        records = [
            record
            for record in self.records
            if Path(record["figure"]).name.startswith("prediction_range_coverage")
        ]
        self.assertEqual(len(records), 2)
        for record in records:
            for value in _flatten_caption_strings(record["captions"]):
                if value == terminology:
                    continue
                self.assertNotIn("confidence", value.lower(), record["figure"])

    def test_declared_service_and_month_ordering(self):
        sources = load_sources(self.root)
        self.assertEqual(
            captions.ordered_test_months(sources),
            [*sources.out_of_time_lock["decision"]["months"], POOLED_MONTH],
        )
        self.assertEqual(captions.seasonality_services(sources), SERVICES)
        self.assertEqual(captions.prediction_range_coverage_services(sources), SERVICES)

        seasonal_record = next(
            record
            for record in self.records
            if Path(record["figure"]).name == "seasonal_index_by_service_2025.png"
        )
        self.assertEqual(seasonal_record["captions"]["series"], SERVICES)


class CandidateColorMapTests(unittest.TestCase):
    """The fixed candidate colour map: one colour per candidate, keyed by id or display name."""

    def test_map_covers_the_frozen_candidate_set(self):
        self.assertEqual(
            set(style.CANDIDATE_COLORS),
            {config.BENCHMARK, *config.ART7_FROZEN_KEY_ORDER, decision_rule.AUTOML},
        )

    def test_benchmark_and_six_distinct_challenger_colours(self):
        self.assertEqual(
            style.CANDIDATE_COLORS[config.BENCHMARK], style.BENCHMARK_COLOR
        )
        challenger_colours = [
            style.CANDIDATE_COLORS[candidate]
            for candidate in (*config.ART7_FROZEN_KEY_ORDER, decision_rule.AUTOML)
        ]
        self.assertEqual(len(set(challenger_colours)), 6)

    def test_display_names_resolve_to_the_canonical_colour(self):
        for canonical, display in overfitting_report.CANDIDATE_LABELS.items():
            self.assertEqual(
                style.candidate_color(display), style.candidate_color(canonical)
            )
        self.assertEqual(
            set(style.CANDIDATE_DISPLAY_NAMES),
            set(overfitting_report.CANDIDATE_LABELS.values()),
        )

    def test_palette_dropped_yellow_and_held_six_colours(self):
        self.assertNotIn("#F0E442", style.PALETTE)
        self.assertEqual(len(style.PALETTE), 6)

    def test_unknown_candidate_raises(self):
        with self.assertRaises(KeyError):
            style.candidate_color("not_a_candidate")


class CrossChartCandidateColorTests(unittest.TestCase):
    """Every legend handle that names a candidate is drawn in that candidate's fixed colour."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        root = Path(cls._tmp.name)
        write_synthetic_repo(root)
        cls.sources = load_sources(root)
        cls.candidate_labels = {
            *style.CANDIDATE_COLORS,
            *style.CANDIDATE_DISPLAY_NAMES,
        }

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_candidate_labels_keep_one_colour_across_every_figure(self):
        seen: dict[str, str] = {}
        for module in build_mod.CHART_MODULES:
            for spec in module.build_figures(self.sources):
                try:
                    for ax in spec.figure.axes:
                        legend = ax.get_legend()
                        if legend is None:
                            continue
                        for text, handle in zip(
                            legend.get_texts(), legend.legend_handles
                        ):
                            label = text.get_text()
                            if label not in self.candidate_labels:
                                continue
                            color = _legend_handle_color(handle)
                            self.assertEqual(
                                color,
                                mcolors.to_hex(style.candidate_color(label)),
                                f"{spec.filename}: {label!r} drawn {color}",
                            )
                            self.assertEqual(
                                seen.setdefault(label, color),
                                color,
                                f"{label!r} changes colour across figures",
                            )
                finally:
                    plt.close(spec.figure)


REAL_FIGURES = REPO_ROOT / OUTPUT_DIR
REAL_MANIFEST = REAL_FIGURES / MANIFEST_FILENAME


@unittest.skipUnless(
    REAL_MANIFEST.is_file() and any(REAL_FIGURES.glob("*.png")),
    "committed report figures are not present",
)
class RealManifestContractTests(unittest.TestCase):
    def test_check_passes_against_the_committed_manifest(self):
        self.assertEqual(build_mod.check(), 0)


if __name__ == "__main__":
    unittest.main()
