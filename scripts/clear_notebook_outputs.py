#!/usr/bin/env python3
"""Clear every notebook's outputs with `jupyter nbconvert`, without relying on shell globbing.

`prepare-publication` used to pass `notebooks/*.ipynb` straight to nbconvert. That does expand
correctly under pixi's task shell (deno_task_shell, which globs on every platform, verified on
win-64 with pixi 0.76.2), but the expansion is the *shell's* job rather than this repository's, and
a shell that does not glob would hand nbconvert a literal `notebooks/*.ipynb`. This script does the
expansion in Python and hands nbconvert explicit paths, so the behaviour no longer depends on which
shell runs the task.

It is a thin wrapper, not a reimplementation: the notebooks are cleared by exactly

    jupyter nbconvert --clear-output --inplace <notebook> ...

Usage
    python scripts/clear_notebook_outputs.py [--dir notebooks] [--dry-run]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NOTEBOOK_DIR = "notebooks"
NBCONVERT = ("jupyter", "nbconvert", "--clear-output", "--inplace")


def notebooks(directory: Path) -> list[Path]:
    """Every notebook at the directory's root, in a stable order.

    Only the root, matching the publication rule that the notebooks folder holds notebooks and
    nothing else; a checkpoint under `.ipynb_checkpoints/` is not a deliverable.
    """
    return sorted(path for path in directory.glob("*.ipynb") if path.is_file())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Clear notebook outputs with jupyter nbconvert.")
    parser.add_argument("--dir", default=None, help=f"the notebooks folder (default: {NOTEBOOK_DIR}/)")
    parser.add_argument("--dry-run", action="store_true", help="list what would be cleared and exit")
    args = parser.parse_args(argv)

    directory = Path(args.dir) if args.dir else REPO / NOTEBOOK_DIR
    if not directory.is_dir():
        print(f"no such directory: {directory}")
        return 1

    found = notebooks(directory)
    if not found:
        # Not an error worth failing on its own, but silence here would look like success.
        print(f"no notebooks found in {directory}")
        return 1

    print(f"clearing outputs in {len(found)} notebook(s) under {directory}:")
    for path in found:
        print(f"  {path.name}")
    if args.dry_run:
        print("dry run: nothing was written.")
        return 0

    result = subprocess.run([*NBCONVERT, *(str(path) for path in found)])
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
