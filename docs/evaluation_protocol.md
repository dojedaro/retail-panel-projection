# Frozen evaluation protocol

Fixed before the final run (see `src/rpp/config.py`, `EVAL`):

- Master seed 20261221; replicate r of scenario s uses `SeedSequence([seed, crc32(s), r])`.
- 200 replicate panels per scenario; each replicate redraws the census audit, the panel
  recruitment, the weekly raw data defects and 100 bootstrap resamples.
- Scenarios: baseline, trad_undercoverage, attrition, new_chain, no_cleaning, census_as_is.
- Methods: naive, stratified, raking, raking_trim, calibration, calibration_flat.
- Estimands: for each of 4 categories, total market, 4 channels, 5 regions, 20 channel x region cells.
- Metrics, per estimand: relative error (est - truth) / truth.
  Reported: mean relative bias, mean absolute error (MAPE), RMSE, bootstrap 95% percentile-interval
  coverage of the true value, mean interval width, worst-cell MAPE. Weight diagnostics: Kish design
  effect, max weight / mean weight, negative weights, convergence.
- The first complete run is reported unchanged. No tuning against these results.
