# Artifact 8 QA harness and the sealed-holdout count finding

Two things live in this document: the root cause of the `93`-against-`186`
municipality count in the frozen ART-7 configuration, and the standing QA
harness built so that class of defect is caught automatically from now on.

## 1. The finding

### What disagrees

`assets/model_comparison/results/rf_frozen_config.json` records:

```json
"sealed_holdout_municipalities_verified": 186
```

The sealed holdout holds **93** municipalities. Two independent records in the
repository say so, and they agree with each other:

| Source | Sealed municipalities |
| --- | --- |
| `data/interim/municipality_split_manifest_v2_202507.csv` | 93 |
| `assets/model_comparison/results/art7_release_manifest_202507.json` (`dataset.sealed_holdout_municipalities`) | 93 |
| `assets/model_comparison/results/rf_frozen_config.json` | **186** |

186 is exactly twice 93, which is the shape of the defect rather than a
coincidence.

### Root cause

The recorded value comes from `verify_holdout_boundary` in
`notebooks/7_model_comparison.ipynb`, which returns the size of the union of
two sealed sets:

```python
known_sealed = (manifest_ids or set()) | (caller_ids or set())
...
return len(known_sealed)
```

The two sides of that union are read from disk with different dtypes, and
nothing normalizes them before they meet:

- `load_sealed_municipalities()` reads the split manifest with
  `pd.read_csv(path, dtype={GROUP_COLUMN: str})`, so its ids are **strings**:
  `"110004"`.
- `get_holdout_group_ids()` takes its ids from `DATA["modeling_v2"]`, which
  `load_interim()` loads with a plain `pd.read_csv(path)` and no `dtype`
  argument. Pandas infers the unquoted code column as `int64`, so those ids are
  **integers**: `110004`.

`"110004" != 110004` in Python, so the two sets of 93 share no element and
their union has 186. The count is the only thing the function returns, so the
frozen artifact recorded 186.

### Reproduction

Confirmed against the real July 2025 data by reading the two files exactly the
way the notebook reads them:

```
modeling_v2 dtype of group col: int64
manifest dtype of group col:    str
caller_ids  : 93   sample [110004, 110029, 110030]       (int)
manifest_ids: 93   sample ['110004', '110029', '110030'] (str)
UNION (what the notebook reported): 186
intersection of the two halves    : 0
normalized union                  : 93
```

The `sealed_ids_dtype_gap` check in the harness reproduces this on every run,
so the finding stays evidenced rather than remembered.

### The same defect, twice more

The dtype mismatch is not confined to one comparison. Two further
manifestations follow from it, and both matter more than the wrong number.

**The same CSV is read by two loaders that disagree about its dtype.**
`modeling_dataset_v2_202507.csv` has two readers in the notebook:

| Loader | How it reads the code column | Resulting dtype |
| --- | --- | --- |
| `load_interim()` | `pd.read_csv(path)` | `int64` |
| `load_v2_modeling_table()` | `pd.read_csv(path, dtype={GROUP_COLUMN: str})` | `str` |

So `verify_holdout_boundary` returns a different number for the same data
depending only on which loader produced the frame it was handed:

```
loader load_interim             -> len(known_sealed) = 186
loader load_v2_modeling_table   -> len(known_sealed) = 93
```

The frozen config was written from the `load_interim` path, which is the one
that reports 186.

**The notebook's own guard test passes for the wrong reason.** The cell that
proves an empty caller set cannot bypass the manifest builds its input like
this:

```python
_groups_with_sealed = np.asarray(list(_dev_groups[:-1]) + [_planted])
```

`_dev_groups` holds integers and `_planted` is a string taken from the
manifest, so `np.asarray` promotes the whole array to a string dtype (`<U21`).
Every group in the test array is therefore a string, which is exactly what makes
the intersection against the string manifest succeed. Verified:

```
dev_groups dtype (loader A):                        int64
np.asarray(list(int groups) + [str planted]).dtype: <U21
leak detected with the coerced array:  True   -> the test passes
leak detected on the real int array:   False  -> the guard is inert
```

Consequently the manifest-backed half of the guard does nothing on a real
frame, even though a test asserts that it does. The leak check is:

```python
leaked = set(pd.unique(np.asarray(groups))) & known_sealed
```

`groups` from a real frame is integers, only the caller-derived half of
`known_sealed` is integers, so only that half can ever match. This is the part
the function's own docstring presents as the independent guarantee:

> the pipeline's split manifest (authoritative, read from disk, and applied
> even when the caller passes an empty or wrong set)

On the real V2 frame that property does not hold. The boundary was still
enforced in the committed run, because the caller-supplied set is derived from
the same frame and does match, so no leakage occurred and no committed result is
affected. What was lost is the defense in depth, not the boundary, and an
accidental type promotion in the test is what kept that loss invisible.

An earlier review recorded the arithmetic and left the resolution
**Unresolved** pending execution, in
`documents/extras/partner_feedback_interpretation.md`. This document closes that item.

### What was deliberately not changed

ART-7 is frozen. No ART-7 file was edited, including `rf_frozen_config.json`,
the notebook that writes it, and every hash-locked artifact under
`assets/model_comparison/`. The count is diagnosed and recorded here, and the
harness reports it on every run, so re-freezing the ART-7 package remains a
separate and explicit decision rather than a silent in-place patch.

Consequently `artifact8_qa.py` reports one expected failure against the current
tree, and exits 1:

```
FAIL frozen_holdout_count   sealed_holdout_municipalities_verified records 186, not 93
```

That failure is the finding. It clears when, and only when, the ART-7 package is
re-frozen with the sealed count read through a normalizing comparison. A fresh
clone with no project data reports 1 pass, 1 fail and 6 skips, and also exits 1:
the git-ignored data is what skips, while `rf_frozen_config.json` is committed
and so is always checked.

## 2. The harness

`src/qa/artifact8_qa.py` is the Artifact 8 counterpart to
`src/qa/artifact7_qa.py`, and follows the same contract: it reports, it fixes
nothing, and it writes no file.

### Run it

```bash
pixi run python src/qa/artifact8_qa.py
pixi run python src/qa/artifact8_qa.py --selftest
pixi run download-ans-caderno                        # fetch the external reference
pixi run python src/qa/artifact8_qa.py --caderno-dir path/to/cadernos
```

`PASS`, `FAIL` and `SKIP` mean what they mean in the Artifact 7 harness. The
process exits 1 when anything fails.

### What it checks

| Check | What it establishes |
| --- | --- |
| `sealed_ids_agree` | the split manifest and the modeling frame name the same sealed municipalities, compared through `normalize_municipality_id` |
| `sealed_ids_count` | manifest ids equal frame ids equal 93 |
| `sealed_ids_dtype_gap` | how large the unnormalized union of the same two sources would be, which is the 186 above |
| `development_ids_count` | 357 development municipalities, disjoint from the 93 sealed |
| `frozen_holdout_count` | the count recorded in the frozen ART-7 config, read only |
| `release_manifest_holdout_count` | the ART-7 release manifest's own sealed count |
| `target_formula` | every row satisfies `rate_per_1000 = claim_count / QT_BENEFICIARIO_ATIVO x 1000`, and `rate_per_link` is the same quotient unscaled |
| `caderno_state_totals` | the July census, per North-region state, against two ANS Caderno editions |

Every check reports its own status, including when its input is absent. A check
that printed nothing when a file was missing would be indistinguishable from a
check that had never been written.

### `normalize_municipality_id`

The function the whole harness compares identifiers through, so the harness
cannot repeat the bug it exists to catch. It folds every representation of a
municipality code this project's exports actually produce onto one key:

| Input | Normalized |
| --- | --- |
| `110004` (int, inferred dtype) | `"110004"` |
| `"110004"` (str, `dtype=str`) | `"110004"` |
| `110004.0`, `"110004.0"` (float round-trip) | `"110004"` |
| `'  "110004" '` (quoted, padded with spaces) | `"110004"` |
| `"0110004"` (padded to the 7-digit IBGE width) | `"110004"` |
| `4321` (short code) | `"004321"` |
| `""`, `"nan"`, `"<NA>"`, `None`, `NaN` | `None` |

Leading zeros are padding, never part of the code, so a file padded to the full
IBGE width and one at ANS's six digits land on the same key. A code that is
genuinely wider, such as an IBGE code carrying its check digit, has no leading
zero to strip and is left alone rather than conflated with a shorter one. A
non-numeric code is returned stripped but otherwise untouched: the function
normalizes representation, it never invents a mapping between differently
spelled codes.

Values that carry no identifier return `None` and are counted as rejects, so a
column full of blanks is reported instead of silently compared as `"nan"`.

### The ANS Caderno cross-validation

The other checks compare the project against itself. This one compares it
against an authority outside the repository: ANS's *Caderno de Informação da
Saúde Suplementar*.

#### What table 4 actually contains

The card that commissioned this work described table 4 as medical-plan
beneficiaries per federative unit. It is not. Table 4 is
*"Taxa de cobertura por cobertura assistencial do plano e localização, segundo
Grandes Regiões e Unidades da Federação"*: a **coverage rate**, in percent, per
state. No table in the Caderno publishes medical-plan beneficiaries per state
as an absolute count.

Two of its tables together do, with no external population figure:

| Table | What it gives, per state |
| --- | --- |
| 4 | medical coverage rate `m` and dental-only coverage rate `d`, both as percentages of the same state population |
| 14 | total beneficiaries, medical and dental-only combined |

Both rates are shares of the same denominator, so the population cancels:

```
medical beneficiaries = total x m / (m + d)
```

Table 4's medical column is headed *"Assistência médica com ou sem
odontologia"*, which is exactly the project's scope, and its other column is
*"Exclusivamente odontológico"*, which is exactly what the pipeline drops. The
two columns partition the beneficiaries that table 14 totals, both tables come
from the same edition and the same competency, and nothing outside the
publication is assumed.

The rates are published rounded to one decimal, so the derivation yields a
**band**, not a point. The harness compares against the band and reports a gap
of zero for a census inside it, which is honest: the band is the whole range the
published rounding permits. `medical_beneficiaries_band` computes it by taking
the share's extremes at opposite corners of the rounding interval, since the
share rises with `m` and falls with `d`.

#### The two editions

The publication lags a quarter, which is what makes two editions useful:

| File | Competency it reports |
| --- | --- |
| `caderno_set25.xls` | June 2025 |
| `caderno_dez25.xls` | September 2025 |

July 2025 sits between those two reference points, so a state is flagged only
when the July census misses **both** bands by more than
`CADERNO_TOLERANCE_PCT` (5%). Being close to either one is agreement: a state
that grew across the quarter should track one end of the bracket, not the
midpoint. One edition alone cannot produce a flag, because a single reference
point cannot establish a gap against both; that situation is reported as partial
coverage instead.

The census side is `data/interim/beneficiary_exposure_north_202507.csv`, summed
per `SG_UF`. That file is already medical-only, because the pipeline drops
dental-only coverage upstream.

#### The result against the real editions

Both editions were fetched from the ANS open-data host and compared. Five of
the seven states fall inside the June band, and the largest gap anywhere is
2.77%:

| State | July census | June 2025 band | gap | September 2025 band | gap |
| --- | --- | --- | --- | --- | --- |
| AC | 45,977 | 45,692 to 46,579 | +0.00% | 46,094 to 46,972 | -0.25% |
| AM | 688,933 | 687,997 to 692,231 | +0.00% | 699,868 to 704,122 | -1.56% |
| AP | 64,449 | 64,026 to 64,821 | +0.00% | 64,933 to 65,729 | -0.74% |
| PA | 888,992 | 902,385 to 910,939 | -1.48% | 895,563 to 904,216 | -0.73% |
| RO | 163,344 | 162,911 to 164,635 | +0.00% | 167,992 to 169,733 | -2.77% |
| RR | 32,069 | 31,442 to 32,165 | +0.00% | 32,680 to 33,398 | -1.87% |
| TO | 130,366 | 130,633 to 132,216 | -0.20% | 131,472 to 133,046 | -0.84% |

The July census is consistent with ANS's published figures for every
North-region state, from an independent source.

#### Getting the files

```bash
pixi run download-ans-caderno
```

That fetches both editions from
`https://dadosabertos.ans.gov.br/FTP/PDA/caderno_de_informacao/2025/` into
`data/raw/ans/caderno/`, the same open-data host `1_data_download.ipynb`
already uses. They are not committed: `data/` is git-ignored under the
project's data-protection commitment, and each edition is over 2 MB of binary.
ANS republishes editions in place, so `--force` re-fetches.

Without the files the check reports `SKIP`, never `PASS`.

#### Reading the workbook

ANS ships the Caderno as a real OLE2/BIFF8 workbook, so
`src/qa/xls_reader.py` implements the part of that format this project needs:
enough of the compound-file container to extract the `Workbook` stream, and
enough of the record stream to recover labels and numbers. It is stdlib-only,
about 300 lines, and reads nothing else.

The alternative was pandas plus an Excel engine. Neither `xlrd` nor `openpyxl`
is in this project's environment, so that would have changed `pixi.toml` and
`pixi.lock`, which is an environment decision outside the scope of a QA card,
and it would have ended the harness's stdlib-only property and with it the
ability to run its selftest on CI's bare image.

The reader validates the sheets it opens before trusting them: it requires the
`Tabela 4` and `Tabela 14` headings and both column headings to be present, and
reports a complaint rather than a number when an edition is laid out
differently. A future edition that renumbers its tables is caught, not misread.

### `--selftest`

`--selftest` runs every check against deliberately broken samples: a sealed set
one municipality short, a manifest and a frame that seal different
municipalities, a zero-padded manifest that must still agree, a municipality
labelled both development and sealed, a target column left unscaled, an
inverted `rate_per_link`, a frozen count of 186, a release manifest that
disagrees, a census missing a state, an edition missing a state, and only one
edition present. It also asserts the inverse, that correct values are not
flagged, so a clean report means the artifact is clean rather than the harness
being blind.

The `.xls` reader is covered too, against a minimal workbook the selftest
builds in memory: the container layout, a shared string split across a
`CONTINUE` record, inline labels, and all four `RK` number encodings. Building
the fixture rather than checking one in keeps the selftest data-free.

It is stdlib-only and needs no project data, which is what lets CI run it on a
bare Python image. The `artifact-8-qa-selftest` job in `.gitlab-ci.yml` runs it
on every push and merge request.

### Changing what it checks

Everything editable lives in `src/qa/qa8_config.py`: the reference month, the
expected split sizes, the canonical identifier width, the target formula's
scale and tolerance, the Caderno editions and their competencies, the sheet and
column positions, the headings each sheet must carry, the rate precision, the
tolerance percentage and the state-name lookup. It is kept separate from
`qa_config.py` on purpose, so a new Artifact 8 check never moves the frozen
Artifact 7 configuration.

### Known limits

The harness compares state totals, not distributions: a state whose total
matches ANS while its municipalities are misallocated internally would pass.

The derived medical split inherits the precision of a rate published to one
decimal. For the smallest North states that band is a little over a percent
wide, which is why the check reports a band rather than a point and why the
tolerance is percent-scale rather than tighter.

`xls_reader` reads values, not formatting, dates, or formulas beyond their
cached result, and it does not write. It is sized for this one publication.

## 3. Notebook 8 and the release freeze (#239)

### Notebook checks and `--execute`

`artifact8_qa.py` also checks `notebooks/8_final_model.ipynb`. The committed file is checked as it
stands: a notebook committed without outputs reports SKIP on the output checks, and a notebook that
carries a full run is held to them. With `--execute` the notebook is re-run by `jupyter nbconvert` in a
temporary folder, so the repository is not written to, and the fresh copy must pass every check.

```bash
pixi run qa-art8-execute        # python src/qa/artifact8_qa.py --execute --notebook-only
```

`--notebook-only` skips the identifier and Caderno checks, so the exit code reflects the notebook alone.

| Check | What it establishes |
| --- | --- |
| `notebook_executed` | the code cells ran in order, counts 1..N, with none skipped |
| `no_error_outputs` | no cell stored an error |
| `no_stderr_outputs` | nothing was written to stderr |
| `no_partner_fields_in_outputs` | no printed or displayed output names a partner market-share column |
| `no_styler_reprs` | no table was saved as `<pandas.io.formats.style.Styler ...>`, which has no numbers |
| `integrity_cell_all_true` | the three lock inputs and the decision record all matched the lock |
| `no_absolute_paths` | no machine-specific path in the source or the outputs |

The checks live in `src/qa/notebook8_checks.py` (standard library only) and are shared with the freeze.
Two things are worth knowing. Without `--notebook-only` the harness still exits 1 on the
`frozen_holdout_count` finding of section 1, which is expected until the ART-7 package is re-frozen. And
`jupyter nbconvert` needs a kernel named `python3` that points at the project environment.

### The freeze

```bash
pixi run freeze-art8-release    # once, on the commit that carries the full notebook run (re-runs it)
pixi run check-art8-release     # later, on the art8-evidence tag, pinned to the frozen commit
pixi run test-art8-freeze       # the script's own self-test, data-free
```

`scripts/freeze_art8_release_package.py` mirrors the Artifact 7 freeze. It fits and scores nothing. It
checks that the pre-registration, the sensitivity declaration and the AutoML search match the hashes the
out-of-time lock recorded and that the decision record names the same lock; that the committed notebook
shows one clean full run; and that each reported number (the margin, every candidate's pooled and monthly error, the three
kept-apart evidence values and the operational checks) is read from the lock or the decision record and
printed by the notebook next to its own candidate or label. It then writes
`assets/final_model/art8_release_manifest_2025.{json,md}`, which names the commit, the notebook hash and
the hash of every tracked file under `assets/final_model/`.

What the check proves depends on `--verify-execution`. Without it the committed notebook is shown to look
like a clean run whose printed numbers match the lock, which a hand-edited file could imitate. With it the
notebook is also re-run in a temporary folder, and the fresh run must be clean and print every reported
number, so the committed outputs are backed by a real execution. `freeze-art8-release` always uses it.

`--check` compares the current state with the committed manifest and ignores only the run time, the
commit and the environment (which are recorded, so `--check` also works outside the pixi task).
`--require-commit` pins it: the frozen commit must be an ancestor of `HEAD` and only the manifest may
have changed since. Run it on the tag, not on `main`: the publication commit clears the notebook outputs, so the
notebook no longer carries the run the manifest describes. The monthly panel files are rebuilt per machine
and hash differently on each, so the script leaves them to the lock, which records them and says so.
