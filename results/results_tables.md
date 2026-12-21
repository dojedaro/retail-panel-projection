### Baseline accuracy (200 replicate panels)

| method | total bias % | total MAPE % | channel MAPE % | region MAPE % | cell MAPE % | hyper-cell MAPE % | total coverage | cell coverage |
|---|---|---|---|---|---|---|---|---|
| naive | 268.29 | 268.29 | 309.92 | 267.29 | 308.69 | 804.59 | 0.00 | 0.23 |
| stratified | 15.94 | 15.94 | 16.82 | 17.80 | 27.53 | 42.41 | 0.01 | 0.87 |
| raking | 11.74 | 11.76 | 12.40 | 16.92 | 27.45 | 34.59 | 0.33 | 0.91 |
| raking_trim | 8.71 | 9.28 | 11.68 | 20.28 | 32.38 | 39.56 | 0.71 | 0.89 |
| calibration | 12.49 | 12.51 | 13.18 | 15.92 | 25.97 | 39.31 | 0.19 | 0.92 |
| calibration_flat | 1.55 | 6.84 | 18.28 | 70.56 | 92.36 | 219.28 | 0.91 | 0.77 |

### Total-market MAPE % by scenario

| method | baseline | trad_undercoverage | attrition | new_chain | no_cleaning | census_as_is |
|---|---|---|---|---|---|---|
| naive | 268.30 | 311.50 | 298.70 | 269.00 | 270.70 | 278.40 |
| stratified | 15.90 | 17.30 | 17.10 | 14.70 | 18.20 | 16.90 |
| raking | 11.80 | 11.80 | 11.70 | 10.80 | 14.20 | 12.90 |
| raking_trim | 9.30 | 10.40 | 7.00 | 8.80 | 11.60 | 9.70 |
| calibration | 12.50 | 11.30 | 11.70 | 11.50 | 13.70 | 13.10 |
| calibration_flat | 6.80 | 8.80 | 7.80 | 6.20 | 7.50 | 7.10 |

### Channel x region cell MAPE % by scenario

| method | baseline | trad_undercoverage | attrition | new_chain | no_cleaning | census_as_is |
|---|---|---|---|---|---|---|
| naive | 308.70 | 365.30 | 348.20 | 317.80 | 313.80 | 320.80 |
| stratified | 27.50 | 33.70 | 32.30 | 27.40 | 29.70 | 28.10 |
| raking | 27.50 | 36.60 | 31.30 | 27.50 | 29.50 | 27.80 |
| raking_trim | 32.40 | 60.60 | 49.90 | 31.40 | 34.30 | 34.90 |
| calibration | 26.00 | 39.50 | 31.90 | 26.20 | 26.90 | 27.20 |
| calibration_flat | 92.40 | 128.20 | 107.00 | 90.30 | 91.40 | 96.60 |

### Weight diagnostics, baseline (mean over replicates)

| method | deff | max_w_over_mean | max_w_over_mean_p95 | share_reps_with_negative_weights | share_reps_converged |
|---|---|---|---|---|---|
| naive | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 |
| stratified | 2.80 | 5.87 | 8.25 | 0.00 | 1.00 |
| raking | 2.87 | 7.89 | 11.54 | 0.00 | 1.00 |
| raking_trim | 2.74 | 4.99 | 5.00 | 0.00 | 1.00 |
| calibration | 2.92 | 7.12 | 9.94 | 0.26 | 1.00 |
| calibration_flat | 2.62 | 4.82 | 6.00 | 1.00 | 1.00 |
