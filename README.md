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

This project estimates potential demand for specialized healthcare services on behalf of Daiichi Sankyo, a Japanese pharmaceutical company with operations in Brazil. The company can already estimate demand when a health insurance operator is vertically integrated with the care provider, because both share a corporate group and a direct data link. Most of the market is not vertically integrated, and without that link the company cannot anticipate how much care a region and a patient profile are likely to need.

The model predicts `rate_per_1000`, the healthcare events billed for a profile per 1,000 active beneficiaries. This is an administrative, claims-based utilization proxy for demand, not a count of unique patients. It works at the grain of beneficiary municipality, service, age bucket and sex. The clinical scope is oncology, specifically the breast cancer treatment journey, and the geographic scope is Brazil's North Region. Only classical machine learning is used: a transparent stratified-rate benchmark is compared with Poisson Regression, Decision Tree, Random Forest, Histogram Gradient Boosting with Poisson loss, Gradient Boosting and one champion from a classical-learners-only automatic search. Because the held-out municipalities were already used once in the model comparison, the final model is chosen by a pre-registered, one-shot out-of-time test on August to December 2025. That test has not run yet: it runs at the end of Sprint 5, and the chosen model is named here once it has (placeholder, to be filled at release). Until then, the recommendation is the stratified-rate benchmark from the July comparison.

The project delivers three things. The first is a prediction base (Excel/CSV) of estimated utilization per municipality, service, age and sex. The second is a basic interactive dashboard with region and profile filters, built under `dashboard/` as a FastAPI backend that serves the model output and a Next.js frontend that reads the deployed API (see the Artifact 8: Dashboard API section and `dashboard/frontend/README.md`). The third is documented source code (Jupyter/Colab notebooks) covering data treatment, exploratory analysis, model comparison and the final model. The data pipeline combines ANS/TISS claims data with the partner's own market-share exports. Raw and partner data are never committed to this repository, per the data-protection commitment described in `documents/documentation.md` and enforced by `.gitignore`.

## 🎥 Demo Video

The demo video (up to 2 minutes, narrated and subtitled) is on YouTube: link to be added at release.

The dashboard is live at https://g03-dashboard.vercel.app. It opens in any browser, on a computer or a phone, and requires a team login: accounts are created by the team (`dashboard-create-user`), with no public signup. The two-minute demo path is in `dashboard/DEMO.md`, and screenshots of every view are in `assets/dashboard/screenshots/`.

## 📁 Project Structure

Root folders and files:

- <b>README.md</b>: this file, a general guide to the project.

- <b>assets</b>: images, media and the generated evidence behind the documentation and notebooks (`assets/final_model/` for Artifact 8, `assets/model_comparison/` for the frozen Artifact 7 release, `assets/dashboard/screenshots/` for the dashboard views, and one folder per earlier notebook).

- <b>dashboard</b>: the interactive dashboard. `dashboard/backend/` is the FastAPI service (contract in `dashboard/API.md`) and `dashboard/frontend/` is the Next.js web interface. Its own icons and UI assets stay inside this folder.

- <b>data</b>: raw and interim data, created locally when the notebooks run. Git-ignored on purpose (only a placeholder is tracked), because raw and partner data are never committed.

- <b>documents</b>: the project documentation (`documents/documentation.md`, the master report) and supporting documents in `documents/extras/`.

- <b>notebooks</b>: the Jupyter/Colab notebooks, numbered in execution order (data download, data pipeline, exploration, preprocessing, hypotheses, modeling and the Artifact 7 model comparison).

- <b>scripts</b>: command-line entry points behind the `pixi` tasks, such as the data rebuild, the reproduction, release and publication checks, the AutoML search and the 2025 panel builder.

- <b>src</b>: reusable Python code. `src/evaluation/` holds the shared metrics module, `src/final_model/` the Artifact 8 code (configuration, scoring contract, overfitting diagnostics, uncertainty, segmentation, metrics by service), `src/qa/` the QA harnesses and `src/audit/` the temporal-coverage audit.

- <b>tests</b>: data-free tests that run without project data, on synthetic fixtures only. They cover the scoring contract, post-stratification conservation, the ranking Pareto columns, identifier normalization, upload validation and the panel builders.

- <b>pixi.toml</b> and <b>pixi.lock</b>: the environment and the task definitions; <b>.env.example</b>: the names of the environment variables to set locally; <b>.gitignore</b>, <b>.gitattributes</b>, <b>.gitlab-ci.yml</b> and <b>.gitlab</b>: repository and CI configuration.

## 💻 Running the Project

This project manages its environment with [pixi](https://pixi.sh). Locally:

1. Install pixi, then run `pixi install` from the repo root to set up the environment declared in `pixi.toml`/`pixi.lock` (pandas, numpy, scipy, matplotlib, seaborn, scikit-learn, and the notebook tooling).
2. Run `pixi run jupyter lab` (or open the notebooks in VS Code with the pixi-managed Python interpreter selected).
3. Run the notebooks in order, starting from `notebooks/1_data_download.ipynb`, which fetches every public ANS source automatically. The partner's market-share export is the one exception: it lives in a Drive folder shared with Inteli accounts only, so it is downloaded by hand once (see *Partner data access* below).

**Data volume and runtime.** Notebook 1 downloads the ANS open-data files and extracts the partner's market-share export (a zip of about 470 MB); once downloaded and extracted, `data/raw/` takes about 7.4 GB, so the first run is dominated by download time and depends on the connection. After that, each notebook runs in a few minutes on a laptop: notebook 7, the longest, takes about 5 minutes in the locked pixi environment (measured on an Apple-silicon laptop), and `pixi run reproduce-art7` adds the V2 dataset rebuild to that.

**Partner data access.** The market-share export is confidential and is held in a Drive folder shared with Inteli accounts only, so access is granted per Google account and there is no anonymous link anywhere in the code. Notebook 1 Section 5 reads it from whichever place the runtime can reach:

- **Locally**, download the `.zip` once from that folder, using the Inteli account that was granted access, and save it into `data/raw/partner/` without renaming it. Section 5 extracts it from there and skips the whole step on later runs. If the zip is missing, the cell says exactly what to do instead of failing obscurely.
- **On Colab**, add a shortcut to the restricted folder inside the repository copy on Drive, named `partner_restricted`. Section 5 mounts Drive and reads the zip in place, so nothing is copied or re-shared.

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

The pre-registration that fixes how the final model is chosen is in `assets/final_model/preregistration_art8.md`.

## 📈 Artifact 7: Model Comparison (Section 4.4)

`notebooks/7_model_comparison.ipynb` is the executable model-comparison artifact for Artifact 7 and the source of every number in Section 4.4 of `documents/documentation.md`. It compares a transparent stratified-rate benchmark with five tuned candidates (Poisson Regression, Decision Tree, Random Forest, HGB-Poisson, Gradient Boosting) under one municipality-grouped validation protocol, and it presents the one-shot sealed-holdout result.

**Objective.** Estimate the observed claims-based utilization rate per beneficiary municipality, service category, age bucket, and sex, and decide whether any tuned candidate beats the transparent benchmark at that grain.

**Run it locally.**

1. `pixi install`.
2. Generate the canonical dataset (see *Data prerequisite* below).
3. `pixi run reproduce-art7` runs the full reproduction (dataset fingerprint, comparison, artifacts) and rejects stale, holdout-scored, or machine-specific evidence. To open the notebook interactively, run `pixi run jupyter lab notebooks/7_model_comparison.ipynb`.
4. `pixi run python src/qa/artifact7_qa.py --execute` re-runs the notebook from scratch and checks it against every graded criterion (metrics, models, tuning, text-code integration, writing and citations, reproducibility, release provenance); `pixi run check-art7-release` confirms the committed evidence still matches the frozen release manifest.

`check-art7-release` compares the committed files by hash, so run it on a clean checkout. Steps 3 and 4 regenerate the notebook and the files under `assets/model_comparison/`, and the regenerated Poisson Regression, Random Forest and Decision Tree outputs can differ from the committed ones in late decimals depending on the machine and its thread count, within the tolerance the reproduction accepts. After either step, restore the committed evidence with `git checkout -- assets/ notebooks/7_model_comparison.ipynb` before running the release check; otherwise its hash comparison fails even though nothing is wrong.

**Open in Colab.** Copy the repository to `MyDrive/inteli-g03/` in your Google Drive (so `MyDrive/inteli-g03/notebooks/`, `assets/` and `src/` exist) and put the interim CSVs listed below in `MyDrive/inteli-g03/interim/`. Then open `MyDrive/inteli-g03/notebooks/7_model_comparison.ipynb` in Colab and run all cells. The notebook detects Colab, mounts Drive, installs the two packages Colab lacks (`gdown`, `tabulate`), reads the shared evaluation module, the dataset lock and the committed frozen results from the repository copy, and writes its exports to `MyDrive/inteli-g03/assets/model_comparison/`, exactly as a local run does. Both Drive paths can be changed in the "Runtime and path configuration" cell. No format conversion is needed.

Notebooks 1 and 2 run on Colab the same way, and resolve their own roots rather than assuming a working directory. Notebook 1 writes the raw ANS tree to `/content/inteli-g03-data/raw` on the runtime's own disk, because at about 7.4 GB it is both slow to write to Drive and larger than a 15 GB Drive account holds, and every file in it can be downloaded again. Notebook 2 reads that tree and writes its much smaller interim outputs to `MyDrive/inteli-g03/interim/`, which is where notebook 7 reads them and which outlives the runtime. The raw tree does not: a recycled runtime means notebook 1 has to run again before notebook 2.

**What a Colab run is and is not.** Colab is supported for reading and re-running the notebooks, and the paths, the Drive mount and the restricted-folder access are built for it. It is not an environment that reproduces the committed numbers. `pixi.toml` pins Python 3.14 with `pandas>=3.0.5`, `numpy>=2.5.2` and `scikit-learn>=1.9.0`, while a stock Colab image currently runs Python 3.12 with older versions of all three; notebook 7's version cell reports that gap as informative rather than fatal, on purpose, so the notebook still runs. Treat figures from a Colab run as indicative only. The locked pixi environment is the reference for every number in `documents/documentation.md` section 4.4 and under `assets/model_comparison/`, and `pixi run check-art7-release` is the check that holds them, so reproduction claims should be made from a local `pixi` run rather than from Colab.

**Data prerequisite.** The notebook reads four analysis-ready CSVs for reference month July 2025, all generated by `notebooks/2_data_pipeline.ipynb` into `data/interim/`: `breast_cancer_north_202507.csv`, `beneficiary_links_north_202507.csv`, `beneficiary_exposure_north_202507.csv` and the canonical V2 modeling table `modeling_dataset_v2_202507.csv`. The V2 table can also be rebuilt with `pixi run rebuild-modeling-v2`, and the notebook checks it against `assets/modeling/manifests/modeling_dataset_v2_202507.expected.json` before producing any number. None of these files is committed, since `data/` is git-ignored.

**Confidentiality.** Raw ANS/TISS sources and the partner's market-share exports are never committed. Keep them in the git-ignored `data/` tree and in the Inteli-restricted Drive folder; see `documents/documentation.md` for the data-protection policy.

**Release.** The audited Artifact 7 package is frozen with `pixi run freeze-art7-release` on the commit that is submitted (merged to `main`), which writes `assets/model_comparison/results/art7_release_manifest_202507.{json,md}` naming that commit; `pixi run check-art7-release` verifies it later without writing anything.

## 📊 Artifact 8: Dashboard API

`dashboard/backend/` is a FastAPI service that exposes the frozen quantitative results to the
ART-8 dashboard. The frozen contract is `dashboard/API.md`. It runs in its own pixi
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
documented in `dashboard/API.md` and `dashboard/backend/README.md`. Until the remaining ART-8
data tasks land, the API serves `model_card` from the real frozen evidence and
`potential`/`segments`/`plan_city` from a clearly labelled synthetic fixture.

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

`check-publication` grades the repository against *Avaliação de repositórios para publicação (Módulo 3)* and changes nothing. It reports each rule with the impact the grid gives it: `BLOCK` for the red rules, which fail the run, and `WARN` for the amber ones, which do not block publication and fail only under `--strict`.

It checks the required folders, the data-protection `.gitignore` patterns, that no data file is tracked, that the README names the project and group and carries every required section with a 150-600 word description, that every team member carries a profile link, that the licence is Creative Commons Attribution 4.0 International naming the project and Inteli, that `documents/documentation.md` has its title block, table of contents and references, that every relative link in both documents resolves, and that no private Drive link is committed. The amber rules are the template `instruction.txt` files and anything but a notebook at the `notebooks/` root.

`--final` adds the two release deliverables, the demo-video link and empty notebook outputs. Both are outstanding throughout development, so gating every push on them would block the team; `prepare-publication` is the pre-submission step that clears the outputs and then re-checks. Four grid criteria still need a human: that the demo-video link resolves, that the README's run instructions work, that the notebooks execute every cell, and that documentation.md's sections are substantively filled in.

## 🗃 Release History

The repository history documents sprint evolution through Git commits and merge requests. Each sprint below lists what it released; the Artifact 7 release is also tagged `art7-release`.

* [Sprint 5 / Artifacts 8-10] Final model chosen by a pre-registered one-shot out-of-time test, scoring contract, overfitting and uncertainty diagnostics, AutoML challenger, 2025 monthly panel, dashboard (FastAPI backend and Next.js frontend), publication-criteria fixes and the final documentation. In progress; released from `main` at the end of the sprint.
* [Sprint 4 / Artifact 7] Model comparison (`notebooks/7_model_comparison.ipynb`, Section 4.4): stratified-rate benchmark against five tuned candidates, one-shot sealed-holdout result, QA harness and frozen release package (`art7-release`).
* [Sprint 3 / Artifact 6] Data preparation and modeling (Regression, Decision Tree, Random Forest baselines), documentation §3/§4.3.
* [Sprint 2 / Artifacts 3 and 5] Data exploration, preprocessing, hypothesis testing, normality/scaling analysis.
* [Sprint 1] Business understanding documentation (SWOT, personas, risk register, privacy policy).

## 📋 License

<img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/cc.svg?ref=chooser-v1"><img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/by.svg?ref=chooser-v1"><p xmlns:cc="http://creativecommons.org/ns#" xmlns:dct="http://purl.org/dc/terms/"><a property="dct:title" rel="cc:attributionURL" href="https://git.inteli.edu.br/graduacao/2026-2a/t24/g03">Predictive Model of Potential Patient Demand</a> by Anna Mesquita Castellini, Guilherme Nunes Fernandes e Silva, Leonardo Guedes Paiva Blagevitch, Maria Clara Bosschart Artêncio, Matheus Viana de Almeida, Oscar Emile Joseph Luiggi, Pablo Marchina, and Victória Garcia dos Santos (Inteli, Group 03 - Pathways) is licensed under <a href="http://creativecommons.org/licenses/by/4.0/?ref=chooser-v1" target="_blank" rel="license noopener noreferrer" style="display:inline-block;">Attribution 4.0 International</a>.</p>
