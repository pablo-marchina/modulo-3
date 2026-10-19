#!/usr/bin/env python3
"""Rebuild and validate the rebaselined V2 modeling dataset for reference month 202507.

The transformation recipe is intentionally taken from the approved historical pipeline
commit instead of being copied into this script. The original 19,855-row source snapshot
was not retained and ANS later revised both the 202507 beneficiary files and the TISS
`*_AMB_CONS` sources, so Artifact 7 is rebaselined on the currently reproducible snapshot
(19,880 rows) and then locked by source + artifact hash.
Raw and derived CSV files stay Git-ignored; only non-row-level provenance may be committed.

Source of truth
---------------
commit:   c4667648158e585d5ca00f5363d4c974e4c107cd
notebook: notebooks/2_data_pipeline.ipynb
cells:    2, 13, 14, 16, 18, 23, 50, 52

Typical usage from the repository root:
    pixi run rebuild-modeling-v2

The canonical task refreshes the ANS inputs used by the V2 rebuild because the downloader skips
existing files. The previous `data/raw/ans` tree is first moved to a local backup. Fresh V2 inputs are
downloaded into a clean tree and validated; on success, non-refreshed raw files from the backup are
carried forward without overwriting any freshly downloaded input. On failure, the prior tree is
restored intact. This keeps REM, other-region TISS, `planos`, `dict`, and other unrelated ANS inputs
available to the rest of the project while still detecting retroactive revisions of the locked inputs.

Windows wrapper:
    .\\scripts\\rebuild-modeling-dataset-v2-202507.ps1

Use `pixi run reproduce-art7` for routine end-to-end verification against the existing lock.
Updating the tracked lock is intentionally separate (`pixi run reproduce-art7-lock`) and should
only follow an explicitly reviewed rebaseline. The rebuild command can validate the dataset by
itself; accepted runs fail if source files or the canonical CSV differ from the frozen hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

COMMIT = "c4667648158e585d5ca00f5363d4c974e4c107cd"
NOTEBOOK_PATH = "notebooks/2_data_pipeline.ipynb"
CELLS = [2, 13, 14, 16, 18, 23, 50, 52]
NORTH_STATES = ["AC", "AM", "AP", "PA", "RO", "RR", "TO"]
REFERENCE_MONTH = "202507"
REFERENCE_MONTH_ICB_FILE = "2025_07"
MANIFEST_REL = Path("assets/modeling/manifests/modeling_dataset_v2_202507.expected.json")
USER_AGENT = "Inteli-G03-reproducibility/1.0"

TUSS_FILES = [
    "pda-049-tabela_22_procedimentos_e_eventos_em_saude.csv",
    "pda-049-tabela_20_medicamentos.csv",
    "pda-049-tabela_50_terminologia_de_tipo_de_atendimento.csv",
    "pda-049-tabela_52_terminologia_de_tipo_de_consulta.csv",
]


def load_manifest(repo: Path) -> dict:
    path = repo / MANIFEST_REL
    if not path.exists():
        raise FileNotFoundError(f"Canonical manifest missing: {path}")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    generator = manifest.get("generator", {})
    expected_generator = {
        "commit": COMMIT,
        "notebook": NOTEBOOK_PATH,
        "cells": CELLS,
    }
    if generator != expected_generator:
        raise AssertionError(
            "Manifest generator no longer matches the frozen reconstruction recipe: "
            f"{generator!r} != {expected_generator!r}"
        )
    return manifest


def _download(url: str, destination: Path, retries: int = 3) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(destination.suffix + ".part")
    tmp.unlink(missing_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        print(f"[download {attempt}/{retries}] {url}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as response, tmp.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            if tmp.stat().st_size == 0:
                raise IOError("downloaded file is empty")
            tmp.replace(destination)
            return
        except Exception as exc:  # noqa: BLE001 - include network/HTTP/IO errors in retry
            last_error = exc
            tmp.unlink(missing_ok=True)
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Could not download {url}: {last_error}") from last_error


def download_and_extract(url: str, extract_to: Path, expected: Path) -> None:
    extract_to.mkdir(parents=True, exist_ok=True)
    if expected.exists():
        print(f"[skip] {expected}")
        return
    zip_path = extract_to / "__download.zip"
    zip_path.unlink(missing_ok=True)
    try:
        _download(url, zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            bad = zf.testzip()
            if bad is not None:
                raise zipfile.BadZipFile(f"CRC failure in archive member: {bad}")
            zf.extractall(extract_to)
    finally:
        zip_path.unlink(missing_ok=True)
    if not expected.exists():
        raise FileNotFoundError(
            f"Archive downloaded but expected file was not extracted: {expected}"
        )


def source_paths(repo: Path) -> list[Path]:
    raw = repo / "data" / "raw" / "ans"
    paths = [raw / "tuss" / "extracted" / name for name in TUSS_FILES]
    paths += [
        raw / "tiss" / "ambulatorial" / "extracted" / sub / f"{uf}_{REFERENCE_MONTH}_AMB_{kind}.csv"
        for uf in NORTH_STATES
        for kind, sub in [("DET", uf), ("CONS", f"{uf}_CONS")]
    ]
    paths += [
        raw / "beneficiarios" / "extracted" / f"pda-024-icb-{uf}-{REFERENCE_MONTH_ICB_FILE}.csv"
        for uf in NORTH_STATES
    ]
    return paths


def begin_ans_raw_refresh(repo: Path) -> Path | None:
    """Move the current ANS raw tree aside before downloading a fresh snapshot.

    ANS republishes historical competencies in place and the downloader intentionally skips files
    that already exist. A destructive delete would make a failed refresh lose the last known-good
    inputs, so refresh is transactional: move the old tree aside, download into a fresh `ans/`, and
    delete the backup only after all structural/hash checks pass.
    """
    ans_raw = (repo / "data" / "raw" / "ans").resolve()
    expected_parent = (repo / "data" / "raw").resolve()
    if ans_raw.parent != expected_parent or ans_raw.name != "ans":
        raise RuntimeError(f"Refusing unsafe raw-data refresh target: {ans_raw}")

    backup = expected_parent / "ans.__pre_refresh__"
    if backup.exists():
        raise RuntimeError(
            f"Previous ANS refresh backup still exists: {backup}. "
            "Inspect/recover it before starting another refresh."
        )
    if not ans_raw.exists():
        return None

    print(f"[refresh] preserving current ANS raw tree at: {backup}")
    ans_raw.replace(backup)
    return backup


def restore_ans_raw_refresh(repo: Path, backup: Path | None) -> None:
    """Restore the last known-good raw tree after a failed refresh."""
    if backup is None or not backup.exists():
        return
    ans_raw = repo / "data" / "raw" / "ans"
    if ans_raw.exists():
        shutil.rmtree(ans_raw)
    backup.replace(ans_raw)
    print(f"[refresh] restored previous ANS raw tree after failure: {ans_raw}")


def carry_forward_non_refreshed_ans_raw(repo: Path, backup: Path | None) -> int:
    """Restore raw files that were outside the canonical V2 refresh set.

    The refresh intentionally downloads only the ANS inputs required to rebuild the canonical V2
    modeling dataset. Other project notebooks also depend on files under the same `data/raw/ans`
    tree (for example REM, BA/GO/MG/RS TISS, `planos`, and `dict`). After the refreshed inputs pass
    structural and hash validation, copy only files that are missing from the fresh tree. Existing
    destinations always win, so a stale backup can never overwrite a newly downloaded locked input.
    """
    if backup is None or not backup.exists():
        return 0

    ans_raw = repo / "data" / "raw" / "ans"
    ans_raw.mkdir(parents=True, exist_ok=True)
    copied = 0
    skipped_transient = 0
    for source in backup.rglob("*"):
        if not source.is_file():
            continue
        # Never resurrect an interrupted downloader artifact from the old tree.
        if source.name == "__download.zip" or source.name.endswith(".part"):
            skipped_transient += 1
            continue
        relative = source.relative_to(backup)
        destination = ans_raw / relative
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied += 1

    print(
        f"[refresh] carried forward {copied:,} non-refreshed ANS raw file(s) "
        "without overwriting refreshed inputs"
    )
    if skipped_transient:
        print(f"[refresh] ignored {skipped_transient:,} stale downloader temp file(s)")
    return copied


def commit_ans_raw_refresh(repo: Path, backup: Path | None) -> None:
    """Preserve unrelated raws, then discard backup after the refreshed snapshot passes checks."""
    if backup is not None and backup.exists():
        carry_forward_non_refreshed_ans_raw(repo, backup)
        shutil.rmtree(backup)
        print("[refresh] refreshed ANS inputs validated; removed pre-refresh backup")


def ensure_inputs(repo: Path, download: bool) -> None:
    raw = repo / "data" / "raw"
    ans = raw / "ans"

    tuss_dir = ans / "tuss" / "extracted"
    tuss_missing = [tuss_dir / name for name in TUSS_FILES if not (tuss_dir / name).exists()]
    if tuss_missing and download:
        url = (
            "https://dadosabertos.ans.gov.br/FTP/PDA/"
            "terminologia_unificada_saude_suplementar_TUSS-049/pda-049-tuss.zip"
        )
        tuss_dir.mkdir(parents=True, exist_ok=True)
        zpath = tuss_dir / "__download.zip"
        zpath.unlink(missing_ok=True)
        try:
            _download(url, zpath)
            with zipfile.ZipFile(zpath) as zf:
                bad = zf.testzip()
                if bad is not None:
                    raise zipfile.BadZipFile(f"CRC failure in TUSS archive member: {bad}")
                zf.extractall(tuss_dir)
        finally:
            zpath.unlink(missing_ok=True)

    amb_dir = ans / "tiss" / "ambulatorial" / "extracted"
    amb_base = "https://dadosabertos.ans.gov.br/FTP/PDA/TISS/AMBULATORIAL/2025"
    for uf in NORTH_STATES:
        for kind, subfolder in [("DET", uf), ("CONS", f"{uf}_CONS")]:
            target_dir = amb_dir / subfolder
            target = target_dir / f"{uf}_{REFERENCE_MONTH}_AMB_{kind}.csv"
            if not target.exists() and download:
                download_and_extract(
                    f"{amb_base}/{uf}/{uf}_{REFERENCE_MONTH}_AMB_{kind}.zip",
                    target_dir,
                    target,
                )

    ben_dir = ans / "beneficiarios" / "extracted"
    for uf in NORTH_STATES:
        target = ben_dir / f"pda-024-icb-{uf}-{REFERENCE_MONTH_ICB_FILE}.csv"
        if not target.exists() and download:
            download_and_extract(
                "https://dadosabertos.ans.gov.br/FTP/PDA/"
                "informacoes_consolidadas_de_beneficiarios-024/"
                f"{REFERENCE_MONTH}/pda-024-icb-{uf}-{REFERENCE_MONTH_ICB_FILE}.zip",
                ben_dir,
                target,
            )

    missing = [path for path in source_paths(repo) if not path.exists()]
    if missing:
        preview = "\n".join(f"  - {path}" for path in missing[:30])
        mode = "Download was disabled." if not download else "Automatic download did not supply them."
        raise FileNotFoundError(f"Missing required raw inputs. {mode}\n{preview}")


def historical_notebook(repo: Path) -> dict:
    try:
        raw = subprocess.check_output(
            ["git", "show", f"{COMMIT}:{NOTEBOOK_PATH}"],
            cwd=repo,
            stderr=subprocess.STDOUT,
        )
    except subprocess.CalledProcessError as exc:
        output = exc.output.decode("utf-8", errors="replace") if exc.output else ""
        raise RuntimeError(
            f"Could not read {NOTEBOOK_PATH} at historical commit {COMMIT}. "
            "Use a repository clone/export containing the full project history.\n"
            f"git output: {output}"
        ) from exc
    return json.loads(raw.decode("utf-8"))


def _safe_display(value: object) -> None:
    """Notebook-compatible display that also works in a plain Python process."""
    try:
        from IPython.display import display as ipython_display

        ipython_display(value)
    except Exception:
        if hasattr(value, "to_string"):
            print(value.to_string(index=False))
        else:
            print(value)


def validate_rebaseline_source_snapshot(ns: dict, manifest: dict) -> None:
    """Require the known revised-ANS source observations before materializing the rebaseline."""
    expected = manifest.get("rebaseline_source_snapshot_observations") or {}
    if not expected:
        raise AssertionError("Manifest is missing rebaseline_source_snapshot_observations")

    beneficiary_exposure = ns["beneficiary_exposure"]
    actual = {
        "breast_cancer_claim_rows": int(len(ns["breast_cancer_claims"])),
        "beneficiary_exposure_rows": int(len(beneficiary_exposure)),
        "dental_only_rows_excluded": int(ns["dental_only_rows"]),
        "dental_only_beneficiary_links": int(ns["dental_only_links"]),
        "active_medical_beneficiary_links": int(
            beneficiary_exposure["QT_BENEFICIARIO_ATIVO"].sum()
        ),
    }

    mismatches = {
        key: {"actual": actual[key], "expected": int(expected[key])}
        for key in expected
        if key in actual and actual[key] != int(expected[key])
    }

    print("\n=== REBASELINE SOURCE SNAPSHOT CHECK ===")
    for key, value in actual.items():
        marker = "PASS" if value == int(expected.get(key, value)) else "DRIFT"
        print(f"[{marker}] {key}: {value:,} (rebaseline {int(expected.get(key, value)):,})")

    if mismatches:
        details = "\n".join(
            f"  - {key}: current={values['actual']:,}, rebaseline={values['expected']:,}"
            for key, values in mismatches.items()
        )
        raise RuntimeError(
            "ANS 202507 inputs no longer match the reviewed rebaseline source observations. "
            "Past competencies are mutable, so a new source revision must never silently "
            "replace the accepted experimental basis.\n"
            + details
            + "\nRefusing to execute generator cell 52. If this is an intentional future rebaseline, "
            "review the new source revision and update the manifest in a separate change. "
            "'When ANS revises a published month' in README.md describes both ways forward: "
            "reproduce with the pre-revision inputs, or rebaseline."
        )


def _run_historical_cell(nb: dict, idx: int, ns: dict) -> None:
    source = "".join(nb["cells"][idx].get("source", []))
    if not source.strip():
        raise RuntimeError(f"Historical generator cell {idx} is empty")
    print(f"\n[execute] historical cell {idx}")
    exec(compile(source, f"{NOTEBOOK_PATH}::cell_{idx}", "exec"), ns, ns)


def execute_historical_cells(
    repo: Path,
    manifest: dict,
    *,
    reference_month: str | None = None,
    ans_dir: Path | None = None,
    interim_dir: Path | None = None,
    validate_snapshot: bool = True,
) -> None:
    """Run the frozen generator cells, optionally for a month other than the locked July one.

    The defaults reproduce the accepted July 202507 artifact byte for byte. The keyword
    overrides let part 2 of the 2025 panel rebuild use the same recipe on another month:
    cell 2 (which defines the pipeline constants) runs first, then `REFERENCE_MONTH`,
    `ANS_DIR` and `INTERIM_DIR` are replaced before cells 13..52 run. `validate_snapshot`
    checks the ANS source observations the rebaseline was reviewed against; that contract
    only holds for July, so pass `False` for any other month. `interim_dir` is created if
    it does not exist, so a caller can write the month's tables into its own directory and
    never touch the locked `data/interim/` files.
    """
    nb = historical_notebook(repo)
    ns: dict = {
        "__name__": "__canonical_v2_rebuild__",
        "display": _safe_display,
    }
    notebook_dir = repo / "notebooks"
    old_cwd = Path.cwd()
    try:
        os.chdir(notebook_dir)
        # Cell 2 defines ANS_DIR, INTERIM_DIR and REFERENCE_MONTH. Run it first, then apply
        # the per-month overrides; a default call keeps cell 2's own constants untouched.
        _run_historical_cell(nb, CELLS[0], ns)
        if reference_month is not None:
            ns["REFERENCE_MONTH"] = reference_month
        if ans_dir is not None:
            ns["ANS_DIR"] = Path(ans_dir)
        if interim_dir is not None:
            ns["INTERIM_DIR"] = Path(interim_dir)
            ns["INTERIM_DIR"].mkdir(parents=True, exist_ok=True)

        # Cell 18 builds the claims dataframe in memory; cell 23 persists the exact
        # analysis-ready claims CSV required by 7_model_comparison.ipynb. Cell 50 then
        # materializes beneficiary exposure + the legacy beneficiary-links aggregate.
        # Check the reviewed rebaseline source observations before cell 52 is allowed
        # to overwrite the canonical modeling dataset.
        for idx in CELLS[1:-1]:
            _run_historical_cell(nb, idx, ns)

        if validate_snapshot:
            validate_rebaseline_source_snapshot(ns, manifest)

        _run_historical_cell(nb, CELLS[-1], ns)
    finally:
        os.chdir(old_cwd)


def _validation_snapshot(df) -> dict:
    return {
        "rows": int(len(df)),
        "zero_event_rows": int(df["claim_count"].eq(0).sum()),
        "municipalities": int(df["CD_MUNICIPIO_BENEFICIARIO"].nunique()),
        "development_rows": int(df["split"].eq("development").sum()),
        "sealed_holdout_rows": int(df["split"].eq("sealed_holdout").sum()),
        "development_municipalities": int(
            df.loc[df["split"].eq("development"), "CD_MUNICIPIO_BENEFICIARIO"].nunique()
        ),
        "sealed_holdout_municipalities": int(
            df.loc[df["split"].eq("sealed_holdout"), "CD_MUNICIPIO_BENEFICIARIO"].nunique()
        ),
        "columns": list(df.columns),
    }


def validate(repo: Path, manifest: dict) -> Path:
    import pandas as pd

    expected = manifest["expected"]
    accepted = manifest.get("accepted_validation") or {}
    out = repo / "data" / "interim" / manifest["artifact"]
    if not out.exists():
        raise FileNotFoundError(f"Expected output was not created: {out}")
    df = pd.read_csv(out)
    actual = _validation_snapshot(df)

    failures: list[str] = []
    # Before the first lock, compare the invariants we know from the reviewed revised-ANS run.
    # After acceptance, compare the complete recorded validation snapshot.
    comparison = accepted if accepted else expected
    for key, wanted in comparison.items():
        if key == "columns":
            if actual["columns"] != wanted:
                failures.append(
                    f"columns={actual['columns']} (expected canonical 10-column schema)"
                )
        elif actual.get(key) != int(wanted):
            failures.append(f"{key}={actual.get(key)} (expected {wanted})")

    if df.isna().any().any():
        failures.append("canonical output contains missing values")
    if set(df["split"].unique()) != {"development", "sealed_holdout"}:
        failures.append(f"unexpected split values: {sorted(df['split'].astype(str).unique())}")
    if actual["development_rows"] + actual["sealed_holdout_rows"] != actual["rows"]:
        failures.append("development + sealed_holdout rows do not cover the canonical dataset")

    print("\n=== REBASELINE DATASET VALIDATION ===")
    print(f"file:                         {out}")
    for key, value in actual.items():
        if key != "columns":
            print(f"{key:29s} {value:,}")
    print(f"columns:                      {len(actual['columns'])}")

    if failures:
        raise AssertionError(
            "Rebuilt artifact does not match the accepted rebaseline invariants:\n- "
            + "\n- ".join(failures)
        )
    mode = "accepted locked snapshot" if accepted else "pending rebaseline structural checks"
    print(f"STATUS: PASS — matches {mode}.")
    return out


def normalize_csv_line_endings(path: Path) -> None:
    """Canonicalize CSV record line endings to LF before hashing.

    pandas uses the host platform newline by default, which made an otherwise identical
    19,880-row artifact hash differently on Windows and POSIX. The modeling CSV contains no
    multiline fields, so byte-normalizing CRLF/CR to LF is safe and gives one cross-platform
    serialization contract without changing any row or value.
    """
    raw = path.read_bytes()
    normalized = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    if normalized != raw:
        path.write_bytes(normalized)
        print(f"[normalize] canonicalized CSV line endings to LF: {path}")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def legacy_crlf_sha256(path: Path) -> str:
    """Hash of the canonical LF file serialized with Windows CRLF, for lock migration only."""
    data = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return sha256_bytes(data.replace(b"\n", b"\r\n"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_sources(repo: Path) -> dict[str, str]:
    return {
        str(path.relative_to(repo)).replace("\\", "/"): sha256_file(path)
        for path in source_paths(repo)
    }


def validate_locked_hashes(manifest: dict, artifact_hash: str, source_hashes: dict[str, str], artifact_path: Path) -> None:
    locked = manifest.get("locked_hashes") or {}
    locked_artifact = locked.get("artifact_sha256")
    locked_sources = locked.get("source_sha256") or {}
    if locked_artifact and locked_artifact != artifact_hash:
        # One-time migration from the pre-review Windows-only lock. The old 499ab68c... hash
        # represented exactly the same CSV content serialized with CRLF. Accept only when the
        # current canonical LF bytes reserialize to that exact legacy hash; any content change
        # still fails closed. The full Artifact 7 --write-lock path then replaces the legacy
        # value with the platform-independent LF hash.
        legacy_equivalent = legacy_crlf_sha256(artifact_path)
        hash_mode = (manifest.get("hash_contract") or {}).get("line_endings")
        if hash_mode is None and locked_artifact == legacy_equivalent:
            print(
                "[hash migration] accepted legacy CRLF artifact lock as content-equivalent; "
                "the full pixi Artifact 7 run will re-lock canonical LF bytes."
            )
        else:
            raise AssertionError(
                "Canonical CSV passes structural checks but differs from the locked snapshot "
                f"under the declared hash contract: {artifact_hash} != {locked_artifact}"
            )
    if locked_sources:
        missing = set(locked_sources) - set(source_hashes)
        changed = {
            path: (locked_sources[path], source_hashes.get(path))
            for path in locked_sources
            if source_hashes.get(path) != locked_sources[path]
        }
        if missing or changed:
            raise AssertionError(
                "ANS source hashes differ from the locked reconstruction inputs. "
                f"missing={sorted(missing)}, changed={changed}"
            )


def write_provenance(
    repo: Path,
    output: Path,
    manifest: dict,
    artifact_hash: str,
    source_hashes: dict[str, str],
) -> Path:
    import pandas as pd

    df = pd.read_csv(output)
    provenance = {
        "artifact": output.name,
        "reference_month": REFERENCE_MONTH,
        "generator": manifest["generator"],
        "validation": _validation_snapshot(df),
        "snapshot_policy": manifest.get("snapshot_policy", {}),
        "artifact_sha256": artifact_hash,
        "artifact_hash_contract": {
            "algorithm": "sha256",
            "line_endings": "LF",
            "scope": "canonical CSV bytes after newline normalization",
        },
        "source_sha256": source_hashes,
        "security": {
            "raw_data_committed": False,
            "manifest_contains_row_level_data": False,
        },
    }
    provenance_path = output.with_suffix(".provenance.json")
    provenance_path.write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"provenance:                    {provenance_path}")
    print(f"artifact sha256:               {artifact_hash}")
    return provenance_path


def write_lock(
    repo: Path, manifest: dict, artifact_hash: str, source_hashes: dict[str, str], validation: dict
) -> Path:
    path = repo / MANIFEST_REL
    current = manifest.get("locked_hashes") or {}
    if current.get("artifact_sha256") or current.get("source_sha256"):
        # Never overwrite an established lock silently. validate_locked_hashes() already proved
        # this run matches it, so there is nothing to update.
        print(f"[lock] existing hashes already frozen in {path}")
        return path
    manifest["locked_hashes"] = {
        "artifact_sha256": artifact_hash,
        "artifact_hash_contract": {
            "algorithm": "sha256",
            "line_endings": "LF",
            "scope": "canonical CSV bytes after newline normalization",
        },
        "source_sha256": source_hashes,
    }
    manifest["accepted_validation"] = validation
    manifest.setdefault("snapshot_policy", {})["status"] = "dataset_locked_pending_art7"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[lock] wrote non-row-level dataset/source hashes to {path}")
    print("       Status remains dataset_locked_pending_art7 until the full Artifact 7 run passes.")
    print("       Review and commit only the manifest; CSV files remain Git-ignored.")
    return path


def recipe_outputs(manifest: dict) -> set[str]:
    """Interim files the frozen V2 recipe owns: the artifact, its split manifest, its provenance."""
    artifact = manifest["artifact"]
    return {
        artifact,
        artifact.replace("modeling_dataset_", "municipality_split_manifest_"),
        Path(artifact).with_suffix(".provenance.json").name,
    }


def execute_recipe_preserving_interim(repo: Path, manifest: dict) -> None:
    """Run the historical generator cells without letting their side outputs replace the
    analysis tables the current pipeline wrote.

    The recipe re-executes a subset of `2_data_pipeline.ipynb` as of the generator commit. Besides
    the V2 artifact, those cells also write the claims and beneficiary tables, but in the older
    schema of that commit and without the cells the recipe skips (for example the operator-modality
    columns added later and required by `7_model_comparison.ipynb`). Every other interim table that
    exists before the run is therefore restored byte for byte afterwards; only the recipe's own
    outputs are replaced. A table that did not exist before is kept, with a warning, because on a
    fresh machine the full pipeline notebook has to be run to produce the complete versions."""
    interim = repo / "data" / "interim"
    owned = recipe_outputs(manifest)
    with tempfile.TemporaryDirectory(prefix="v2-rebuild-interim-") as tmp:
        saved = {}
        if interim.exists():
            for path in interim.iterdir():
                if path.is_file() and path.name not in owned:
                    shutil.copy2(path, Path(tmp) / path.name)
                    saved[path.name] = Path(tmp) / path.name
        before = set(saved)
        try:
            execute_historical_cells(repo, manifest)
        finally:
            for name, copy in saved.items():
                shutil.copy2(copy, interim / name)
        if saved:
            print(f"[PASS] restored {len(saved)} interim table(s) the recipe does not own")
        created = sorted(
            p.name for p in interim.iterdir()
            if p.is_file() and p.name not in owned and p.name not in before
        )
        if created:
            print(
                "[WARN] the recipe created interim tables that did not exist before, in the "
                f"generator commit's older schema: {', '.join(created)}. Run "
                "notebooks/2_data_pipeline.ipynb to produce the complete versions before "
                "running notebooks/7_model_comparison.ipynb."
            )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--no-download", action="store_true", help="require all ANS inputs to exist locally")
    parser.add_argument(
        "--refresh-ans-raw", action="store_true",
        help=(
            "transactionally refresh data/raw/ans so retroactive ANS revisions are not hidden "
            "by cached files; restore the prior raw tree automatically if validation fails"
        ),
    )
    parser.add_argument(
        "--write-lock",
        action="store_true",
        help="freeze artifact/source SHA-256 hashes into the tracked non-row-level manifest",
    )
    args = parser.parse_args()
    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        raise SystemExit(f"Not a Git repository/worktree: {repo}")

    if args.no_download and args.refresh_ans_raw:
        raise SystemExit("--no-download and --refresh-ans-raw are mutually exclusive")

    manifest = load_manifest(repo)
    raw_backup: Path | None = None
    if args.refresh_ans_raw:
        raw_backup = begin_ans_raw_refresh(repo)

    try:
        ensure_inputs(repo, download=not args.no_download)
        execute_recipe_preserving_interim(repo, manifest)
        output = repo / "data" / "interim" / manifest["artifact"]
        normalize_csv_line_endings(output)
        output = validate(repo, manifest)
        artifact_hash = sha256_file(output)
        source_hashes = hash_sources(repo)
        validate_locked_hashes(manifest, artifact_hash, source_hashes, output)
        write_provenance(repo, output, manifest, artifact_hash, source_hashes)
        if args.write_lock:
            write_lock(
                repo, manifest, artifact_hash, source_hashes,
                _validation_snapshot(__import__("pandas").read_csv(output)),
            )
    except Exception:
        if args.refresh_ans_raw:
            restore_ans_raw_refresh(repo, raw_backup)
        raise
    else:
        if args.refresh_ans_raw:
            commit_ans_raw_refresh(repo, raw_backup)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
