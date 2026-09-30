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

### Why it is more than a wrong number

`verify_holdout_boundary` also detects leakage, on the line above the return:

```python
leaked = set(pd.unique(np.asarray(groups))) & known_sealed
```

`groups` comes from the modeling frame, so its values are integers. Only the
caller-derived half of `known_sealed` is integers, so **only that half can ever
match**. The manifest half contributes nothing to the intersection.

That matters because the manifest half is the part the function's own docstring
presents as the independent guarantee:

> the pipeline's split manifest (authoritative, read from disk, and applied
> even when the caller passes an empty or wrong set)

On the real V2 frame that property does not hold. A caller passing an empty or
wrong holdout set would not be corrected by the manifest, because the manifest
ids cannot match the frame's ids as written. The boundary was still enforced in
the committed run, because the caller-supplied set is derived from the same
frame and does match, so no leakage occurred and no result is affected. What
was lost is the defense in depth, not the boundary.

An earlier review recorded the arithmetic and left the resolution
**Unresolved** pending execution, in
`documents/partner_feedback_interpretation.md`. This document closes that item:
the cause is a dtype mismatch, confirmed by execution.

### What was deliberately not changed

ART-7 is frozen. No ART-7 file was edited, including
`rf_frozen_config.json`, the notebook that writes it, and every hash-locked
artifact under `assets/model_comparison/`. The count is diagnosed and recorded
here, and the harness reports it on every run, so re-freezing the ART-7 package
remains a separate and explicit decision rather than a silent in-place patch.

Consequently `artifact8_qa.py` reports one expected failure against the current
tree:

```
FAIL frozen_holdout_count   sealed_holdout_municipalities_verified records 186, not 93
```

That failure is the finding. It clears when, and only when, the ART-7 package
is re-frozen with the sealed count read through a normalizing comparison.

## 2. The harness

`src/qa/artifact8_qa.py` is the Artifact 8 counterpart to
`src/qa/artifact7_qa.py`, and follows the same contract: it reports, it fixes
nothing, and it writes no file.

### Run it

```bash
pixi run python src/qa/artifact8_qa.py
pixi run python src/qa/artifact8_qa.py --selftest
pixi run python src/qa/artifact8_qa.py --caderno-dir path/to/cadernos
```

`PASS`, `FAIL` and `SKIP` mean what they mean in the Artifact 7 harness. `SKIP`
is the normal result for the git-ignored data, so a fresh clone reports skips
rather than failures. The process exits 1 when anything fails.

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
| `caderno_state_totals` | the July census, per North-region state, against table 4 of two ANS Caderno editions |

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
against an authority outside the repository: table 4 of ANS's *Caderno de
Informação da Saúde Suplementar*, which publishes beneficiaries of
medical-assistance plans per federative unit.

The publication lags a quarter, which is what makes two editions useful:

| File | Competency it reports |
| --- | --- |
| `caderno_set25.xls` | June 2025 |
| `caderno_dez25.xls` | September 2025 |

July 2025 sits between those two reference points, so a state is flagged only
when the July census misses **both** by more than
`CADERNO_TOLERANCE_PCT` (5%). Being close to either one is agreement: a state
that grew across the quarter should track one end of the bracket, not the
midpoint. When only one edition is available the check still runs against it.

The census side is `data/interim/beneficiary_exposure_north_202507.csv`, summed
per `SG_UF`. That file is already medical-only, because the pipeline drops
dental-only coverage upstream, which is the same scope as table 4.

#### Supplying the files

Place both editions in `data/raw/ans/caderno/` (git-ignored, like all data in
this project), or point `--caderno-dir` elsewhere. The loader sniffs the file
rather than trusting the extension, and reads three shapes:

- an HTML document saved as `.xls`, which is how Brazilian public bodies
  commonly publish these
- delimited text saved as `.xls`
- a real binary workbook, which needs pandas and an Excel engine

For a binary workbook with no engine installed, the check skips with an
instruction rather than failing: export table 4 beside the original as
`caderno_set25.table4.csv` (or `caderno_dez25.table4.csv`), a two-column
export of state name and beneficiaries, and the check reads that instead.

Table 4 is located by its `Tabela 4` heading and read up to the next numbered
table. That window matters, because the Caderno lists the same state names in
several tables and the first number beside "Acre" is a different quantity in
each. A hand-exported file with no heading is read as a single table. If such a
file contains two equally large blocks of state rows, the check reports that
table 4 could not be identified rather than guessing: a harness reporting no
number is recoverable, one reporting the wrong number is not.

### `--selftest`

`--selftest` runs every check against deliberately broken samples: a sealed set
one municipality short, a manifest and a frame that seal different
municipalities, a zero-padded manifest that must still agree, a municipality
labelled both development and sealed, a target column left unscaled, an
inverted `rate_per_link`, a state named in `Tabela 3` that must not shadow its
table 4 row, an ambiguous headingless sheet, and a frozen count of 186. It also
asserts the inverse, that correct values are not flagged, so a clean report
means the artifact is clean rather than the harness being blind.

It is stdlib-only and needs no project data, which is what lets CI run it on a
bare Python image. The `artifact-8-qa-selftest` job in `.gitlab-ci.yml` runs it
on every push and merge request.

### Changing what it checks

Everything editable lives in `src/qa/qa8_config.py`: the reference month, the
expected split sizes, the canonical identifier width, the target formula's
scale and tolerance, the Caderno editions and their competencies, the table-4
marker, the tolerance percentage and the state-name lookup. It is kept separate
from `qa_config.py` on purpose, so a new Artifact 8 check never moves the
frozen Artifact 7 configuration.

### Known limits

The harness compares totals, not distributions: a state whose total matches
table 4 while its municipalities are misallocated internally would pass. It
also cannot read a binary `.xls` without pandas and an Excel engine, which is
why the CSV-export path exists.
