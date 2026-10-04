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

For each Artifact 7 fold, a random subset of that fold's training municipalities is drawn (three seeds, nested subsets) and the candidate is refit; the validation municipalities of the fold are the same at every size. Below 100% each point is the mean validation MAE over 5 folds x 3 seeds. At 100% every training municipality is used whatever the seed, so that point is computed once per fold (5 scores, no subsampling noise). Mean training municipalities per fold at each size: 10% = 29, 25% = 72, 50% = 143, 75% = 214, 100% = 286. Figure: `learning_curve_202507.png`.

| candidate | 10% | 25% | 50% | 75% | 100% |
|---|---:|---:|---:|---:|---:|
| rate table | 2.5029 | 1.6636 | 1.2565 | 1.1127 | 1.1023 |
| Poisson Regression | 1.4843 | 1.2809 | 1.2125 | 1.1565 | 1.1385 |
| Decision Tree | 1.4532 | 1.3501 | 1.2677 | 1.1756 | 1.2541 |
| Random Forest | 2.4839 | 1.6857 | 1.2620 | 1.2685 | 1.3503 |
| HGB-Poisson | 1.4422 | 1.3196 | 1.2149 | 1.1103 | 1.1070 |
| Gradient Boosting | 1.9996 | 1.4822 | 1.5099 | 1.5333 | 1.5407 |

## 4. What each candidate shows

Each curve is described in two parts. The early change is the difference between the mean score at 10% and at 50% of the training municipalities. The tail verdict compares 75% with 100%: the curve "is still improving" or "gets worse" only if the change exceeds 25% of the fold-to-fold standard deviation of the score at 100% (the threshold is printed for each candidate), and "plateaus" otherwise.

- **rate table.** Gap 0.769 (training 0.333, validation 1.102; per fold 0.290 to 1.561). Over 25 repeated folds the validation score averages 1.077 with a standard deviation of 0.383, and the five seed means differ by 0.032 (standard deviation). On the learning curve the score improves by 1.246 from 10% to 50% of the training municipalities (2.503 to 1.257), then the curve plateaus after about 75%: 1.113 at 75% and 1.102 at 100% (change +0.010; threshold 0.102, a quarter of the fold standard deviation 0.407). Its lowest mean score is 1.102 at 100%.
- **Poisson Regression.** Gap 0.638 (training 0.501, validation 1.138; per fold 0.294 to 1.378). Over 25 repeated folds the validation score averages 1.100 with a standard deviation of 0.321, and the five seed means differ by 0.047 (standard deviation). On the learning curve the score improves by 0.272 from 10% to 50% of the training municipalities (1.484 to 1.212), then the curve plateaus after about 75%: 1.156 at 75% and 1.138 at 100% (change +0.018; threshold 0.092, a quarter of the fold standard deviation 0.369). Its lowest mean score is 1.138 at 100%.
- **Decision Tree.** Gap 0.890 (training 0.364, validation 1.254; per fold 0.221 to 1.563). Over 25 repeated folds the validation score averages 1.141 with a standard deviation of 0.352, and the five seed means differ by 0.088 (standard deviation). On the learning curve the score improves by 0.186 from 10% to 50% of the training municipalities (1.453 to 1.268), then the curve plateaus after about 75%: 1.176 at 75% and 1.254 at 100% (change -0.079; threshold 0.139, a quarter of the fold standard deviation 0.557). Its lowest mean score is 1.176 at 75%.
- **Random Forest.** Gap 0.631 (training 0.720, validation 1.350; per fold -0.125 to 1.084). Over 25 repeated folds the validation score averages 1.377 with a standard deviation of 0.411, and the five seed means differ by 0.071 (standard deviation). On the learning curve the score improves by 1.222 from 10% to 50% of the training municipalities (2.484 to 1.262), then the curve plateaus after about 75%: 1.268 at 75% and 1.350 at 100% (change -0.082; threshold 0.097, a quarter of the fold standard deviation 0.386). Its lowest mean score is 1.262 at 50%.
- **HGB-Poisson.** Gap 0.745 (training 0.362, validation 1.107; per fold 0.220 to 1.539). Over 25 repeated folds the validation score averages 1.030 with a standard deviation of 0.364, and the five seed means differ by 0.062 (standard deviation). On the learning curve the score improves by 0.227 from 10% to 50% of the training municipalities (1.442 to 1.215), then the curve plateaus after about 75%: 1.110 at 75% and 1.107 at 100% (change +0.003; threshold 0.109, a quarter of the fold standard deviation 0.437). Its lowest mean score is 1.107 at 100%.
- **Gradient Boosting.** Gap 0.658 (training 0.882, validation 1.541; per fold 0.443 to 1.264). Over 25 repeated folds the validation score averages 1.447 with a standard deviation of 0.255, and the five seed means differ by 0.033 (standard deviation). On the learning curve the score improves by 0.490 from 10% to 50% of the training municipalities (2.000 to 1.510), then the curve plateaus after about 75%: 1.533 at 75% and 1.541 at 100% (change -0.007; threshold 0.084, a quarter of the fold standard deviation 0.336). Its lowest mean score is 1.482 at 25%.

## 5. What this does and does not show

- The largest train-to-validation gap is the Decision Tree's (0.890).
- The rate table is an average per stratum, yet its gap is 0.769. That gap probably comes mostly from estimation noise in strata observed in few municipalities, not from model flexibility; this report does not test that.
- The fold-to-fold standard deviation of the score is about 0.35 on average across candidates. The three best repeated-fold means (HGB-Poisson 1.030, rate table 1.077, Poisson Regression 1.100) lie within 0.070 of each other, far less than that spread, so their development ranking is not reliable.
- Only one month (July 2025) and the 7 North Region states are used. Nothing here says how a model behaves in other months; that is the out-of-time test.
- Below 100%, subsampling municipalities for the learning curve is random with three seeds, so those points carry sampling noise. At 100% all training municipalities are used, so that point varies only across the 5 folds. The bands in the figure show one standard deviation of the scores at that size.
- Poisson Regression is the one candidate whose scores can differ slightly between software environments; the numbers above are from one environment.
