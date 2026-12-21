"""Post-review checks. Run AFTER the frozen evaluation; NOT part of the frozen protocol.

    python post_review_checks.py        # about 1 minute, writes results_post_review/

Nothing here changes results/. Three parts:

A. Tilt on/off diagnostic (a new simulation with its own seed): bias of every method with the
   unobserved cooperation tilt switched off and on, using true universe totals and no data defects.
B. Checks computed only from the saved replicate arrays in results/: Monte Carlo standard errors,
   how often the interval covers the estimator's own average ("centred" coverage), bootstrap spread
   against the spread actually seen over replicates, variance against a simple random sample of the
   same size, and how often cell estimates are negative.
C. Trimmed raking: rebuilds the panels of the frozen run (same seeds, no bootstrap) and checks whether
   the trimmed weights still add up to the universe.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import numpy as np
import pandas as pd

from rpp import config as C
from rpp import estimators as Es
from rpp import evaluate as E
from rpp.cleaning import clean_panel, naive_aggregate
from rpp.panel import make_raw_panel, recruit_panel
from rpp.universe import SALES_COLS, define_universe, generate_universe, true_universe_def

RES = "results"
OUT = "results_post_review"
M = E.METHOD_NAMES
TOT = np.array([k * Es.N_EST_CAT for k in range(C.NCAT)])        # index of the 4 category totals
N_DRAWS = 200


def tilt_on_off():
    """A. Same recruitment as the baseline, tilt gamma = 0 against the frozen value."""
    u = generate_universe()
    U = true_universe_def(u)
    truth = E.truth_vector(u)
    cols = [u[c].to_numpy() for c in ("ch", "reg", "sz", "area")]
    Y = u[SALES_COLS].to_numpy()
    frozen_gamma = C.COOP_GAMMA
    rows = []
    try:
        for label, gamma in (("off", 0.0), ("on", frozen_gamma)):
            C.COOP_GAMMA = gamma
            rng = np.random.default_rng(np.random.SeedSequence(
                [C.EVAL["seed"], zlib.crc32(b"post_review_tilt"), int(round(1000 * gamma))]))
            err = np.zeros((N_DRAWS, len(M)))
            for i in range(N_DRAWS):
                idx = recruit_panel(u, rng)
                p = Es.Panel(*(c[idx] for c in cols), Y[idx])
                for m, name in enumerate(M):
                    w, _ = Es.METHODS[name](p, U)
                    err[i, m] = (Es.estimate_vector(w, p)[TOT] / truth[TOT] - 1).mean()
            for m, name in enumerate(M):
                rows.append({"tilt": label, "gamma": gamma, "method": name, "draws": N_DRAWS,
                             "total_bias_pct": 100 * err[:, m].mean(),
                             "mc_se_pct": 100 * err[:, m].std(ddof=1) / np.sqrt(N_DRAWS)})
    finally:
        C.COOP_GAMMA = frozen_gamma
    return pd.DataFrame(rows)


def saved_run_checks():
    """B. Everything here is computed from results/replicates_*.npz and nothing else."""
    lv = np.array([n[1] for n in Es.estimand_names()])
    tot, cell = lv == "total", lv == "cell"
    rows = []
    for scn in C.EVAL["scenarios"]:
        z = np.load(os.path.join(RES, f"replicates_{scn['name']}.npz"))
        est, lo, hi, truth, diag = z["est"], z["lo"], z["hi"], z["truth"], z["diag"]
        R = est.shape[0]
        u = generate_universe(new_chain=scn.get("new_chain", False))
        y = u[SALES_COLS].to_numpy()
        n, N = float(np.mean(z["n_panel"])), len(u)
        srs_var = (1 - n / N) / n * (y.std(0, ddof=1) / y.mean(0)) ** 2   # relative variance, per category
        rel = (est - truth) / truth
        for m, name in enumerate(M):
            rt = rel[:, m, :][:, tot]                                      # (R, 4)
            per_rep = rt.mean(1)
            hit = (lo[:, m, :] <= truth) & (truth <= hi[:, m, :])
            mean_est = est[:, m, :].mean(0)
            centred = (lo[:, m, :] <= mean_est) & (mean_est <= hi[:, m, :])
            sd = rt.std(0, ddof=1)                                         # spread over replicates
            half = ((hi[:, m, :] - lo[:, m, :]) / 2 / truth)[:, tot].mean(0)
            rows.append({
                "scenario": scn["name"], "method": name, "replicates": R,
                "total_bias_pct": 100 * per_rep.mean(),
                "total_bias_mc_se_pct": 100 * per_rep.std(ddof=1) / np.sqrt(R),
                "total_coverage": hit[:, tot].mean(),
                "total_coverage_mc_se": hit[:, tot].mean(1).std(ddof=1) / np.sqrt(R),
                "total_centred_coverage": centred[:, tot].mean(),
                "cell_centred_coverage": centred[:, cell].mean(),
                "bootstrap_se_over_replicate_sd": (half / 1.96 / sd).mean(),
                "kish_weight_factor": diag[:, m, 0].mean(),
                "variance_ratio_vs_srs_min": (sd ** 2 / srs_var).min(),
                "variance_ratio_vs_srs_max": (sd ** 2 / srs_var).max(),
                "share_cell_estimates_negative": (est[:, m, :][:, cell] < 0).mean(),
                "share_cell_estimates_zero": (est[:, m, :][:, cell] == 0).mean(),
            })
    return pd.DataFrame(rows)


def trimmed_weight_sums():
    """C. Rebuild each frozen panel and compare the sum of trimmed-raking weights with the universe."""
    k = M.index("raking_trim")
    rows = []
    for scn in C.EVAL["scenarios"]:
        name = scn["name"]
        universe, frame, _ = E.scenario_world(scn)
        saved = np.load(os.path.join(RES, f"replicates_{name}.npz"))["est"]
        share, share_trad, conv, same = [], [], [], []
        for rep in range(saved.shape[0]):
            rng = np.random.default_rng(np.random.SeedSequence([C.EVAL["seed"], E.hash_name(name), rep]))
            udef = define_universe(frame, universe, rng, adjust=scn.get("adjust", True))
            idx = recruit_panel(universe, rng, ch_coop=scn.get("ch_coop"), attrition=scn.get("attrition"))
            raw, _ = make_raw_panel(universe, idx, rng)
            store, _ = clean_panel(raw) if scn.get("clean", True) else naive_aggregate(raw)
            p = Es.panel_from_frame(store, C.CATEGORIES)
            w, d = Es.raking_trim(p, udef)
            same.append(np.array_equal(Es.estimate_vector(w, p), saved[rep, k]))
            share.append(w.sum() / udef.N_cell.sum())
            share_trad.append(w[p.ch == 3].sum() / udef.N_ch[3])
            conv.append(d["ok"])
        rows.append({"scenario": name, "replicates": len(share),
                     "panels_identical_to_frozen_run": bool(all(same)),
                     "share_converged": float(np.mean(conv)),
                     "weight_sum_over_universe_mean": float(np.mean(share)),
                     "weight_sum_over_universe_min": float(np.min(share)),
                     "traditional_weight_sum_over_universe_mean": float(np.mean(share_trad))})
    return pd.DataFrame(rows)


def md(df, digits=2):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(f"{x:.{digits}f}" if isinstance(x, float) else str(x) for x in r) + " |")
    return "\n".join(out)


def main():
    os.makedirs(OUT, exist_ok=True)
    a = tilt_on_off()
    b = saved_run_checks()
    c = trimmed_weight_sums()
    for df, fn in ((a, "tilt_on_off.csv"), (b, "saved_run_checks.csv"), (c, "trimmed_raking_weight_sums.csv")):
        df.to_csv(os.path.join(OUT, fn), index=False, lineterminator="\n")
    wide = a.pivot(index="method", columns="tilt", values=["total_bias_pct", "mc_se_pct"]).loc[M]
    t1 = pd.DataFrame({"method": M,
                       "bias % tilt off": wide[("total_bias_pct", "off")].to_numpy(),
                       "MC s.e.": wide[("mc_se_pct", "off")].to_numpy(),
                       "bias % tilt on": wide[("total_bias_pct", "on")].to_numpy(),
                       "MC s.e. ": wide[("mc_se_pct", "on")].to_numpy()})
    bb = b[b.scenario == "baseline"]
    t2 = bb[["method", "total_bias_pct", "total_bias_mc_se_pct", "total_coverage", "total_coverage_mc_se",
             "total_centred_coverage", "bootstrap_se_over_replicate_sd"]]
    t3 = bb[["method", "kish_weight_factor", "variance_ratio_vs_srs_min", "variance_ratio_vs_srs_max",
             "share_cell_estimates_negative"]]
    with open(os.path.join(OUT, "post_review_checks.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Post-review checks\n\n"
                "Produced by `python post_review_checks.py` AFTER the frozen evaluation. Not part of the frozen\n"
                "protocol; `results/` is untouched. Synthetic data throughout.\n\n"
                f"## A. Unobserved cooperation tilt off vs on ({N_DRAWS} draws each)\n\n"
                "True universe totals, no data defects, baseline recruitment. Bias of the total market,\n"
                "mean over 4 categories. This saved run replaces the unsaved one-off run quoted in the first\n"
                "README (stratified +3.7 / +16.4, raking +0.2 / +12.7, calibration +0.6 / +13.0), which could\n"
                "not be reproduced to the decimal.\n\n" + md(t1) + "\n\n"
                "## B. Checks from the saved replicate arrays (baseline, 200 panels)\n\n"
                "Centred coverage = how often the bootstrap interval contains the estimator's own average.\n"
                "Near the nominal level it means the interval width is about right and the shortfall against\n"
                "truth is bias. With 100 resamples a percentile interval is expected to reach about 93%, not 95%.\n\n"
                + md(t2, 3) + "\n\n"
                "Kish weight factor = 1 + squared coefficient of variation of the weights (the `deff` column of\n"
                "`results/weight_diagnostics.csv`). Variance ratio vs SRS = variance of the total over replicates\n"
                "divided by the variance a simple random sample of the same size would give (range over the 4\n"
                "categories); below 1 means the weighted panel is more precise than a simple random sample.\n\n"
                + md(t3, 3) + "\n\n"
                "All scenarios: `saved_run_checks.csv`.\n\n"
                "## C. Do trimmed-raking weights still add up to the universe?\n\n"
                "Panels rebuilt with the frozen seeds (the estimates match the saved arrays exactly).\n\n"
                + md(c, 3) + "\n")
    print(md(t1), md(t2, 3), md(t3, 3), md(c, 3), sep="\n\n")
    print("\nwrote", OUT)


if __name__ == "__main__":
    main()
