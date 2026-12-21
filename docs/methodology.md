# Methodology note: expanding a store panel to the market (synthetic demonstration)

**Read this first.** Everything here is built on a *synthetic* Korean FMCG store universe generated
by this repository. The numbers are plausible-looking, not real, and the methods are textbook
simplifications. This is not NielsenIQ's methodology and has no affiliation with NielsenIQ. The
figures quoted come from `results/` (one full run of the frozen setup, reported unchanged). Figures
marked "post-review" come from `results_post_review/`, produced afterwards by `post_review_checks.py`.

## 1. What we are trying to do
A retail panel is a small set of stores that report their sales. Clients want the *whole market*:
total weekly sales of a category in a region or channel. We therefore give each panel store a weight
(roughly "how many stores does this store stand for") and add up weighted sales. Two things decide
whether that works: a correct definition of the *universe* (which stores make up the market, and
how many of each kind), and a weighting method that corrects for the panel not being a random sample.

## 2. Universe definition
- Synthetic truth: 20,000 stores in four channels (hypermarket 185, supermarket 2,730, convenience
  4,488, traditional 12,597), five regions, three size bands (so 60 strata), with true weekly sales for
  four categories (instant noodles, soft drinks, snacks, dairy). Sales grow with selling area, differ
  by channel and region, and have heavy tails (a few very large stores).
- A *store census* is the frame we would really have. It is imperfect on purpose: about 4.8% of its
  records are closed stores (half flagged, half not) and most new stores are missing, so the census
  has 20,388 records against 20,000 true stores, and is +4.3% too high for traditional stores and
  -3.9% too low for convenience stores.
- Universe definition therefore has three steps: remove records the census flags as closed; audit 150
  records per channel in the field to estimate the remaining closed share; draw 150 truly open stores
  per channel and check how many the census lists (coverage). Counts and selling area per cell are
  scaled by (1 - closed share) / coverage per channel.
- Two simplifications make this audit look better than a real one. The coverage sample is drawn straight
  from the true store list; in practice it needs an area enumeration, which is costly and has errors of
  its own. And the census errors are spread evenly within each channel, which is exactly what a
  per-channel correction fixes.
- Validation (possible only because truth is known): averaged over 200 audit draws the defined channel
  counts are within 0.15% of truth in the baseline, against census errors of up to 4.3%. A single audit
  draw is noisier (a few percent per channel), which is why the audit is redrawn in every replicate.

## 3. The panel and its cleaning
About 590 stores are recruited with cooperation odds that favour large modern-trade stores
(the recruitment odds factor for a hypermarket is 25 times that of a traditional store) and 5-25% (by channel) do not respond:
about 495 stores deliver data and about 477 (2.4% of the universe) remain after cleaning. Cooperation
also favours stores that sell more than their stratum predicts: one standard deviation on a hidden
store-level sales factor multiplies the recruitment odds by about 1.28 (an *unobserved* tilt no
weighting variable can see). Each store delivers 13
weeks x 4 categories with injected defects. The cleaning rules and what they fixed in a typical
baseline replicate (mean over 200):

| rule | mean count per panel |
|---|---|
| R1 exact duplicate rows dropped | 60.6 (injected 60.6) |
| R2 conflicting duplicate rows resolved | 18.5 (18.5) |
| R3 non-positive values set to missing | 49.2 (49.2) |
| R4 x10 / x0.1 outliers set to missing | 97.0 (96.9) |
| R5 stores with changing channel label fixed | 4.1 (4.2) |
| R6 stores with fewer than 8 reporting weeks dropped | 17.7 (20.2 drop-out stores, some of which still reached 8 weeks) |

Rows with defects are caught almost exactly because the injected errors are large and clean. Real
errors are subtler; treat this as a demonstration of the process, not a measure of how well it works.

## 4. Weighting methods compared
All give one weight per store, used for every category.
1. **Naive expansion**: every store weighs N/n. Ignores that the panel over-represents big stores.
2. **Stratified (post-stratification)**: weight = universe stores / panel stores in the cell
   (channel x region x size). Cells with fewer than 5 panel stores are merged (sizes first, then regions).
3. **Raking**: start flat, then repeatedly scale weights so the panel matches the universe store counts
   by channel, by region and by size band (iterative proportional fitting, converged to 1e-8).
4. **Raking with trimming**: as raking but weights capped at 5x the mean inside each iteration.
5. **Calibration (GREG-style)**: start from the stratified weights, then adjust them with a linear
   model so weighted store counts (channel, region) and selling area by channel hit the universe totals.
6. **Calibration from flat weights**: same adjustment, but starting from N/n. Included to show why the
   starting weights matter.

A note on terms. Method 2 is post-stratification (cell weighting); the panel is not a stratified sample
by design, and "stratum" here means a weighting cell. Post-stratification and raking are themselves
calibration methods; "calibration" in this note means the linear (GREG) version, which can give negative
weights because no bounds are applied. All six methods are built on store counts. A ratio projection on
a turnover measure such as all-commodity volume is not included; selling area in methods 5 and 6 is only
a stand-in for a size measure.

## 5. How we validated
Because the true market is known, we draw 200 panels with the same biased process, run the full chain
(audit, recruitment, raw data defects, cleaning, weighting), and compare with truth: relative error
for total market, 4 channels, 5 regions and 20 channel x region cells, for each of 4 categories.
Intervals are 95% bootstrap percentile intervals (100 resamples of the panel, weighting redone each
time; stores are resampled with replacement across the whole panel, not within strata, with the universe
totals held fixed and no finite-population correction). Six scenarios: baseline; traditional-store
cooperation cut to a third (named `trad_undercoverage` in the result files, although strictly it is
under-representation in the panel, not under-coverage of the census); extra panel attrition;
a 600-store convenience chain that opens after the census and panel (sales 1.35x); no cleaning; and
census counts used without the audit adjustment.

## 6. Results (baseline, 200 panels)
| method | total bias % | total MAPE % | cell MAPE % | hypermarket-cell MAPE % | total 95% coverage | cell coverage |
|---|---|---|---|---|---|---|
| naive | +268.3 | 268.3 | 308.7 | 804.6 | 0.00 | 0.23 |
| stratified | +15.9 | 15.9 | 27.5 | 42.4 | 0.01 | 0.87 |
| raking | +11.7 | 11.8 | 27.5 | 34.6 | 0.33 | 0.91 |
| raking, trimmed | +8.7 | 9.3 | 32.4 | 39.6 | 0.71 | 0.89 |
| calibration | +12.5 | 12.5 | 26.0 | 39.3 | 0.19 | 0.92 |
| calibration, flat start | +1.6 | 6.8 | 92.4 | 219.3 | 0.91 | 0.77 |

![total market error](../results/total_market_error.png)
![cell error and coverage](../results/cell_error_and_coverage.png)

What this says, in plain terms:
- **Weighting matters enormously.** Naive expansion overstates the market by about 270% because the
  panel is full of large stores. Every stratum-aware method cuts that to 9-16%.
- **None of the methods is close to unbiased here.** All stratified, raked and calibrated totals sit
  8-16% too high. A diagnostic outside the frozen run (post-review; 200 draws each, true universe, no
  data defects) shows why: with the unobserved tilt switched off, the stratified bias is +3.2%, raking
  -0.4%, calibration +0.1%; with it on, +15.9%, +12.3%, +13.1% (Monte Carlo standard error 0.2-0.4
  points). Weighting on observed store characteristics cannot repair selection on something unobserved.
  In practice that argues for checking the panel against independent sources, not for trusting the
  weights. Raking does this well without the tilt partly by construction: the simulated cooperation odds
  are multiplicative in channel, region and size, which is the model raking fits.
- **Cells are much worse than totals.** Typical channel x region cell error is 26-28% for stratified, raking and
  calibration (32% trimmed) and 35-42% for hypermarket cells, which have only a handful of panel stores each.
- **Intervals understate the risk at the total level** (stratified 1%, raking 33%, calibration 19% coverage
  against a 95% target) because the bootstrap captures sampling noise, not bias. Cell-level coverage
  looks better (87-92%) only because cell intervals are very wide (about 110-150% of the value). The
  widths are about right for the noise: the same intervals contain the estimator's own average 92-95% of
  the time (post-review; with 100 resamples about 93% is what a percentile interval is expected to reach).
- **Flat-start calibration looks best on the total (bias +1.6%, MAPE 6.8%) but is the worst for cells**
  (MAPE 92%) and produces negative weights in every replicate (about 52 stores per panel), which make
  14% of its cell estimates negative. Its total looks good by cancellation: with the tilt switched off it
  is 9.2% too low (post-review), which offsets the selection bias. Do not read it as the best method.
  Calibration from stratified weights is much better behaved but is not bounded either: 26% of baseline
  panels have at least one negative weight (0.3 stores per panel on average).
- **Weights.** The Kish unequal-weighting factor (1 + squared coefficient of variation of the weights;
  the `deff` column in the results) is about 2.6-2.9 for the stratified, raked and calibrated weights,
  and the largest weight is about 6-8 times the mean. That factor is not the design effect for sales
  totals; it would be only if weights were unrelated to sales. Here large stores are over-recruited and
  sales are very skewed, so the variance of these totals over the 200 baseline panels is 0.12 to 0.47
  times what a simple random sample of the same size would give (post-review). The weighted panel is
  more precise than a simple random sample, and biased.
- **Trimming.** Capping weights at 5x the mean lowers the total error (MAPE 11.8% to 9.3% for raking) but raises
  cell error (27.5% to 32.4%), and in the traditional-undercoverage scenario the trimmed weights no
  longer match the universe totals (cell MAPE 60.6% against 36.6% for plain raking). The lower total is
  an offset, not less bias: with the tilt off, trimmed raking is 2.7% too low. In the
  traditional-undercoverage scenario no panel converges and the trimmed weights add up to only 73% of the
  universe (55% for traditional stores); under attrition 46% of panels fail to converge. Trimmed raking's
  low total errors in those two scenarios (10.4% and 7.0%) come from that missing weight (post-review).

Stress tests (total-market MAPE %, stratified / raking / calibration): baseline 15.9 / 11.8 / 12.5;
traditional under-coverage 17.3 / 11.8 / 11.3; attrition 17.1 / 11.7 / 11.7; new chain 14.7 / 10.8 / 11.5;
no cleaning 18.2 / 14.2 / 13.7; census as delivered 16.9 / 12.9 / 13.1. Cleaning and the universe audit
each help by roughly 1-2.5 points of total MAPE; the worse-coverage and attrition scenarios mostly hurt cells (stratified cell
MAPE 27.5% to 33.7% and 32.3%). The new chain is a weak test: the coverage check restores its store count
(convenience count error +0.1%) but nothing in the panel reveals its higher sales, and the effect is small
compared with the selection bias already present.

## 7. Limitations
- Synthetic data and a single set of invented parameters; different parameters would change the numbers.
- Simplified sampling (probability-proportional recruitment, independent non-response) and simple
  independent defects; real panels, universes and data issues are messier.
- The bootstrap treats stores as independent (real cooperation is often decided chain by chain),
  resamples the whole panel instead of within strata, has no finite-population correction, does not
  include universe-definition error and uses only 100 resamples.
- The simulation favours two of its own steps: cooperation odds are multiplicative in channel, region
  and size (the model raking fits) and census errors are uniform within channel (what the per-channel
  audit corrects). Real selection and real census errors have interactions.
- Weights expand store counts, with selling area as the only size measure. There is no turnover-based
  ratio projection and no chain that delivers data for all its stores.
- With 200 panels the baseline total-bias figures carry a Monte Carlo standard error of about 0.3-0.5
  points and the coverage figures up to 0.03.
- Not NielsenIQ's methodology; no knowledge of any proprietary approach is claimed.
- No weekly or time-series projection, no price or promotion effects, no online channel.
