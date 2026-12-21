"""Replicate-based evaluation against known truth."""
import zlib

import numpy as np
import pandas as pd

from . import config as C
from .cleaning import clean_panel, naive_aggregate
from .estimators import (DIAG_KEYS, METHODS, Panel, SL_CELL, SL_CH, SL_REG, SL_TOTAL,
                         N_EST_CAT, estimand_names, estimate_vector, panel_from_frame)
from .panel import make_raw_panel, recruit_panel
from .universe import (SALES_COLS, build_frame, define_universe, generate_universe)

METHOD_NAMES = list(METHODS)
_CACHE = {}


def scenario_world(scn):
    """Universe + census frame for a scenario (cached per process; deterministic)."""
    key = scn["name"]
    if key not in _CACHE:
        uni = generate_universe(new_chain=scn.get("new_chain", False))
        _CACHE[key] = (uni, build_frame(uni), truth_vector(uni))
    return _CACHE[key]


def truth_vector(universe):
    p = Panel(universe.ch.to_numpy(), universe.reg.to_numpy(), universe.sz.to_numpy(),
              universe.area.to_numpy(), universe[SALES_COLS].to_numpy())
    return estimate_vector(np.ones(len(universe)), p)


def run_replicate(args):
    scn, rep, seed, n_boot, ci = args
    universe, frame, _ = scenario_world(scn)
    rng = np.random.default_rng(np.random.SeedSequence([seed, hash_name(scn["name"]), rep]))
    udef = define_universe(frame, universe, rng, adjust=scn.get("adjust", True))
    idx = recruit_panel(universe, rng, ch_coop=scn.get("ch_coop"), attrition=scn.get("attrition"))
    raw, inj = make_raw_panel(universe, idx, rng)
    if scn.get("clean", True):
        store, clog = clean_panel(raw)
    else:
        store, clog = naive_aggregate(raw)
    panel = panel_from_frame(store, C.CATEGORIES)
    M = len(METHOD_NAMES)
    est = np.zeros((M, 4 * N_EST_CAT))
    diag = np.zeros((M, len(DIAG_KEYS)))
    for m, name in enumerate(METHOD_NAMES):
        w, d = METHODS[name](panel, udef)
        est[m] = estimate_vector(w, panel)
        diag[m] = [d[k] for k in DIAG_KEYS]
    boots = np.zeros((n_boot, M, est.shape[1]))
    for b in range(n_boot):
        pb = panel.take(rng.integers(0, panel.n, panel.n))
        for m, name in enumerate(METHOD_NAMES):
            w, _ = METHODS[name](pb, udef)
            boots[b, m] = estimate_vector(w, pb)
    a = (1 - ci) / 2
    lo, hi = np.quantile(boots, [a, 1 - a], axis=0)
    return {"scenario": scn["name"], "rep": rep, "est": est, "lo": lo, "hi": hi, "diag": diag,
            "n_panel": panel.n, "inj": inj, "clog": clog,
            "udef_N": udef.N_cell, "udef_stale": udef.stale_rate, "udef_cov": udef.coverage}


def hash_name(name):
    return zlib.crc32(name.encode())


def _levels():
    names = estimand_names()
    lv = np.array([n[1] for n in names])
    chan = np.array([n[2].split(" | ")[0] if n[1] == "cell" else (n[2] if n[1] == "channel" else "")
                     for n in names])
    return lv, chan


def summarize(scn_name, est, lo, hi, truth, diag):
    """est/lo/hi: (R, M, 120); truth: (120,). Returns accuracy table and diagnostics table."""
    lv, chan = _levels()
    rel = (est - truth) / truth                       # (R,M,E)
    groups = {"total market": lv == "total", "channel": lv == "channel", "region": lv == "region",
              "cell (channel x region)": lv == "cell"}
    for c in C.CHANNELS:
        groups[f"cell: {c}"] = (lv == "cell") & (chan == c)
    rows = []
    for m, name in enumerate(METHOD_NAMES):
        for gname, mask in groups.items():
            r = rel[:, m, :][:, mask]
            cover = ((lo[:, m, :][:, mask] <= truth[mask]) & (truth[mask] <= hi[:, m, :][:, mask])).mean()
            width = ((hi[:, m, :] - lo[:, m, :])[:, mask] / truth[mask]).mean()
            rows.append({"scenario": scn_name, "method": name, "level": gname,
                         "mean_rel_bias_pct": 100 * r.mean(),
                         "mean_abs_bias_pct": 100 * np.abs(r.mean(0)).mean(),
                         "mape_pct": 100 * np.abs(r).mean(),
                         "rmse_pct": 100 * np.sqrt((r ** 2).mean()),
                         "worst_cell_mape_pct": 100 * np.abs(r).mean(0).max(),
                         "coverage_95": cover, "ci_rel_width_pct": 100 * width})
    acc = pd.DataFrame(rows)
    d = diag.mean(0)  # (M,K)
    dd = pd.DataFrame(d, columns=DIAG_KEYS)
    dd.insert(0, "method", METHOD_NAMES)
    dd.insert(0, "scenario", scn_name)
    dd["max_w_over_mean_p95"] = np.quantile(diag[:, :, 1], 0.95, axis=0)
    dd["share_reps_with_negative_weights"] = (diag[:, :, 2] > 0).mean(0)
    dd["share_reps_converged"] = diag[:, :, 3].mean(0)
    return acc, dd
