# Why the local AutoETS loses to the official stratified-rate model

Evidence from the multi-year validation (2024-11/12, 2 windows, 720 series-observations; the same
pattern holds in the 2025 v3 validation). Fallback/ineligible was only **1.4%** here, so the loss is
the model, not missing fits.

## Where AutoETS loses
| cut | AutoETS relative WMAE |
|---|---:|
| overall pooled | **-9.8%** |
| overall unweighted (per series) | **-16.0%** |
| heaviest weight decile (breast-dominated) | -8.6% |
| decile 1 | -16.5% |
| smallest decile (8) | **-42.6%** |
| smallest decile (9) | -32.6% |
| service **breast_imaging** (dominant counts) | **-12.2%** |
| hormonal_targeted_therapy | +33.7% |
| radiotherapy / other / biopsy | +5.4% / +3.7% / +1.4% |

It is **worse in every weight decile** and, crucially, **worse on `breast_imaging` (-12.2%)**, the
service that carries the exposure weight and decides the pooled metric. Its wins are on the tiny-count
services where they barely move the pooled WMAE.

## Why (mechanisms)
1. **Information asymmetry (the core).** The benchmark pools across **all municipalities** of a
   stratum, so its stratum rate is estimated from a large, stable sample. AutoETS uses only the
   series' **own** history --- and the panel is extremely sparse: E0 shows 96.2% of rows are zero,
   64.7% of series-months are zero and 39.2% of series are all-zero. A local model has very little to
   learn from.
2. **No seasonality is possible.** 12 months < 2 seasonal cycles, so ETS gets no seasonal signal ---
   the main thing a temporal model adds. Only level/trend remain, and for H=1 on a near-constant rate
   the pooled mean is already close to optimal; the ETS level re-estimate adds variance.
3. **Model-selection variance.** Part C: a **bounded level-only** estimator (alpha ~0.3-0.5) beats the
   benchmark by ~15% on development, while default AutoETS (AICc over a large ETS space on 8-11 noisy
   points) gained only +3.1% on development and loses on validation. So a big part of the loss is
   **variance from choosing among many models** on tiny, noisy series, not a lack of temporal signal.
4. **Hurts the many small, sparse series worst** (-40%+ on the lightest decile): it introduces
   variance where the pooled mean is a strong, stable estimate. This is why the pooled gain of the
   benchmark-and-ETS blend is concentrated in a few heavy series and negative on a per-series basis.
5. **Where it wins** (rare services with volatile counts) is exactly where the pooled, exposure-
   weighted metric hardly looks.

## Consequences already measured
- The **50/50 average** halves the loss (pooled +8.5% on the same validation) by keeping the benchmark
  level and adding only a fraction of the ETS.
- **Gating/ramping** the ETS to the reliable (heavy) series, or using a **bounded level-only** ETS,
  turns the losing ETS into a small positive pooled and unweighted signal (combination search / hybrids)
  --- consistent with the variance diagnosis.

## Bottom line
AutoETS loses mainly because it **cannot borrow strength across municipalities** the way the official
model does, it gets **no seasonal signal** with 12 months, and its **large model search adds variance**
that dominates on sparse series --- especially the dominant `breast_imaging` level, which is where the
pooled metric is decided. Constraining the model and blending with the pooled level recovers most of it.
