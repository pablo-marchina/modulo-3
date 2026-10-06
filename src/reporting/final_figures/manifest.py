"""The checksum manifest for the final-report figures (#182).

`build_manifest` turns the `FigureSpec` list the build step produced into the frozen record
list: every figure with the raw-bytes SHA-256 of its PNG and, per figure, the LF-normalized
SHA-256 of each result file it was plotted from. Hashing goes through `content_sha256`, the
single Artifact 7 implementation, so a manifest here and the visual lock agree on every OS.

The contract string and the hashing are therefore shared with `src/qa/artifact7_qa.py`; nothing
in this module recomputes a figure or a source.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Import the one hashing implementation rather than copying it. `artifact7_qa` imports its own
# siblings from `src/qa`, so that directory goes on the path first, exactly as the lock script does.
sys.path.insert(0, str(_REPO_ROOT / "src" / "qa"))
from artifact7_qa import content_sha256  # noqa: E402

from src.reporting.final_figures.contracts import FigureSpec  # noqa: E402

# The hash contract is byte-for-byte the Artifact 7 one: text sources LF-normalized, figures raw.
HASH_CONTRACT = (
    "sha256; text sources normalized to LF line endings, figures as raw bytes"
)

OUTPUT_DIR = "assets/final_model/report_figures"
MANIFEST_FILENAME = "report_figures_manifest_2025.json"

DETERMINISM = (
    "Fixed dpi and stripped PNG metadata, figures built in the declared CHART_MODULES order "
    "with no timestamps, so repeated runs are byte-stable within the pinned pixi environment."
)


def manifest_path(repo_root: str | Path, output_dir: str | Path | None = None) -> Path:
    """The manifest path inside `repo_root`, or inside an explicit `output_dir` override."""
    out = Path(output_dir) if output_dir is not None else Path(repo_root) / OUTPUT_DIR
    return out / MANIFEST_FILENAME


def build_manifest(
    specs: list[FigureSpec],
    repo_root: str | Path,
    output_dir: str | Path | None = None,
) -> dict:
    """Hash every saved figure and its sources into the frozen manifest payload.

    `specs` is the flat figure list in the fixed category order; the PNGs they name must already
    exist in `output_dir` (default `repo_root/OUTPUT_DIR`). Figures are hashed as raw bytes,
    sources through `content_sha256`. Figure paths stay `OUTPUT_DIR`-relative to `repo_root` so
    the lock is location-independent; the default `output_dir` therefore reproduces a manifest
    that `check` can resolve under `repo_root`.
    """
    root = Path(repo_root)
    out = Path(output_dir) if output_dir is not None else root / OUTPUT_DIR
    records = []
    for spec in specs:
        figure_relative = f"{OUTPUT_DIR}/{spec.filename}"
        records.append(
            {
                "figure": figure_relative,
                "sha256": content_sha256(out / spec.filename),
                "sources": [
                    {"path": path, "sha256": content_sha256(root / path)}
                    for path in spec.sources
                ],
                "captions": spec.captions,
            }
        )
    return {
        "artifact": "final_report_figures_manifest",
        "reference_month": "202507",
        "scope": "one consistent-style regenerable chart set for the final report and slides",
        "records": records,
        "hash_contract": HASH_CONTRACT,
        "determinism": DETERMINISM,
    }


def manifest_text(payload: dict) -> str:
    """The exact on-disk form of a manifest: two-space indent, UTF-8, trailing newline."""
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def write_manifest(
    payload: dict,
    repo_root: str | Path,
    output_dir: str | Path | None = None,
) -> Path:
    """Write `payload` to the manifest path and return it."""
    path = manifest_path(repo_root, output_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest_text(payload), encoding="utf-8")
    return path
