# retail-panel-projection

A small, tested sandbox for the core problem of retail measurement: **a store panel is a biased
sample, so how do you define the universe and weight the panel so it reflects the whole market, and
how do you know the weights are any good?** On a *synthetic* Korean FMCG universe (20,000 stores, 4
channels x 5 regions x 3 size bands, 4 categories) the truth is known, so four projection methods
(naive expansion, post-stratification, raking, GREG-style calibration) are scored against it over 200
replicate panels, with cleaning, universe auditing, bootstrap intervals, stress tests and weight
diagnostics. Not NielsenIQ's methodology; no affiliation; all data synthetic.

**Bottom line (in this sandbox):**
- Giving every panel store the same weight overstates the market by 268%. Weighting on channel, region
  and size cuts that to +9% to +16%.
- No method removes the rest. The panel over-recruits stores that sell more than their stratum predicts,
  and no weighting variable sees that. With that tilt switched off, post-stratification, raking and
  calibration land within about 3% of truth.
- Bootstrap 95% intervals contain the true market total only 1% (stratified), 33% (raking) and 19%
  (calibration) of the time. They measure sampling noise, not selection bias.

## Run it
```
pip install -r requirements.txt
python -m pytest -q            # 17 tests, a few seconds
python run_eval.py && python make_figures.py   # ~5 min on 10 cores; writes results/
python post_review_checks.py   # ~1 min; checks added after the frozen run, writes results_post_review/
```
Client-facing write-up: [docs/methodology.md](docs/methodology.md). Frozen protocol:
[docs/evaluation_protocol.md](docs/evaluation_protocol.md) (git tag `eval-frozen` marks the code and
setup used for the reported run; results were produced once and are reported unchanged). The reported
run used Python 3.14.2, numpy 2.5.4, pandas 3.1.2 (`results/run_meta.json`). Checks added after that run
are kept apart in `results_post_review/` and are marked "post-review" below.

## Results (baseline, 200 panels; raw output in `results/`)
Error = (estimate - truth) / truth, averaged over 4 categories and the cells of that level.
Coverage = how often the bootstrap 95% interval contained the truth.

| method | total bias % | total MAPE % | channel MAPE % | region MAPE % | cell MAPE % | hyper-cell MAPE % | total coverage | cell coverage |
|---|---|---|---|---|---|---|---|---|
| naive | 268.29 | 268.29 | 309.92 | 267.29 | 308.69 | 804.59 | 0.00 | 0.23 |
| stratified | 15.94 | 15.94 | 16.82 | 17.80 | 27.53 | 42.41 | 0.01 | 0.87 |
| raking | 11.74 | 11.76 | 12.40 | 16.92 | 27.45 | 34.59 | 0.33 | 0.91 |
| raking_trim | 8.71 | 9.28 | 11.68 | 20.28 | 32.38 | 39.56 | 0.71 | 0.89 |
| calibration | 12.49 | 12.51 | 13.18 | 15.92 | 25.97 | 39.31 | 0.19 | 0.92 |
| calibration_flat | 1.55 | 6.84 | 18.28 | 70.56 | 92.36 | 219.28 | 0.91 | 0.77 |

![total market error](results/total_market_error.png)
![cell error and coverage](results/cell_error_and_coverage.png)

Honest reading:
- Weighting on strata cuts the naive +268% overstatement to roughly +9 to +16%. None of the methods is
  unbiased in this world: cooperation is also tilted towards stores that sell more than their stratum
  predicts, which weights on observed variables cannot fix. A diagnostic outside the frozen run
  (post-review; tilt off vs on, 200 draws each, saved in `results_post_review/`) gives stratified +3.2%
  vs +15.9%, raking -0.4% vs +12.3%, calibration +0.1% vs +13.1% (Monte Carlo standard error 0.2-0.4
  points).
- The bootstrap captures sampling noise, not bias, so total-market coverage is far below 95% for
  stratified, raking and calibration (1%, 33%, 19%). Cell coverage (87-92%) is only decent because cell
  intervals are 110-150% wide. The interval widths are about right for the noise: the same intervals
  contain the estimator's own average 92-95% of the time (post-review).
- Cells are much worse than totals; hypermarket cells (a handful of panel stores each) are worst.
- Calibration from flat weights has the best-looking total (bias +1.6%) but the worst cells (MAPE 92%)
  and ~52 negative weights per panel, which make 14% of its cell estimates negative. Its total is right
  by cancellation: with the tilt off it is 9% too low (post-review). Calibration started from stratified
  weights behaves better, but no bounds are applied and 26% of panels still have at least one negative
  weight.
- Weight diagnostics (baseline, means): Kish unequal-weighting factor (1 + squared coefficient of
  variation of the weights; the `deff` column) 2.6-2.9; max weight / mean weight 5.9 stratified, 7.9
  raking, 5.0 trimmed, 7.1 calibration. The Kish factor is not the design effect for sales totals: large
  stores are over-recruited and sales are very skewed, so the variance of the stratified, raked and
  calibrated totals is 0.12 to 0.47 times that of a simple random sample of the same size (post-review,
  baseline).
- Trimming lowered total MAPE (11.8 to 9.3) and raised cell MAPE (27.5 to 32.4). The lower total is an
  offset, not less bias: with the tilt off, trimmed raking is 2.7% too low. When traditional-store
  cooperation falls, no panel converges and the trimmed weights add up to only 73% of the universe; under
  attrition 46% of panels fail to converge. Its low total errors in those two scenarios come from that
  missing weight (post-review).
- Stress tests, cleaning and universe audit: see `results/results_tables.md` and the methodology note.
  Total-market MAPE without cleaning: stratified 18.2 / raking 14.2 / calibration 13.7 (baseline 15.9 /
  11.8 / 12.5). Census used as delivered: 16.9 / 12.9 / 13.1. The new-chain test is weak (small effect).

## What is in here
- `src/rpp/universe.py` synthetic universe, imperfect census, audit-based universe definition and validation
- `src/rpp/panel.py` biased recruitment and raw weekly data with defects
- `src/rpp/cleaning.py` six documented cleaning rules with counts of what each fixed
- `src/rpp/estimators.py` the projection methods and weight diagnostics
- `src/rpp/evaluate.py`, `run_eval.py`, `make_figures.py` replicate evaluation, tables, charts
- `post_review_checks.py`, `results_post_review/` checks added after the frozen run: tilt on/off diagnostic,
  Monte Carlo errors, interval width check, variance against a simple random sample, trimmed weight sums
- `tests/` 17 pytest tests (totals reproduce, cleaning rules, SRS unbiasedness of every method,
  raking convergence, calibration totals, cell collapsing, selection-bias behaviour)
- `results/` raw run output: accuracy CSV, weight diagnostics, cleaning log, universe definition check,
  per-replicate arrays (`.npz`, about 20 MB in total, kept so every table can be recomputed without a
  rerun), run metadata (git hash, versions)

## Terms
- `stratified` in the tables is post-stratification (cell weighting) with cell collapsing. The panel is
  not a stratified sample by design.
- Post-stratification and raking are themselves calibration methods. `calibration` here means linear
  (GREG) calibration.
- `trad_undercoverage` is lower cooperation of traditional stores (under-representation in the panel),
  not under-coverage of the census. The name is kept because it seeds the frozen run.
- This is a store panel (retail measurement), not a consumer or household panel.

## Limitations
Synthetic data with invented parameters; simplified recruitment and defects; one scenario design per
stress test; no time-series, price or promotion modelling; no online channel. Weights expand store
counts, with selling area as the only size measure: there is no turnover-based ratio projection and no
chain that delivers data for all its stores. The simulation favours two of its own steps: cooperation
odds are multiplicative in channel, region and size, which is the model raking fits, and census errors
are uniform within channel, which is what the per-channel audit corrects. The coverage check samples
open stores straight from the truth; a real one needs an area enumeration. The bootstrap resamples the
whole panel with replacement (not within strata), holds the universe totals fixed, has no
finite-population correction, ignores store clustering and uses 100 resamples. With 200 panels the
baseline total-bias figures carry a Monte Carlo standard error of about 0.3-0.5 points and the coverage
figures up to 0.03. Results illustrate behaviour of the methods in this sandbox, not how any real panel
performs.
