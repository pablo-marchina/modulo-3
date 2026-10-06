"""Regenerate the final-report figures from the committed result files (#182).

    pixi run build-final-figures
    pixi run build-final-figures-check

Applies the shared theme, loads and validates the six result files once, then saves every figure
from every module in `CHART_MODULES` into `assets/final_model/report_figures/` and writes the
checksum manifest beside them. It computes no result.

`--check` re-renders every figure into a throwaway directory, recomputes the figure and source
SHA-256 values with the same code the lock uses, and compares them against the committed
manifest. It never writes into `assets/final_model/report_figures/` and exits non-zero on drift.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.reporting.final_figures import (  # noqa: E402
    chart_municipality_groups,
    chart_prediction_ranges,
    chart_seasonality_patterns,
    chart_service_errors,
    chart_test_month_errors,
    chart_train_validation_gap,
)
from src.reporting.final_figures.manifest import (  # noqa: E402
    MANIFEST_FILENAME,
    OUTPUT_DIR,
    build_manifest,
    content_sha256,
    write_manifest,
)
from src.reporting.final_figures.sources import load_sources  # noqa: E402
from src.reporting.final_figures.style import apply_theme, save_figure  # noqa: E402

# Fixed category order: both the manifest records and the report sections follow it.
CHART_MODULES = [
    chart_test_month_errors,
    chart_train_validation_gap,
    chart_service_errors,
    chart_seasonality_patterns,
    chart_municipality_groups,
    chart_prediction_ranges,
]


def _describe(path: Path, root: Path) -> Path | str:
    """The path relative to `root`, or the path itself when it lies outside `root`."""
    try:
        return path.relative_to(root)
    except ValueError:
        return path


def build(
    repo_root: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> list[Path]:
    """Build, save and manifest every figure, returning the written PNG paths.

    `repo_root` defaults to the repository this module lives in and `output_dir` to
    `repo_root/OUTPUT_DIR`, so the CLI keeps writing the committed folder. Passing both lets a
    caller (a test) point at a synthetic repo and a throwaway output directory.
    """
    root = Path(repo_root) if repo_root is not None else _REPO_ROOT
    out = Path(output_dir) if output_dir is not None else root / OUTPUT_DIR

    apply_theme()
    sources = load_sources(root)

    specs = [spec for module in CHART_MODULES for spec in module.build_figures(sources)]
    written = [save_figure(spec.figure, out / spec.filename) for spec in specs]

    manifest = write_manifest(build_manifest(specs, root, out), root, out)

    for path in written:
        print(f"wrote {_describe(path, root)}")
    print(f"wrote {_describe(manifest, root)}")
    return written


def _compare(label: str, actual: str, expected: str, failures: list[str]) -> None:
    """Print one PASS/FAIL line and record a drift in `failures`."""
    if actual == expected:
        print(f"PASS {label}")
    else:
        failures.append(f"{label}: {actual} != {expected}")
        print(f"FAIL {label}: {actual} != {expected}")


def check(
    repo_root: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> int:
    """Re-render into a temp dir and compare every hash with the committed manifest.

    `repo_root` and `output_dir` mirror `build`, so a test can check a synthetic repo. With the
    defaults this is the committed folder, exactly as the CLI has always run it.
    """
    root = Path(repo_root) if repo_root is not None else _REPO_ROOT
    out = Path(output_dir) if output_dir is not None else root / OUTPUT_DIR

    apply_theme()
    sources = load_sources(root)
    committed_path = out / MANIFEST_FILENAME
    if not committed_path.exists():
        print(f"[FAIL] manifest not found: {committed_path}", file=sys.stderr)
        return 1
    committed = json.loads(committed_path.read_text(encoding="utf-8"))
    records = {record["figure"]: record for record in committed.get("records", [])}

    failures: list[str] = []
    rebuilt: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for module in CHART_MODULES:
            for spec in module.build_figures(sources):
                figure_relative = f"{OUTPUT_DIR}/{spec.filename}"
                rebuilt.append(figure_relative)
                rendered = save_figure(spec.figure, tmp_dir / spec.filename)
                record = records.get(figure_relative)
                if record is None:
                    failures.append(f"{figure_relative}: not in the committed manifest")
                    print(f"FAIL {figure_relative}: not in the committed manifest")
                    continue

                # Regenerability: the fresh render must reproduce the locked bytes.
                _compare(
                    f"{figure_relative} regenerated figure",
                    content_sha256(rendered),
                    record["sha256"],
                    failures,
                )
                # Integrity: the committed PNG itself must still match the lock.
                committed_figure = out / spec.filename
                if not committed_figure.exists():
                    failures.append(f"{figure_relative}: committed figure is missing")
                    print(f"FAIL {figure_relative}: committed figure is missing")
                else:
                    _compare(
                        f"{figure_relative} committed figure",
                        content_sha256(committed_figure),
                        record["sha256"],
                        failures,
                    )
                for source in record.get("sources", []):
                    source_path = root / source["path"]
                    if not source_path.exists():
                        failures.append(
                            f"{figure_relative}: missing source {source['path']}"
                        )
                        print(
                            f"FAIL {figure_relative} source {source['path']}: missing"
                        )
                        continue
                    _compare(
                        f"{figure_relative} source {source['path']}",
                        content_sha256(source_path),
                        source["sha256"],
                        failures,
                    )

    for figure_relative in records:
        if figure_relative not in rebuilt:
            failures.append(f"{figure_relative}: committed but not rebuilt")
            print(f"FAIL {figure_relative}: committed but not rebuilt")

    if failures:
        print(
            f"\n[FAIL] {len(failures)} drift(s) against the committed manifest",
            file=sys.stderr,
        )
        return 1
    print(
        f"\n[PASS] {len(rebuilt)} figures and their sources match the committed manifest"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Regenerate the final-report figures (#182)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="compare against the committed manifest without writing figures",
    )
    args = parser.parse_args(argv)
    if args.check:
        return check()
    build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
