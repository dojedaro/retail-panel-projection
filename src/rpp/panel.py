"""Biased, cooperation-driven panel and its raw weekly data files (with realistic defects)."""
import numpy as np
import pandas as pd

from . import config as C
from .universe import SALES_COLS


def recruit_panel(universe, rng, ch_coop=None, attrition=None, n_recruit=C.N_RECRUIT):
    """Return row indices (into `universe`) of panel stores that finally report data."""
    ch_coop = np.asarray(C.CH_COOP if ch_coop is None else ch_coop, dtype=float)
    elig = np.flatnonzero(~universe.is_chain.to_numpy())
    ch = universe.ch.to_numpy()[elig]
    f = (ch_coop[ch] * C.SIZE_COOP[universe.sz.to_numpy()[elig]]
         * C.REG_COOP[universe.reg.to_numpy()[elig]] * np.exp(C.COOP_GAMMA * universe.u.to_numpy()[elig]))
    sel = rng.choice(len(elig), size=n_recruit, replace=False, p=f / f.sum())
    idx, ch_s = elig[sel], ch[sel]
    keep = rng.random(len(idx)) < C.RESPOND_P[ch_s]
    if attrition is not None:
        keep &= rng.random(len(idx)) >= np.asarray(attrition)[ch_s]
    return idx[keep]


def make_raw_panel(universe, idx, rng, weeks=C.WEEKS):
    """Weekly store x category data as a data provider would deliver it, defects included.

    Returns (raw long DataFrame, dict of how many defects were injected).
    """
    n = len(idx)
    base = universe[SALES_COLS].to_numpy()[idx]                       # (n,4) true mean weekly sales
    season = 1.0 + 0.06 * np.sin(2 * np.pi * np.arange(weeks) / weeks)
    noise = np.exp(C.WEEK_SIGMA * rng.standard_normal((n, weeks, C.NCAT)) - C.WEEK_SIGMA ** 2 / 2)
    vals = base[:, None, :] * season[None, :, None] * noise
    inj = {}
    # missing data: stores that stop reporting, plus scattered missing weeks
    present = np.ones((n, weeks), bool)
    dropout = rng.random(n) < C.P_DROPOUT_STORE
    kdrop = rng.integers(3, 9, n)
    for i in np.flatnonzero(dropout):
        present[i, kdrop[i]:] = False
    present &= rng.random((n, weeks)) >= C.P_MISSING_WEEK
    inj["dropout_stores"] = int(dropout.sum())
    inj["store_weeks_missing"] = int((~present).sum())
    # negative values (returns booked as sales), then x10 / x0.1 keying errors
    neg = (rng.random(vals.shape) < C.P_NEGATIVE_CELL) & present[:, :, None]
    vals = np.where(neg, -vals, vals)
    outl = (rng.random(vals.shape) < C.P_OUTLIER_CELL) & present[:, :, None] & ~neg
    factor = np.where(rng.random(vals.shape) < 0.5, 10.0, 0.1)
    vals = np.where(outl, vals * factor, vals)
    inj["negative_cells"] = int(neg.sum())
    inj["outlier_cells"] = int(outl.sum())
    # channel label changes: earlier weeks carry a different channel label
    ch_true = universe.ch.to_numpy()[idx]
    labels = np.repeat(ch_true[:, None], weeks, axis=1)
    sw = rng.random(n) < C.P_SWITCH_STORE
    for i in np.flatnonzero(sw):
        other = (ch_true[i] + rng.integers(1, C.NCH)) % C.NCH
        labels[i, : rng.integers(3, 9)] = other
    inj["channel_switch_stores"] = int(sw.sum())
    si, wi = np.nonzero(present)
    raw = pd.DataFrame({
        "store_id": universe.store_id.to_numpy()[idx][si], "week": wi,
        "channel": labels[si, wi], "region": universe.reg.to_numpy()[idx][si],
        "size": universe.sz.to_numpy()[idx][si], "area": universe.area.to_numpy()[idx][si],
    })
    for k, c in enumerate(C.CATEGORIES):
        raw[c] = vals[si, wi, k]
    # duplicated rows: exact copies, and copies with conflicting values
    m = len(raw)
    ex = raw.iloc[np.flatnonzero(rng.random(m) < C.P_DUP_EXACT)]
    cf = raw.iloc[np.flatnonzero(rng.random(m) < C.P_DUP_CONFLICT)].copy()
    cf[C.CATEGORIES] = cf[C.CATEGORIES].to_numpy() * rng.uniform(0.5, 1.6, (len(cf), 1))
    inj["exact_duplicate_rows"] = len(ex)
    inj["conflicting_duplicate_rows"] = len(cf)
    raw = pd.concat([raw, ex, cf], ignore_index=True)
    raw = raw.iloc[rng.permutation(len(raw))].reset_index(drop=True)
    return raw, inj
