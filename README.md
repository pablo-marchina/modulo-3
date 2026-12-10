# Pathways — Healthcare Demand Forecasting

Team project for the Inteli/Daiichi Sankyo academic partnership, estimating specialized breast-cancer care utilization in Brazil’s North Region using public private-insurance claims data.

**Methods:** temporal holdout validation, exposure-weighted MAE, stratified-rate baselines, classical machine learning and AutoML. A transparent rate table was selected because no challenger satisfied the pre-registered improvement rule; the official pooled MAE was 0.6652 (reported result, not independently reproduced here).

**Development AutoML:** FLAML compared nine classical learners using municipality-grouped cross-validation. The histogram gradient boosting champion reduced development WMAE from 1.1023 to 1.0538 (~4.4%); it did not replace the official benchmark in the August–December 2025 temporal test. [Search report](assets/final_model/automl_search_202507.md).

**Temporal research extension — V6/V8:** the team investigated an exploratory AutoETS signal attributed in the project plan to Pablo Marchina. The subsequent seasonal level-ETS candidates used prior-year service factors and factor shrinkage. V6 reported an 8.90% pooled WMAE reduction on eight previously unseen 2022 months; V8, using adaptive shrinkage, reported 10.95% on the now-seen 2022 retrospective (0.1983 to 0.1766, 95% cluster-bootstrap interval 7.11%–15.10%). V8 remains a finalist, not an adopted model; the clean 2026 final and adoption gates remain pending in the recorded protocol. Team attribution is retained; the original exploratory implementation is not recoverable from this repository.

[Temporal plan](documents/extras/temporal/mission-comparison-autoetl-arima.md) · [V6 report](documents/extras/temporal/temporal_honest_test_status.md) · [V8 specification](documents/extras/temporal/temporal_addendum_05.md) · [V8 retrospective](assets/temporal/temporal_honest_test_v8.md) · [Notebook 9](notebooks/9_temporal_forecast.ipynb) · [Implementation](src/temporal/seasonal_ets.py).

**Project deliverables:** prediction base, team-access dashboard, notebooks and technical report. [Demo video](https://youtu.be/pL60qyPZt9U) · [Dashboard](https://g03-dashboard.vercel.app) (team login required).

**Evidence:** [final model decision](assets/final_model/final_model_decision_art8.md) · [test execution disclosure](assets/final_model/out_of_time_run_report_2025.md) · [final notebook](notebooks/8_final_model.ipynb).

The test was repeated in a second environment, contrary to the literal one-shot protocol; the recorded decision did not change. The target is claims-based utilization, not individual patients. The evaluation and operational fits are distinct. Team attribution and the original academic record remain below.

## Results across distinct evaluation protocols

| Experiment | Baseline | Candidate | Interpretation |
| --- | ---: | ---: | --- |
| July 2025 grouped development WMAE | 1.1023 | 1.0538 (FLAML/HGB) | Development advantage, not official adoption |
| Aug–Dec 2025 official temporal WMAE | 0.6652 | 0.6688 (AutoML) | Benchmark retained |
| 2022 retrospective WMAE | 0.1983 | 0.1766 (V8) | 10.95% lower, finalist only |

```mermaid
flowchart LR
 A[Public claims and exposure panel] --> B[Prior-year service seasonality]
 B --> C[Deseasonalized level ETS]
 C --> D[Adaptive factor shrinkage]
 D --> E[Forecast and rolling-origin evaluation]
```

The V8 retrospective is already observed; the clean 2026 final remains pending in the registered protocol. The official model remains unchanged. The temporal study plan attributes the initial exploratory AutoETS signal to Pablo; V6/V8 implementation and results are team work.

[Original dashboard gallery](assets/dashboard/screenshots/) · [V8 result table](assets/temporal/temporal_honest_test_v8.md) · [Technical case study](https://pablo-marchina.github.io/case-studies.html#pathways).


---

# Inteli - Institute of Technology and Leadership

<p align="center">
<a href= "https://www.inteli.edu.br/"><img src="assets/inteli.png" alt="Inteli - Institute of Technology and Leadership" border="0"></a>
</p>

# Predictive Model of Potential Patient Demand

## Group 03 - Pathways

## :student: Team Members

- [Anna Mesquita Castellini](https://www.linkedin.com/in/annacastellini/)
- [Guilherme Nunes Fernandes e Silva](https://www.linkedin.com/in/guilhermenunesfernandesesilva)
- [Leonardo Guedes Paiva Blagevitch](https://www.linkedin.com/in/leonardo-blagevitch/)
- [Maria Clara Bosschart Artêncio](https://www.linkedin.com/in/clara-bosschart-a312bb333/)
- [Matheus Viana de Almeida](https://www.linkedin.com/in/matheus-viana-de-almeida/)
- [Oscar Emile Joseph Luiggi](https://www.linkedin.com/in/oscar-luiggi/)
- [Pablo Marchina](https://www.linkedin.com/in/pablo-marchina/)
- [Victória Garcia dos Santos](https://www.linkedin.com/in/victoria-g-8541743aa/)

## :teacher: Advisor and Instructors

- Advisor: [Camila Naves Arantes](https://www.linkedin.com/in/camilanarantes/)
- Computing: [Wesley da Silva Santos](https://www.linkedin.com/in/silva-wesley/)
- Business: [Marcelo de Paula do Desterro Gorini](https://www.linkedin.com/in/marcelodesterro/)
- Leadership: [Filipe Gonçalves de Souza Nogueira da Silva](https://www.linkedin.com/in/filipe-gon%C3%A7alves-08a55015b/)
- UX: [Heloisa Caroline de Souza Pereira Candello](https://www.linkedin.com/in/heloisacandello/)
- Math: [Henrique Mohallem Paiva](https://www.linkedin.com/in/henrique-mohallem-paiva-6854b460/)

## 📝 Description

This project, by Pathways (Group 03), builds a predictive model and a dashboard for Daiichi Sankyo, a Japanese pharmaceutical company with operations in Brazil. They show where specialized breast-cancer care is likely to be used by people with private health insurance in Brazil's North Region. The company can already estimate this when an insurer and its hospitals belong to the same group and share data. Most insurers in the region do not, and for them the company had no way to tell how much care a city and a patient profile are likely to need.

The project answers that with public data from the National Regulatory Agency for Private Health Insurance (ANS), which records the healthcare events billed to private insurers. For each municipality, type of care (imaging, biopsy and diagnostics, radiotherapy, hormonal and targeted therapy, and other procedures), age group and sex, the model estimates how many of these events to expect per 1,000 insured people. It measures billed care, not individual patients: one person can generate several events, and care paid out of pocket or delivered by the public health system (SUS) is outside the data.

Several machine learning models, including an automatic search over many model types, were compared with a simple table of average rates by state, type of care, age group and sex. To choose fairly, the team fixed the rules in advance and tested every candidate once on five months none of them had seen, August to December 2025. No model beat the table by the agreed margin, and the table was the most accurate overall on those months, so the final model is the table itself: easy to explain and easy to check.

The project delivers three things: a prediction base, a spreadsheet with the expected events and rates for every municipality, type of care, age group and sex; a live dashboard at https://g03-dashboard.vercel.app, which shows the estimates by region and profile, ranks municipalities and lets the team add new months of data; and documented notebooks, ending in `notebooks/8_final_model.ipynb`, that show how every result was produced. The partner's own market data is confidential: it is never stored in this repository or shown on the dashboard.

## 🎥 Demo Video

The demo video (up to 2 minutes, narrated and subtitled) is on YouTube: [https://youtu.be/pL60qyPZt9U](https://youtu.be/pL60qyPZt9U).


The dashboard is live at https://g03-dashboard.vercel.app. It opens in any browser, on a computer or a phone, and requires a team login: accounts are created by the team (`dashboard-create-user`), with no public signup. The two-minute demo path is in `dashboard/DEMO.md`, and screenshots of every view are in `assets/dashboard/screenshots/`.

## 📁 Project Structure

Root folders and files:

- <b>README.md</b>: this file, a general guide to the project.

- <b>assets</b>: images, media and the generated evidence behind the documentation and notebooks (`assets/final_model/` for Artifact 8, `assets/data_quality/` for the count-only identifier and network gate summaries, `assets/model_comparison/` for the frozen Artifact 7 release, `assets/dashboard/screenshots/` for the dashboard views, and one folder per earlier notebook).

- <b>config</b>: thresholds committed before a run, such as the identifier and network gate thresholds in `config/gates_v2.json` and the frozen protocols and addenda of the temporal forecasting extension (`config/temporal_*.json`).

- <b>dashboard</b>: the interactive dashboard. `dashboard/backend/` is the FastAPI service (contract in `dashboard/API.md`) and `dashboard/frontend/` is the Next.js web interface. Its own icons and UI assets stay inside this folder.

- <b>data</b>: raw and interim data, created locally when the notebooks run. Git-ignored on purpose (only a placeholder is tracked), because raw and partner data are never committed.

- <b>documents</b>: the project documentation (`documents/documentation.md`, the master report) and supporting documents in `documents/extras/`, among them the monthly-refresh policy (`documents/extras/refresh_month_policy.md`) and the protocol, plan, audits and results of the temporal forecasting extension (`documents/extras/temporal/`).

- <b>notebooks</b>: the Jupyter/Colab notebooks, numbered in execution order (data download, data pipeline, exploration, preprocessing, hypotheses, modeling, the Artifact 7 model comparison, the Artifact 8 final model and the temporal forecasting extension in `9_temporal_forecast.ipynb`), plus `normal_distribution_hypothesis_testing.ipynb`, the normality and scaling analysis.

- <b>scripts</b>: command-line entry points behind the `pixi` tasks, such as the data rebuild, the reproduction, release and publication checks, the AutoML search and the 2025 panel builder.

- <b>src</b>: reusable Python code. `src/evaluation/` holds the shared metrics module, `src/final_model/` the Artifact 8 code (configuration, scoring contract, overfitting diagnostics, uncertainty, segmentation, metrics by service, seasonality), `src/business/` the plan-by-city post-stratification, `src/reporting/` the prediction-base Excel writer, `src/qa/` the QA harnesses, `src/audit/` the temporal-coverage audit and the identifier and network gates, and `src/temporal/` the temporal forecasting extension.

- <b>tests</b>: data-free tests that run without project data, on synthetic fixtures only. They cover the scoring contract, the 2025 panel builders, seasonality, the out-of-time test and the final decision rule, post-stratification conservation and provider allocation, the ranking and its Pareto columns, identifier normalization and the network gates, upload validation and the monthly refresh, the final figures and the Colab explorer.

- <b>pixi.toml</b> and <b>pixi.lock</b>: the environment and the task definitions; <b>.env.example</b>: the names of the environment variables to set locally; <b>.gitignore</b>, <b>.gitattributes</b>, <b>.gitlab-ci.yml</b> and <b>.gitlab</b>: repository and CI configuration.

## 💻 Running the Project

**See the results without running anything.** The dashboard is live at https://g03-dashboard.vercel.app.

**Run the final model notebook.** `notebooks/8_final_model.ipynb` presents the final model and the evidence behind it. It reads only result files already committed under `assets/`, so it needs no ANS or partner data and no download.

- **On Google Colab:** download the repository from GitLab (Code, then download the source code as a ZIP), unzip it, rename the folder to `inteli-g03` and upload it to your Google Drive, so its path is `MyDrive/inteli-g03/`. Open `notebooks/8_final_model.ipynb` from there in Colab and choose Runtime, then Run all. The setup cell mounts Drive and installs the one package Colab lacks.
- **Locally:** install [pixi](https://pixi.sh) and run `pixi install` from the repository root, then open the notebook in VS Code with the pixi-managed Python interpreter selected and run all cells.

**Rebuild everything from the data.** The full pipeline, from the ANS download to the model comparison, uses the [pixi](https://pixi.sh) environment. Locally:

1. Install pixi, then run `pixi install` from the repo root to set up the environment declared in `pixi.toml`/`pixi.lock` (pandas, numpy, scipy, matplotlib, seaborn, scikit-learn, and the notebook tooling).
2. Open the notebooks in VS Code with the pixi-managed Python interpreter selected (the environment ships the Jupyter kernel, not JupyterLab).
3. Run the notebooks in order, starting from `notebooks/1_data_download.ipynb`, which fetches every public ANS source automatically. The partner's market-share export is the one exception: it is confidential and its link is never stored in this repository, so it is downloaded by hand once (see *Partner data access* below).
4. Notebook 9, the temporal forecasting extension, also reads monthly panels that notebooks 1 and 2 do not build. Build them once, after notebook 2 (the builders reuse its July 2025 municipality split):

   ```bash
   pixi run build-panel-2025                                # 2025 monthly ANS files
   pixi run build-panel-v2-2025                             # data/interim/panel_2025/
   pixi run panel-multi --years 2023,2024
   pixi run panel-multi-v2 --years 2023,2024                # data/interim/panel_2023_2024/
   pixi run panel-multi --years 2018,2019,2020,2021,2022
   pixi run panel-multi-v2 --years 2018,2019,2020,2021,2022 # data/interim/panel_2018_2022/
   ```

   The 2018-2022 panel is the held-out check of the notebook. ANS publishes the consolidated beneficiary census only from May 2021, so for 2018-2022 `panel-multi` reports the census files before that month, and any other file ANS does not serve, as missing and exits with an error. That is expected: `panel-multi-v2` marks those months BLOCK and builds the rest, and the notebook scores 2022. The details are in `documents/extras/temporal/temporal_honest_test_status.md`.

**Data volume and runtime.** Notebook 1 downloads the ANS open-data files and extracts the partner's market-share export (a zip of about 470 MB); once downloaded and extracted, `data/raw/` takes about 7.4 GB, so the first run is dominated by download time and depends on the connection. After that, each notebook runs in a few minutes on a laptop: notebook 7, the longest, takes about 5 minutes in the locked pixi environment (measured on an Apple-silicon laptop), and `pixi run reproduce-art7` adds the V2 dataset rebuild to that.

**Partner data access.** The market-share export is confidential. It comes from a Drive folder that the partner administers, so its sharing settings are the partner's decision, not the team's. What the team controls is the link: it is never written into this repository, and the CI job `no-private-drive-links` fails if one is added. Ask the team for access. Notebook 1 Section 5 reads it from whichever place the runtime can reach:

- **Locally**, download the `.zip` once from that folder and save it into `data/raw/partner/` without renaming it. Section 5 extracts it from there and skips the whole step on later runs. If the zip is missing, the cell says exactly what to do instead of failing obscurely.
- **On Colab**, add a shortcut to the partner's folder inside the repository copy on Drive, named `partner_restricted`. Section 5 mounts Drive and reads the zip in place, so nothing is copied or re-shared.

**When ANS revises a published month.** ANS sometimes republishes a past month. It republished the July 2025 beneficiary census of the North states on 2026-10-05, after the evidence in this repository was frozen. The project never absorbs a revision silently: `assets/modeling/manifests/modeling_dataset_v2_202507.expected.json` records the SHA-256 of the 25 ANS files the V2 table is built from, a few row counts taken from them, and the structure and SHA-256 of the V2 table itself. When they no longer match, `pixi run rebuild-modeling-v2`, `pixi run reproduce-art7` and notebook 7 stop and print what moved (for the 2026-10-05 revision, 200,880 beneficiary exposure rows against 200,734, and a V2 table of 19,890 rows against 19,880). There are two ways forward:

- **Reproduce the published numbers** with the inputs as they were before the revision. ANS does not keep old revisions online, so this needs a copy saved earlier, for example the `data/raw/ans/` tree of a run made before 2026-10-05. Put the files at the paths listed under `locked_hashes.source_sha256` in the lock, then run `pixi run rebuild-modeling-v2-cached`, which downloads nothing, rebuilds the V2 table and checks every input file and the table against the lock's hashes, and then `pixi run reproduce-art7-cached`, which reuses that table. Do not use `rebuild-modeling-v2` or `reproduce-art7` here: both download the current revision again. The 2025 panel of step 4 rebuilds July 2025 from its own download and stops if it disagrees with the July table in `data/interim/`, so build both from the same revision.
- **Rebaseline on the new revision**, as the team did on 2026-09-23 after the revisions listed under `known_upstream_revisions` in the lock. This is a reviewed code change, not a routine run, because an existing lock is never overwritten: in the lock, record the new source counts (`rebaseline_source_snapshot_observations`) and structure (`expected`) and remove `locked_hashes` and `accepted_validation`; change the expected row count where notebook 7 and `scripts/reproduce_art7_unified_comparison.py` hold it (19,880 today); then run `pixi run reproduce-art7-lock` to regenerate the Artifact 7 evidence and freeze the new hashes, update the affected numbers in `documents/documentation.md`, add the revision to `known_upstream_revisions` and a line to the Release History, and freeze a new release with `pixi run freeze-art7-release`. The Artifact 8 out-of-time test was run once by design and is not repeated; its committed result stays the record of the final-model decision. The figures from before the rebaseline stay available at the `art7-release` and `art8-evidence` tags.

Raw and partner data are intentionally excluded from this repository by `.gitignore` (see `documents/documentation.md` for the data-protection policy), so a fresh clone has none of the `.csv`/`.xlsx` files under `data/` until notebook 1 is run.

> If running in Google Colab instead, save a copy of each notebook to your own Google Drive first, since changes made to a notebook opened directly from a shared link are not saved.

## 🧪 Artifact 8: Final Model Commands

The Artifact 8 code lives in `src/final_model/` and runs through `pixi` tasks (`pixi install` first). Evidence is written to `assets/final_model/`. These commands read the July 2025 development table, so run `pixi run rebuild-modeling-v2` (or notebook 2) once beforehand.

| Command | What it does |
|---|---|
| `pixi run test-final-model` | Data-free tests of the scoring contract plus the self-check of the overfitting module. Needs no project data. |
| `pixi run automl-search` | Runs the classical-learners-only automatic search on the development rows and writes `assets/final_model/automl_search_202507.{json,md}`. |
| `pixi run overfitting-diagnostics` | Writes the train-vs-validation gap, repeated-fold and learning-curve report and its two figures (about 10 minutes). |
| `pixi run uncertainty-202507` | Writes the per-prediction dispersion ranges. |
| `pixi run metrics-by-service` | Writes the per-service metrics and the event-overlap audit. |
| `pixi run segment-municipalities` | Groups municipalities into three segments, shown next to the supervised estimate. |
| `pixi run build-panel-2025` | Downloads the 2025 monthly ANS panel (about 1 GB) into the git-ignored `data/raw/ans/panel_2025/` and checks that every file is complete. `build-panel-2025-cached` only validates. |
| `pixi run build-panel-v2-2025` | Builds one V2 modeling table per 2025 month by re-running the frozen July recipe (Git-ignored, under `data/interim/panel_2025/`) and writes the committed manifest `assets/modeling/manifests/panel_2025_manifest.json`. |
| `pixi run seasonality-2025` | Descriptive scan of whether each service's rate moves across the 2025 months by more than sampling noise; writes the report and figure to `assets/final_model/`. Nothing is fitted or predicted. |
| `pixi run build-prediction-base` | Builds the MVP prediction base, one row per period, municipality, service, age and sex, scored by the frozen stratified rate table (out of fold for development rows, sealed for holdout rows). The workbook stays out of Git; its summary is `assets/final_model/prediction_base_202507.json`. |
| `pixi run post-stratify-plan` | Splits the July 2025 municipality potential across operators and plans using the ANS beneficiary census. A post-stratification, not a model of plan behavior. |
| `pixi run network-gates` | Grades the identifier and network gates (PASS, WARN, BLOCK) on the re-extracted partner network (`pixi run extract-network` first, written to the Git-ignored `data/interim/network/`) and writes count-only summaries to `assets/data_quality/`. Needs the partner export locally. |
| `pixi run download-ans-caderno` | Downloads the ANS Caderno de Informação editions used as coverage context into the Git-ignored `data/raw/ans/caderno/`. |

The pre-registration that fixes how the final model is chosen is in `assets/final_model/preregistration_art8.md`.

## 📈 Artifact 7: Model Comparison (Section 4.4)

`notebooks/7_model_comparison.ipynb` is the executable model-comparison artifact for Artifact 7 and the source of every number in Section 4.4 of `documents/documentation.md`. It compares a transparent stratified-rate benchmark with five tuned candidates (Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, Gradient Boosting) under one municipality-grouped validation protocol, and it presents the one-shot sealed-holdout result.

**Objective.** Estimate the observed claims-based utilization rate per beneficiary municipality, service category, age bucket, and sex, and decide whether any tuned candidate beats the transparent benchmark at that grain.

**Run it locally.**

1. `pixi install`.
2. Generate the canonical dataset (see *Data prerequisite* below).
3. `pixi run reproduce-art7` runs the full reproduction (dataset fingerprint, comparison, artifacts) and rejects stale, holdout-scored, or machine-specific evidence. If it stops because ANS revised a source, see *When ANS revises a published month* in Running the Project. To open the notebook interactively, open it in VS Code with the pixi-managed interpreter selected.
4. `pixi run python src/qa/artifact7_qa.py --execute` re-runs the notebook from scratch and checks it against every evaluation criterion (metrics, models, tuning, text-code integration, writing and citations, reproducibility, release provenance); `pixi run check-art7-release` confirms the committed evidence still matches the frozen release manifest.

`check-art7-release` compares files by hash with the manifest frozen for the Artifact 7 release, so run it on a clean checkout of the `art7-release` tag (`git switch --detach art7-release`), with the July 2025 data from notebooks 1 and 2 in `data/` as published before the 2026-10-05 revision (see *When ANS revises a published month* above). It does not pass on `main`, and is not meant to: the publication commit cleared every notebook's outputs, and later commits changed notebook 7 and `pixi.lock`. Steps 3 and 4 regenerate the notebook and the files under `assets/model_comparison/`, and the regenerated Poisson Regression, Random Forest and Decision Tree outputs can differ from the committed ones in late decimals depending on the machine and its thread count, within the tolerance the reproduction accepts. After either step, restore the committed evidence with `git checkout -- assets/ notebooks/7_model_comparison.ipynb` before running the release check; otherwise its hash comparison fails even though nothing is wrong.

**Open in Colab.** Copy the repository to `MyDrive/inteli-g03/` in your Google Drive (so `MyDrive/inteli-g03/notebooks/`, `assets/` and `src/` exist) and put the interim CSVs listed below in `MyDrive/inteli-g03/interim/`. Then open `MyDrive/inteli-g03/notebooks/7_model_comparison.ipynb` in Colab and run all cells. The notebook detects Colab, mounts Drive, installs the two packages Colab lacks (`gdown`, `tabulate`), reads the shared evaluation module, the dataset lock and the committed frozen results from the repository copy, and writes its exports to `MyDrive/inteli-g03/assets/model_comparison/`, exactly as a local run does. Both Drive paths can be changed in the "Runtime and path configuration" cell. No format conversion is needed.

Notebooks 1 and 2 run on Colab the same way, and resolve their own roots rather than assuming a working directory. Notebook 1 writes the raw ANS tree to `/content/inteli-g03-data/raw` on the runtime's own disk, because at about 7.4 GB it is both slow to write to Drive and larger than a 15 GB Drive account holds, and every file in it can be downloaded again. Notebook 2 reads that tree and writes its much smaller interim outputs to `MyDrive/inteli-g03/interim/`, which is where notebook 7 reads them and which outlives the runtime. The raw tree does not: a recycled runtime means notebook 1 has to run again before notebook 2.

**What a Colab run is and is not.** Colab is supported for reading and re-running the notebooks, and the paths, the Drive mount and the partner-folder shortcut are built for it. It is not an environment that reproduces the committed numbers. `pixi.toml` pins Python 3.14 with `pandas>=3.0.5`, `numpy>=2.5.2` and `scikit-learn>=1.9.0`, while a stock Colab image currently runs Python 3.12 with older versions of all three; notebook 7's version cell reports that gap as informative rather than fatal, on purpose, so the notebook still runs. Treat figures from a Colab run as indicative only. The locked pixi environment is the reference for every number in `documents/documentation.md` section 4.4 and under `assets/model_comparison/`, and `pixi run check-art7-release` is the check that holds them, so reproduction claims should be made from a local `pixi` run rather than from Colab.

**Data prerequisite.** The notebook reads four analysis-ready CSVs for reference month July 2025, all generated by `notebooks/2_data_pipeline.ipynb` into `data/interim/`: `breast_cancer_north_202507.csv`, `beneficiary_links_north_202507.csv`, `beneficiary_exposure_north_202507.csv` and the canonical V2 modeling table `modeling_dataset_v2_202507.csv`. The V2 table can also be rebuilt with `pixi run rebuild-modeling-v2`, and the notebook checks it against `assets/modeling/manifests/modeling_dataset_v2_202507.expected.json` before producing any number. None of these files is committed, since `data/` is git-ignored.

**Confidentiality.** Raw ANS/TISS sources and the partner's market-share exports are never committed. Keep them in the git-ignored `data/` tree, and never re-share the partner's export or its link; see `documents/documentation.md` for the data-protection policy.

**Release.** The audited Artifact 7 package is frozen with `pixi run freeze-art7-release` on the commit that is submitted (merged to `main`), which writes `assets/model_comparison/results/art7_release_manifest_202507.{json,md}` naming that commit; `pixi run check-art7-release` verifies it later without writing anything. The release was frozen before the publication commit cleared the notebook outputs, so the check passes on the `art7-release` tag, not on `main`.

## 📊 Artifact 8: Dashboard API

`dashboard/backend/` is a FastAPI service that exposes the frozen quantitative results to the
dashboard. The frozen contract is `dashboard/API.md`. It runs in its own pixi
environment, separate from the notebooks:

```bash
pixi install -e dashboard
pixi run -e dashboard dashboard-migrate   # schema (Alembic)
pixi run -e dashboard dashboard-seed      # model cards (real) + synthetic fixture
pixi run -e dashboard dashboard-dev       # uvicorn on http://127.0.0.1:8000
pixi run -e dashboard dashboard-test      # pytest, in-memory SQLite
pixi run -e dashboard dashboard-bundle-art7  # refresh the committed ART-7 snapshot
pixi run -e dashboard-load dashboard-load-neon  # load the real July development rows
```

The Neon Postgres connection string lives only in `dashboard/backend/.env` locally and in
Vercel's environment settings when deployed; it is never committed. Nothing derived from the
partner's market-share export is ever loaded into that store. The rule and its enforcement are
documented in `dashboard/API.md` and `dashboard/backend/README.md`. On a fresh seed the API serves
`model_card` from the real frozen evidence and `potential`/`segments`/`plan_city` from a
clearly labelled synthetic fixture.

## ✅ Tests and Publication Checks

Both commands are data-free: they run on synthetic fixtures and tracked files only, so they work on a fresh clone with no project data and run in CI on every push.

```bash
pixi run -e dashboard test-invariants   # scoring, post-stratification conservation, Pareto columns, id normalization, upload validation
pixi run check-publication              # the publication criteria
pixi run check-publication -- --strict  # the above, failing on the amber rules too
pixi run check-publication -- --selfcheck  # the rules against each other, not against the repo
pixi run check-publication -- --final   # the above, plus the release deliverables
pixi run prepare-publication            # clear every notebook's outputs, then run the check with --final
```

`check-publication` checks the repository against the Inteli Project Office publication criteria for Module 3 and changes nothing. It reports each rule as `BLOCK`, which fails the run, or `WARN`, which does not block publication and fails only under `--strict`.

It checks the required folders, the data-protection `.gitignore` patterns, that no data file is tracked, that the README names the project and group and carries every required section with a 150-600 word description, that every team member carries a profile link, that the licence is Creative Commons Attribution 4.0 International naming the project and Inteli, that `documents/documentation.md` has its title block, table of contents and references, that every relative link in both documents resolves, and that no private Drive link is committed. The amber rules are the template `instruction.txt` files and anything but a notebook at the `notebooks/` root.

`--final` adds the two release deliverables, the demo-video link and empty notebook outputs. Both are outstanding throughout development, so gating every push on them would block the team; `prepare-publication` is the pre-submission step that clears the outputs and then re-checks. Four criteria still need a human: that the demo-video link resolves, that the README's run instructions work, that the notebooks execute every cell, and that documentation.md's sections are substantively filled in.

## 🗃 Release History

The repository history documents sprint evolution through Git commits and merge requests. Each sprint below lists what it released and the date it reached `main`; the Artifact 7 release is also tagged `art7-release`.

* [Sprint 5 / Artifacts 8-10, 2026-10-06] Final model selected by a one-shot test on August to December 2025 whose rules were fixed in advance: the stratified-rate table, which no challenger beat by the agreed margin (`assets/final_model/final_model_decision_art8.md`). Also delivered: `notebooks/8_final_model.ipynb`, the prediction base, the overfitting, uncertainty and explainability reports, the 2025 monthly panel, the live dashboard (FastAPI backend and Next.js frontend on Vercel), the Colab results explorer, the publication-criteria fixes and the final documentation. Released to `main` on 2026-10-06; the full executed run of notebook 8 is tagged `art8-evidence`.
* [Sprint 4 / Artifact 7, 2026-09-26] Model comparison (`notebooks/7_model_comparison.ipynb`, Section 4.4): stratified-rate benchmark against five tuned candidates, one-shot sealed-holdout result, QA harness and frozen release package (`art7-release`).
* [Sprint 3 / Artifact 6, 2026-09-12] Data preparation and modeling (Regression, Decision Tree, Random Forest baselines), documentation §3/§4.3.
* [Sprint 2 / Artifacts 3 and 5, 2026-08-29] Data exploration, preprocessing, hypothesis testing, normality/scaling analysis.
* [Sprint 1, 2026-08-15] Business understanding documentation (SWOT, personas, risk register, privacy policy).

## 📋 License

<img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/cc.svg?ref=chooser-v1"><img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/by.svg?ref=chooser-v1"><p xmlns:cc="http://creativecommons.org/ns#" xmlns:dct="http://purl.org/dc/terms/"><a property="dct:title" rel="cc:attributionURL" href="https://git.inteli.edu.br/graduacao/2026-2a/t24/g03">Predictive Model of Potential Patient Demand</a> by Anna Mesquita Castellini, Guilherme Nunes Fernandes e Silva, Leonardo Guedes Paiva Blagevitch, Maria Clara Bosschart Artêncio, Matheus Viana de Almeida, Oscar Emile Joseph Luiggi, Pablo Marchina, and Victória Garcia dos Santos (Inteli, Group 03 - Pathways) is licensed under <a href="http://creativecommons.org/licenses/by/4.0/?ref=chooser-v1" target="_blank" rel="license noopener noreferrer" style="display:inline-block;">Attribution 4.0 International</a>.</p>
