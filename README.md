# retail-panel-projection

A small, tested sandbox for the core problem of retail measurement: **a store panel is a biased
sample, so how do you define the universe and weight the panel so it reflects the whole market, and
how do you know the weights are any good?** On a *synthetic* Korean FMCG universe (20,000 stores, 4
channels x 5 regions x 3 size bands, 4 categories) the truth is known, so four projection methods
(naive expansion, post-stratification, raking, GREG-style calibration) are scored against it over 200
replicate panels, with cleaning, universe auditing, bootstrap intervals, stress tests and weight
diagnostics. Not NielsenIQ's methodology; no affiliation; all data synthetic.

## Run it
```
pip install -r requirements.txt
python -m pytest -q            # 17 tests, a few seconds
python run_eval.py && python make_figures.py   # ~5 min on 10 cores; writes results/
```
Client-facing write-up: [docs/methodology.md](docs/methodology.md). Frozen protocol:
[docs/evaluation_protocol.md](docs/evaluation_protocol.md) (git tag `eval-frozen` marks the code and
setup used for the reported run; results were produced once and are reported unchanged).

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
  predicts, which weights on observed variables cannot fix. A one-off diagnostic outside the frozen run
  (tilt off vs on, 200 draws) gave stratified +3.7% vs +16.4%, raking +0.2% vs +12.7%,
  calibration +0.6% vs +13.0%.
- The bootstrap captures sampling noise, not bias, so total-market coverage is far below 95% for
  stratified, raking and calibration (1%, 33%, 19%). Cell coverage (87-92%) is only decent because cell
  intervals are 110-150% wide.
- Cells are much worse than totals; hypermarket cells (a handful of panel stores each) are worst.
- Calibration from flat weights has the best-looking total (bias +1.6%) but the worst cells (MAPE 92%)
  and ~52 negative weights per panel. Calibration started from stratified weights behaves sensibly.
- Weight diagnostics (baseline, means): design effect 2.6-2.9; max weight / mean weight 5.9 stratified,
  7.9 raking, 5.0 trimmed, 7.1 calibration. Trimming lowered total MAPE (11.8 to 9.3) and raised cell
  MAPE (27.5 to 32.4); under traditional under-coverage trimmed weights stop matching the universe margins.
- Stress tests, cleaning and universe audit: see `results/results_tables.md` and the methodology note.
  Total-market MAPE without cleaning: stratified 18.2 / raking 14.2 / calibration 13.7 (baseline 15.9 /
  11.8 / 12.5). Census used as delivered: 16.9 / 12.9 / 13.1. The new-chain test is weak (small effect).

## What is in here
- `src/rpp/universe.py` synthetic universe, imperfect census, audit-based universe definition and validation
- `src/rpp/panel.py` biased recruitment and raw weekly data with defects
- `src/rpp/cleaning.py` six documented cleaning rules with counts of what each fixed
- `src/rpp/estimators.py` the projection methods and weight diagnostics
- `src/rpp/evaluate.py`, `run_eval.py`, `make_figures.py` replicate evaluation, tables, charts
- `tests/` 17 pytest tests (totals reproduce, cleaning rules, SRS unbiasedness of every method,
  raking convergence, calibration totals, cell collapsing, selection-bias behaviour)
- `results/` raw run output: accuracy CSV, weight diagnostics, cleaning log, universe definition check,
  per-replicate arrays (`.npz`), run metadata (git hash, versions)

## Limitations
Synthetic data with invented parameters; simplified recruitment and defects; the bootstrap ignores
universe-definition error and store clustering; one scenario design per stress test; no time-series,
price or promotion modelling; no online channel. Results illustrate behaviour of the methods in this
sandbox, not how any real panel performs.
