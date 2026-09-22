## 1. Audit of current reference numbering

The References section (## 6. References, starting at line 1001) runs sequentially from [1] to [44] as list entries, with no gaps, no duplicates, and no out-of-order numbers. In-text citation markers, however, only go up to [39] ([1] … [39], including multi-citation groups like [3,5] and [28,29]) — entries [40]–[44] are this source pack's proposed sources, now appended to the reference list but not yet cited anywhere in the body text.

Highest number currently in use: [44] (Friedman JH. Greedy function approximation: a gradient boosting machine. Ann Stat. 2001;29(5):1189-1232.) as a list entry; [39] (Anderson TW, Darling DA. A test of goodness of fit. J Am Stat Assoc. 1954;49(268):765-769.) remains the highest number actually cited in-text. [36]–[39] (Shapiro–Wilk, SciPy, D'Agostino–Pearson, Anderson–Darling) were added to documentation.md's normality-testing discussion since this pack was first drafted, and [40]–[44] (this pack's proposed sources) have since been appended to the list — so any further additions to this pack should continue from [45].


## 2. Claims needing sourcing, and why each is in scope

The document's Modeling subsection (§4.3) is partially written: (a) Data organization/validation and (c) Model metrics are complete; the Random Forest baseline, gradient-boosting discussion, full hyperparameter-tuning writeup, explainability discussion, and §4.4/4.5 (Model Comparison, Evaluation) are still template placeholders (Remove this block at the end). This source pack therefore covers both:

Claims already written that need a citation tied to them (validation split methodology, MAE/RMSE/R² definitions, Decision Tree max_depth grid), and
Claims implied by the modeling plan but not yet drafted (Random Forest as leading candidate, gradient boosting as a natural next candidate, n_estimators/max_depth grid search mentioned at line 855, explainability needed per Roberto's/Lucas's personas and §4.5's placeholder, and overfitting language already used in the metrics table).
## 3. Source pack (Vancouver, continuing from [40])
### 3.1 Validation

Claim to support: the rationale for splitting training_table into training/validation/test (line 838–857) and, more generally, why a held-out validation set — rather than only a train/test split — is the correct way to select hyperparameters without contaminating the test estimate (line 855: "Validation selects hyperparameters without touching test").

[40] Kohavi R. A study of cross-validation and bootstrap for accuracy estimation and model selection. In: Proceedings of the 14th International Joint Conference on Artificial Intelligence, Vol 2. San Francisco: Morgan Kaufmann; 1995. p. 1137-1143.

Why this source: the foundational, most-cited comparative study establishing why held-out and cross-validated estimates (rather than resubstitution/training error) are required for unbiased model and hyperparameter selection — directly grounds the document's train/validation/test separation and the "validation selects hyperparameters, test is scored once" ordering.

### 3.2 Regression models

Claim to support: the Regression baseline (LinearRegression, lines 902–921), including the rank-deficient design matrix from unreduced one-hot encoding, the absence of a non-negativity constraint, and the interpretation of R² instability from a small validation set.

[41] Draper NR, Smith H. Applied Regression Analysis. 3rd ed. New York: Wiley; 1998.

Why this source: the standard reference for ordinary least-squares regression mechanics — coefficient interpretability under collinear/rank-deficient design matrices, and the behavior/limitations of R² as a fit statistic — both issues the Regression baseline paragraph raises.

### 3.3 Tree models

Claim to support: the Decision Tree baseline (DecisionTreeRegressor, lines 923–940) and the general premise (line 921) that a non-linear, split-based model can capture structure a linear baseline misses.

[42] Breiman L, Friedman JH, Olshen RA, Stone CJ. Classification and Regression Trees. Belmont (CA): Wadsworth International Group; 1984.

Why this source: the original CART methodology paper defining regression-tree construction via recursive binary splitting — the algorithm underlying DecisionTreeRegressor and the basis for why depth controls the bias-variance tradeoff described in the max_depth grid (line 940).

### 3.4 Forest models

Claim to support: Random Forest as the leading candidate model (referenced at lines 855, 889, 893, 923, 940, and 1016) and its still-unwritten baseline subsection (mirroring the Regression/Decision Tree write-ups), specifically the claim that ensembling many decorrelated trees improves on a single tree's generalization error.

[43] Breiman L. Random forests. Mach Learn. 2001;45(1):5-32. doi:10.1023/A:1010933404324.

Why this source: the original Random Forest paper — the direct methodological basis for the model already reported as the strongest test-set performer (MAE 4.23, RMSE 7.33, R² 0.90, line 893) and for any claim about why bagging correlated trees over random feature subsets reduces variance relative to a single Decision Tree.

### 3.5 Gradient models

Claim to support: a future gradient-boosting candidate (implied by the Objectives' "classical supervised Machine Learning algorithms" scope, line 151, and by §4.4's requirement for "at least three candidate models" with hyperparameter tuning) — not yet present in the document but a natural extension alongside Regression/Decision Tree/Random Forest.

[44] Friedman JH. Greedy function approximation: a gradient boosting machine. Ann Stat. 2001;29(5):1189-1232.

Why this source: the original gradient boosting machine paper, the standard citation for any gradient-boosted tree ensemble (e.g., GradientBoostingRegressor) that the team would cite if a fourth candidate model is added to §4.4's comparison.

### 3.6 Hyperparameter tuning

Claim to support: the max_depth grid search for the Decision Tree (lines 927–940, [2, 4, 6, 8, None] compared on validation MAE) and the Random Forest's n_estimators/max_depth grid mentioned at line 855, both selected "on validation MAE only."

[45] scikit-learn developers. GridSearchCV [Internet]. scikit-learn; [cited 2026 Sep 17]. Available from: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GridSearchCV.html

Why this source: documents the exhaustive grid-search-over-validation-metric procedure the notebook implements by hand for both the Decision Tree and Random Forest grids; matches the document's existing citation style for scikit-learn component documentation (cf. [25] for RobustScaler).

### 3.7 Explainability

Claim to support: the personas' stated need for model explainability — Roberto's "simplified explainability features that translate model logic into visual priority tiers" (line 309) and Lucas's need to review "tree feature importance" (line 163) and understand "the variables that drove each score" (line 455) — and §4.5's placeholder instruction to "discuss model explainability."

[46] Lundberg SM, Lee SI. A unified approach to interpreting model predictions. In: Advances in Neural Information Processing Systems 30 (NeurIPS 2017). Long Beach (CA): Curran Associates; 2017. p. 4766-4777.

Why this source: the SHAP paper is the standard reference for model-agnostic feature-attribution explainability applicable to both the tree-based candidates (Decision Tree, Random Forest) and any gradient-boosted model added later — directly supports translating "raw feature weights" (line 309) into the natural-language demand drivers the personas require.

### 3.8 Overfitting

Claim to support: the train-test/train-validation MAE gaps already reported and discussed as evidence of overfitting (line 893: Random Forest's train-test MAE gap of 3.28 "reflecting more visible overfitting... than the Decision Tree"; lines 930–940: the Decision Tree's "overfit gap (val - train)" column and the "classic overfit divergence" at deeper max_depth).

[47] Hastie T, Tibshirani R, Friedman J. The Elements of Statistical Learning: Data Mining, Inference, and Prediction. 2nd ed. New York: Springer; 2009.

Why this source: the standard treatment of the bias-variance tradeoff and overfitting in tree-based and ensemble models — grounds both the depth-based overfitting diagnosis in the Decision Tree grid and the general claim that unconstrained trees (and, to a lesser extent, forests) memorize training data.

### 3.9 Evaluation metrics

Claim to support: the choice and definition of MAE, RMSE, and R² as the three model-comparison metrics (lines 875–893), and specifically the claim that comparing MAE to RMSE reveals whether errors are "evenly spread... or dominated by a few large outliers" (line 879).

[48] Willmott CJ, Matsuura K. Advantages of the mean absolute error (MAE) over the root mean square error (RMSE) in assessing average model performance. Clim Res. 2005;30(1):79-82. doi:10.3354/cr030079.

Why this source: the standard methodological reference for exactly the MAE-vs-RMSE interpretive claim the document makes — RMSE's greater sensitivity to error-magnitude variance and to large individual mispredictions relative to MAE.

## 4. Claim-to-source map (summary table)
Topic	Document location(s)	Claim	Source
Validation	Lines 838, 855–857	Train/validation/test split prevents hyperparameter selection from touching the test estimate	[40] Kohavi 1995
Regression models	Lines 902–921	OLS baseline: rank-deficient design matrix, no non-negativity constraint, unstable small-sample R²	[41] Draper & Smith 1998
Tree models	Lines 923–940, 921	Decision Tree splits capture non-linear structure a linear model misses; depth controls bias-variance	[42] Breiman et al. 1984 (CART)
Forest models	Lines 855, 889, 893, 923, 940, 1016	Random Forest ensembling of decorrelated trees reduces variance vs. a single tree	[43] Breiman 2001
Gradient models	Line 151 (implied); §4.4 placeholder	Gradient-boosted trees as a candidate model family	[44] Friedman 2001
Hyperparameter tuning	Lines 855, 927–940	Grid search over validation MAE selects max_depth / n_estimators	[45] scikit-learn GridSearchCV docs
Explainability	Lines 163, 309, 455; §4.5 placeholder	Feature-attribution explainability for tree/ensemble models, translated to plain-language demand drivers	[46] Lundberg & Lee 2017 (SHAP)
Overfitting	Lines 893, 930–940	Train-validation/train-test gap as an overfitting diagnostic; bias-variance tradeoff	[47] Hastie, Tibshirani, Friedman 2009 (ESL)
Evaluation metrics	Lines 875–893	MAE vs. RMSE sensitivity to error distribution; metric definitions	[48] Willmott & Matsuura 2005

## 5. How this pack is meant to be used
Numbers [40]–[48] are reserved and contiguous with the document's existing [1]–[39] sequence; no existing citation was renumbered or altered.
Each entry above is copy-ready in the document's exact Vancouver format (matches the style of entries [1]–[39], including [cited ...] / Available from: for web sources and doi: for journal articles).
Inserting these into documentation.md (adding the corresponding [40]–[48] markers at the claim locations listed in the table, and appending the reference-list entries after [39]) is intentionally out of scope for this task and left for the follow-up edit.
