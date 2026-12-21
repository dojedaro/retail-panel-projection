# Post-review checks

Produced by `python post_review_checks.py` AFTER the frozen evaluation. Not part of the frozen
protocol; `results/` is untouched. Synthetic data throughout.

## A. Unobserved cooperation tilt off vs on (200 draws each)

True universe totals, no data defects, baseline recruitment. Bias of the total market,
mean over 4 categories. This saved run replaces the unsaved one-off run quoted in the first
README (stratified +3.7 / +16.4, raking +0.2 / +12.7, calibration +0.6 / +13.0), which could
not be reproduced to the decimal.

| method | bias % tilt off | MC s.e. | bias % tilt on | MC s.e.  |
|---|---|---|---|---|
| naive | 233.79 | 1.52 | 269.31 | 1.59 |
| stratified | 3.24 | 0.24 | 15.90 | 0.32 |
| raking | -0.38 | 0.25 | 12.33 | 0.37 |
| raking_trim | -2.69 | 0.29 | 9.63 | 0.37 |
| calibration | 0.15 | 0.22 | 13.09 | 0.32 |
| calibration_flat | -9.19 | 0.40 | 2.37 | 0.46 |

## B. Checks from the saved replicate arrays (baseline, 200 panels)

Centred coverage = how often the bootstrap interval contains the estimator's own average.
Near the nominal level it means the interval width is about right and the shortfall against
truth is bias. With 100 resamples a percentile interval is expected to reach about 93%, not 95%.

| method | total_bias_pct | total_bias_mc_se_pct | total_coverage | total_coverage_mc_se | total_centred_coverage | bootstrap_se_over_replicate_sd |
|---|---|---|---|---|---|---|
| naive | 268.286 | 1.592 | 0.000 | 0.000 | 0.963 | 1.116 |
| stratified | 15.939 | 0.312 | 0.013 | 0.006 | 0.946 | 1.006 |
| raking | 11.735 | 0.338 | 0.331 | 0.026 | 0.931 | 0.945 |
| raking_trim | 8.709 | 0.402 | 0.714 | 0.025 | 0.927 | 0.967 |
| calibration | 12.491 | 0.307 | 0.191 | 0.021 | 0.921 | 0.967 |
| calibration_flat | 1.549 | 0.485 | 0.906 | 0.013 | 0.945 | 1.025 |

Kish weight factor = 1 + squared coefficient of variation of the weights (the `deff` column of
`results/weight_diagnostics.csv`). Variance ratio vs SRS = variance of the total over replicates
divided by the variance a simple random sample of the same size would give (range over the 4
categories); below 1 means the weighted panel is more precise than a simple random sample.

| method | kish_weight_factor | variance_ratio_vs_srs_min | variance_ratio_vs_srs_max | share_cell_estimates_negative |
|---|---|---|---|---|
| naive | 1.000 | 4.815 | 5.284 | 0.000 |
| stratified | 2.797 | 0.127 | 0.413 | 0.000 |
| raking | 2.873 | 0.156 | 0.467 | 0.000 |
| raking_trim | 2.744 | 0.259 | 0.517 | 0.000 |
| calibration | 2.916 | 0.118 | 0.433 | 0.000 |
| calibration_flat | 2.622 | 0.424 | 0.715 | 0.141 |

All scenarios: `saved_run_checks.csv`.

## C. Do trimmed-raking weights still add up to the universe?

Panels rebuilt with the frozen seeds (the estimates match the saved arrays exactly).

| scenario | replicates | panels_identical_to_frozen_run | share_converged | weight_sum_over_universe_mean | weight_sum_over_universe_min | traditional_weight_sum_over_universe_mean |
|---|---|---|---|---|---|---|
| baseline | 200 | True | 1.000 | 1.000 | 1.000 | 1.000 |
| trad_undercoverage | 200 | True | 0.000 | 0.729 | 0.592 | 0.552 |
| attrition | 200 | True | 0.540 | 0.982 | 0.848 | 0.970 |
| new_chain | 200 | True | 1.000 | 1.000 | 1.000 | 1.000 |
| no_cleaning | 200 | True | 0.990 | 1.000 | 1.000 | 1.000 |
| census_as_is | 200 | True | 0.990 | 1.000 | 0.991 | 1.000 |
