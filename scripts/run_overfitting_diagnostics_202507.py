#!/usr/bin/env python3
"""Run the overfitting diagnostics on the July 2025 development rows and write the report (#196).

    pixi run overfitting-diagnostics

Writes assets/final_model/overfitting_diagnostics_202507.md and two figures. Takes about 10 minutes
(Random Forest dominates). Reads data/interim/modeling_dataset_v2_202507.csv; never reads another month.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "final_model"))
import overfitting_report  # noqa: E402

if __name__ == "__main__":
    overfitting_report.build_report()
    print("wrote", overfitting_report.OUT_DIR / overfitting_report.REPORT_NAME)
