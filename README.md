# Inteli - Institute of Technology and Leadership

<p align="center">
<a href= "https://www.inteli.edu.br/"><img src="assets/inteli.png" alt="Inteli - Institute of Technology and Leadership" border="0"></a>
</p>

# Predictive Model of Potential Patient Demand

## Group 03

## :student: Team Members: 
- Anna Castellini
- Leonardo Blagevitch
- Guilherme Nunes
- Maria Clara Bosschart
- Matheus Almeida
- Oscar Luiggi
- Pablo Marchina
- Victoria Garcia

## 📝 Description

This project estimates potential patient demand for specialized healthcare services on behalf of Daiichi Sankyo, a Japanese pharmaceutical company with operations in Brazil. Daiichi Sankyo can already estimate demand when a health insurance operator is vertically integrated with the care provider, since both sides share the same corporate group and, with it, a direct data link. Most of the market is not vertically integrated, though, and without that link the company has no reliable way to anticipate how many patients in a given region and profile are likely to need a given treatment.

The project evaluates classical supervised regression families, including Poisson Regression, Decision Tree, Random Forest, Histogram Gradient Boosting with Poisson loss, and classical Gradient Boosting, against a transparent stratified-rate benchmark. The model target is an observed administrative utilization rate by service, region, and demographic profile rather than a literal unique-patient count. The clinical scope is narrowed to oncology, specifically the breast cancer treatment journey, and the geographic scope to Brazil's North Region.

The MVP delivers three things: a prediction base (Excel/CSV) of estimated demand per service and region, a basic interactive dashboard with region and profile filters, and documented source code (Jupyter/Colab notebooks) covering data treatment, exploratory analysis, and model metrics. The data pipeline combines ANS/TISS claims data with the partner's own market-share exports; raw and partner data are never committed to this repository, per the data-protection commitment described in `documents/documentation.md` and enforced by `.gitignore`.

The interactive dashboard is served by a FastAPI backend under `dashboard/` (contract in `dashboard/API.md`), backed by a Postgres store. The frontend is built against that API, and the notebooks remain the source of the frozen Artifact 7 evidence it serves.

## 📁 Project Structure

Explanation of project root main folders and files:

- <b>readme.md</b>: this file serves as a general guide and explanation of the project (the one you're reading now).

- <b>assets</b>: contains all images and media used in the notebooks and documentation.

- <b>documents</b>: contains all project-related documents are stored here.

- <b>notebooks</b>: contains all Jupyter Notebooks created for project development.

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

## 🗃 Release History

The repository history documents sprint evolution through Git commits and merge requests. The current model-comparison release supersedes the earlier Sprint 3 baseline comparison while preserving the earlier notebooks as historical evidence.

* [Sprint 3 / Artifact 6] Data preparation and modeling (Regression, Decision Tree, Random Forest baselines), documentation §3/§4.3.
* [Sprint 2 / Artifact 3 & 5] Data exploration, preprocessing, hypothesis testing, normality/scaling analysis.
* [Sprint 1] Business understanding documentation (SWOT, personas, risk register, privacy policy).

## 📋 License

<img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/cc.svg?ref=chooser-v1"><img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/by.svg?ref=chooser-v1"><p xmlns:cc="http://creativecommons.org/ns#" xmlns:dct="http://purl.org/dc/terms/"><a property="dct:title" rel="cc:attributionURL" href="https://github.dev/Intelihub/Template_M3">Predictive Model of Potential Patient Demand</a> by Anna Castellini, Leonardo Blagevitch, Guilherme Nunes, Maria Clara Bosschart, Matheus Almeida, Oscar Luiggi, Pablo Marchina, and Victoria Garcia (Inteli, Group 03) is licensed under <a href="http://creativecommons.org/licenses/by/4.0/?ref=chooser-v1" target="_blank" rel="license noopener noreferrer" style="display:inline-block;">Attribution 4.0 International</a>.</p>
