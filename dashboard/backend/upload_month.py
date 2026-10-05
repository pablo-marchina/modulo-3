"""CLI to load one reference month into the dashboard store.

Shares :func:`app.ingest.ingest_csv` with ``POST /datasets``, so the endpoint and the CLI
validate, score and write the same way. Run with the loader environment, which carries the
scoring dependencies:

    pixi run -e dashboard-load python dashboard/backend/upload_month.py path/to/month.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parents[1]
for _path in (str(BACKEND_DIR), str(REPO_ROOT), str(REPO_ROOT / "src")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from app import models  # noqa: F401 - register the tables before Base.metadata.create_all
from app import domain
from app.config import get_settings
from app.db import Base, get_engine, get_session_factory
from app.ingest import DEFAULT_MODEL_VERSION, IngestError, PeriodExistsError, ingest_csv


def main() -> int:
    parser = argparse.ArgumentParser(description="Load a reference month CSV into the dashboard store.")
    parser.add_argument("csv", type=Path, help="V2-shaped CSV with a reference_month column")
    parser.add_argument("--label", default=None)
    parser.add_argument("--source", default="ans", choices=("ans", "synthetic"))
    parser.add_argument("--model-version", default=DEFAULT_MODEL_VERSION)
    parser.add_argument(
        "--prediction-origin",
        default=None,
        choices=domain.PREDICTION_ORIGINS,
        help="defaults to OUT_OF_TIME inside the out-of-time test window, else OPERATIONAL",
    )
    args = parser.parse_args()

    settings = get_settings()
    if settings.is_sqlite:
        Base.metadata.create_all(get_engine())

    session = get_session_factory()()
    try:
        period_code, rows = ingest_csv(
            session,
            args.csv.read_bytes(),
            model_version=args.model_version,
            prediction_origin=args.prediction_origin,
            label=args.label,
            source=args.source,
        )
    except (IngestError, PeriodExistsError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    finally:
        session.close()

    print(f"loaded {rows} rows for period {period_code}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
