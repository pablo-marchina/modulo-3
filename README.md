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

This project does not include a deployed web application; the dashboard runs from the notebooks in `notebooks/`.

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
3. Run the notebooks in order, starting from `notebooks/1_data_download.ipynb`, which fetches every raw ANS and partner source automatically. No manual `.csv` upload is needed locally.

Raw and partner data are intentionally excluded from this repository by `.gitignore` (see `documents/documentation.md` for the data-protection policy), so a fresh clone has none of the `.csv`/`.xlsx` files under `data/` until notebook 1 is run.

> If running in Google Colab instead, save a copy of each notebook to your own Google Drive first, since changes made to a notebook opened directly from a shared link are not saved.

## 🧪 Artifact 7: Model Comparison

The final model-comparison notebook is `notebooks/7_model_comparison.ipynb`. It compares the stratified-rate benchmark with five supervised candidate families using the July 2025 V2 modeling snapshot, municipality-grouped cross-validation, frozen development-only tuning, explainability evidence, and a one-shot sealed-holdout confirmation after the decision rule is frozen.

**Local reproducibility**

1. Run `pixi install` from the repository root.
2. Generate or place the controlled V2 inputs through `notebooks/1_data_download.ipynb` and `notebooks/2_data_pipeline.ipynb`. The required modeling artifact is `modeling_dataset_v2_202507.csv`; raw/partner files remain git-ignored.
3. Run `pixi run reproduce-art7` to validate the locked environment, dataset fingerprint, canonical evidence artifacts, and figures.
4. Open `notebooks/7_model_comparison.ipynb` with the pixi-managed kernel for an end-to-end interactive review.

**Google Colab**

The same `.ipynb` file is the submitted Colab artifact and requires no format conversion. Save a copy to Google Drive, provide the controlled V2 inputs in the configured Drive folder, and run the notebook from the first cell. The setup cell detects Colab, mounts Drive, and fails early when the required V2 dataset is unavailable rather than substituting synthetic evidence. Confidential partner identifiers must be supplied through environment/configuration and must never be committed.

The canonical model-comparison evidence is stored under `assets/model_comparison/results/`, with figures under `assets/model_comparison/figures/`. The release uses reference month `202507`; the exact submitted commit SHA should be recorded only after the final post-merge QA/reproduction gate.

## 🗃 Release History

The repository history documents sprint evolution through Git commits and merge requests. The current model-comparison release supersedes the earlier Sprint 3 baseline comparison while preserving the earlier notebooks as historical evidence.

* [Sprint 3 / Artifact 6] Data preparation and modeling (Regression, Decision Tree, Random Forest baselines), documentation §3/§4.3.
* [Sprint 2 / Artifact 3 & 5] Data exploration, preprocessing, hypothesis testing, normality/scaling analysis.
* [Sprint 1] Business understanding documentation (SWOT, personas, risk register, privacy policy).

## 📋 License

<img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/cc.svg?ref=chooser-v1"><img style="height:22px!important;margin-left:3px;vertical-align:text-bottom;" src="https://mirrors.creativecommons.org/presskit/icons/by.svg?ref=chooser-v1"><p xmlns:cc="http://creativecommons.org/ns#" xmlns:dct="http://purl.org/dc/terms/"><a property="dct:title" rel="cc:attributionURL" href="https://github.dev/Intelihub/Template_M3">Predictive Model of Potential Patient Demand</a> by Anna Castellini, Leonardo Blagevitch, Guilherme Nunes, Maria Clara Bosschart, Matheus Almeida, Oscar Luiggi, Pablo Marchina, and Victoria Garcia (Inteli, Group 03) is licensed under <a href="http://creativecommons.org/licenses/by/4.0/?ref=chooser-v1" target="_blank" rel="license noopener noreferrer" style="display:inline-block;">Attribution 4.0 International</a>.</p>
