# Overfitting diagnostics, July 2025 development rows (#194, #195, #196)

> Produced by `src/final_model/overfitting_report.py` (`pixi run overfitting-diagnostics`). Every number below is printed from the module outputs. All of it is on the July 2025 development rows only (15,835 rows, 357 municipalities), with municipality-grouped folds and the exposure-weighted MAE on `rate_per_1000`. The sealed rows and every other month are not used.

## 1. Train vs validation gap per fold

The gap is validation MAE minus training MAE on the Artifact 7 five-fold municipality `GroupKFold`; a positive gap means a candidate fits its training municipalities better than unseen ones. Figure: `overfitting_gap_by_fold_202507.png`.

| candidate | train MAE | validation MAE | gap | min gap | max gap |
|---|---:|---:|---:|---:|---:|
| rate table | 0.3331 | 1.1023 | 0.7692 | 0.2899 | 1.5611 |
| Poisson Regression | 0.5005 | 1.1385 | 0.6380 | 0.2936 | 1.3780 |
| Decision Tree | 0.3641 | 1.2541 | 0.8900 | 0.2208 | 1.5626 |
| Random Forest | 0.7198 | 1.3503 | 0.6305 | -0.1254 | 1.0841 |
| HGB-Poisson | 0.3620 | 1.1070 | 0.7450 | 0.2199 | 1.5385 |
| Gradient Boosting | 0.8823 | 1.5407 | 0.6584 | 0.4431 | 1.2641 |

## 2. Repeated grouped folds (5 seeds x 5 folds)

Municipalities are shuffled into five folds with each of five fixed seeds, giving 25 validation scores per candidate. `std` is the population standard deviation (`ddof=0`) of the 25 scores; the last two columns are the spread of the five per-seed means with `ddof=0` and `ddof=1`. These folds are balanced by municipality count, not by row count, so they are not the same splits as section 1.

| candidate | scores | mean | std | min | max | std of seed means | std of seed means (ddof=1) |
|---|---:|---:|---:|---:|---:|---:|---:|
| rate table | 25 | 1.0768 | 0.3828 | 0.4353 | 1.6185 | 0.0319 | 0.0356 |
| Poisson Regression | 25 | 1.0996 | 0.3212 | 0.6695 | 1.6189 | 0.0468 | 0.0524 |
| Decision Tree | 25 | 1.1406 | 0.3520 | 0.4315 | 1.6272 | 0.0882 | 0.0986 |
| Random Forest | 25 | 1.3766 | 0.4115 | 0.6436 | 2.2017 | 0.0710 | 0.0794 |
| HGB-Poisson | 25 | 1.0299 | 0.3640 | 0.4192 | 1.6230 | 0.0624 | 0.0698 |
| Gradient Boosting | 25 | 1.4472 | 0.2554 | 0.9725 | 1.8815 | 0.0329 | 0.0367 |

## 3. Learning curve by number of training municipalities

For each Artifact 7 fold, a random subset of that fold's training municipalities is drawn (three seeds, nested subsets) and the candidate is refit; the validation municipalities of the fold are the same at every size. Mean validation MAE over 5 folds x 3 seeds. Training municipalities per fold at each size: 10% = 29, 25% = 72, 50% = 143, 75% = 214, 100% = 286. Figure: `learning_curve_202507.png`.

| candidate | 10% | 25% | 50% | 75% | 100% |
|---|---:|---:|---:|---:|---:|
| rate table | 2.5029 | 1.6636 | 1.2565 | 1.1127 | 1.1023 |
| Poisson Regression | 1.4843 | 1.2809 | 1.2125 | 1.1565 | 1.1385 |
| Decision Tree | 1.4532 | 1.3501 | 1.2677 | 1.1756 | 1.2541 |
| Random Forest | 2.4839 | 1.6857 | 1.2620 | 1.2685 | 1.3503 |
| HGB-Poisson | 1.4422 | 1.3196 | 1.2149 | 1.1103 | 1.1070 |
| Gradient Boosting | 1.9996 | 1.4822 | 1.5099 | 1.5333 | 1.5407 |

## 4. What each candidate shows

Verdicts use fixed rules: the curve is "still improving" or "getting worse" if the mean score between 75% and 100% of the training municipalities changes by more than 25% of the fold-to-fold standard deviation at 100%, and "flat" otherwise.

- **rate table.** Gap 0.769 (training 0.333, validation 1.102; per fold 0.290 to 1.561). Over 25 repeated folds the validation score averages 1.077 with a standard deviation of 0.383, and the five seed means differ by 0.032 (standard deviation). The learning curve is flat: 1.113 at 75% and 1.102 at 100% of the training municipalities, and its lowest mean score on the curve is 1.102 at 100%.
- **Poisson Regression.** Gap 0.638 (training 0.501, validation 1.138; per fold 0.294 to 1.378). Over 25 repeated folds the validation score averages 1.100 with a standard deviation of 0.321, and the five seed means differ by 0.047 (standard deviation). The learning curve is flat: 1.156 at 75% and 1.138 at 100% of the training municipalities, and its lowest mean score on the curve is 1.138 at 100%.
- **Decision Tree.** Gap 0.890 (training 0.364, validation 1.254; per fold 0.221 to 1.563). Over 25 repeated folds the validation score averages 1.141 with a standard deviation of 0.352, and the five seed means differ by 0.088 (standard deviation). The learning curve is flat: 1.176 at 75% and 1.254 at 100% of the training municipalities, and its lowest mean score on the curve is 1.176 at 75%.
- **Random Forest.** Gap 0.631 (training 0.720, validation 1.350; per fold -0.125 to 1.084). Over 25 repeated folds the validation score averages 1.377 with a standard deviation of 0.411, and the five seed means differ by 0.071 (standard deviation). The learning curve is flat: 1.268 at 75% and 1.350 at 100% of the training municipalities, and its lowest mean score on the curve is 1.262 at 50%.
- **HGB-Poisson.** Gap 0.745 (training 0.362, validation 1.107; per fold 0.220 to 1.539). Over 25 repeated folds the validation score averages 1.030 with a standard deviation of 0.364, and the five seed means differ by 0.062 (standard deviation). The learning curve is flat: 1.110 at 75% and 1.107 at 100% of the training municipalities, and its lowest mean score on the curve is 1.107 at 100%.
- **Gradient Boosting.** Gap 0.658 (training 0.882, validation 1.541; per fold 0.443 to 1.264). Over 25 repeated folds the validation score averages 1.447 with a standard deviation of 0.255, and the five seed means differ by 0.033 (standard deviation). The learning curve is flat: 1.533 at 75% and 1.541 at 100% of the training municipalities, and its lowest mean score on the curve is 1.482 at 25%.

## 5. What this does and does not show

- The largest train-to-validation gap is the Decision Tree's (0.890). The rate table is an average per stratum, so its gap probably comes mostly from estimation noise in strata observed in few municipalities, not from model flexibility; this report does not test that.
- The fold-to-fold standard deviation of the score is about 0.35 on average across candidates. The three best repeated-fold means (HGB-Poisson 1.030, rate table 1.077, Poisson Regression 1.100) lie within 0.070 of each other, far less than that spread, so their development ranking is not reliable.
- Only one month (July 2025) and the seven North Region states are used. Nothing here says how a model behaves in other months; that is the out-of-time test.
- Subsampling municipalities for the learning curve is random with three seeds, so each point carries sampling noise; the bands in the figure show one standard deviation.
- Poisson Regression is the one candidate whose scores can differ slightly between software environments; the numbers above are from one environment.
