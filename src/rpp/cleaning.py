"""Panel data cleaning with a documented rule set and a count of what each rule fixed."""
import numpy as np
import pandas as pd

from . import config as C

CATS = C.CATEGORIES


def clean_panel(raw, min_weeks=C.MIN_WEEKS, k=C.OUTLIER_K):
    """Raw weekly rows -> one row per store (mean weekly sales per category) + log of fixes.

    Rules, in order:
      R1 exact duplicate rows are dropped.
      R2 conflicting rows for one store-week: keep the one closest to the store's median level.
      R3 non-positive sales values are set to missing.
      R4 values far from the store's own median (|log ratio| > max(k robust sigmas, ln 2),
         robust sigma pooled over all stores) are set to missing.
      R5 stores with several channel labels get the label of their last reported week.
      R6 stores with fewer than `min_weeks` reporting weeks are dropped (treated as non-response).
    """
    log = {"rows_in": int(len(raw)), "stores_in": int(raw.store_id.nunique())}
    df = raw.drop_duplicates()
    log["R1_exact_duplicates_dropped"] = int(len(raw) - len(df))
    # R2
    key = ["store_id", "week"]
    tot = df[CATS].clip(lower=1e-9).sum(axis=1)
    med = np.log(tot).groupby(df.store_id).transform("median")
    df = df.assign(_dist=(np.log(tot) - med).abs()).sort_values("_dist")
    before = len(df)
    df = df.drop_duplicates(subset=key, keep="first").drop(columns="_dist")
    log["R2_conflicting_rows_resolved"] = int(before - len(df))
    df = df.copy()
    # R3
    vals = df[CATS].to_numpy(dtype=float)
    nonpos = vals <= 0
    log["R3_nonpositive_cells_set_missing"] = int(nonpos.sum())
    vals = np.where(nonpos, np.nan, vals)
    # R4
    lv = pd.DataFrame(np.log(vals), index=df.index, columns=CATS)
    dev = lv - lv.groupby(df.store_id).transform("median")
    d = dev.to_numpy()
    flat = d[~np.isnan(d)]
    sigma = 1.4826 * np.median(np.abs(flat - np.median(flat))) if len(flat) else 0.0
    thr = max(k * sigma, np.log(2.0))
    out = np.abs(d) > thr
    log["R4_outlier_cells_set_missing"] = int(np.nansum(out))
    log["R4_threshold_ratio"] = float(np.exp(thr))
    vals = np.where(out, np.nan, vals)
    df[CATS] = vals
    # R5 / R6 (store level)
    df = df.sort_values(["store_id", "week"])
    g = df.groupby("store_id")
    store = g[CATS].mean()
    store["n_weeks"] = g.week.nunique()
    store["channel_labels"] = g.channel.nunique()
    store["channel"] = g.channel.last()
    for c in ("region", "size", "area"):
        store[c] = g[c].last()
    log["R5_channel_label_fixed_stores"] = int((store.channel_labels > 1).sum())
    short = store.n_weeks < min_weeks
    log["R6_stores_dropped_lt_min_weeks"] = int(short.sum())
    store = store[~short & store[CATS].notna().all(axis=1)]
    log["stores_out"] = int(len(store))
    return store.reset_index(), log


def naive_aggregate(raw):
    """No cleaning: average every delivered row per store; label and attributes from the first row."""
    g = raw.groupby("store_id")
    store = g[CATS].mean()
    store["n_weeks"] = g.week.nunique()
    for c in ("channel", "region", "size", "area"):
        store[c] = g[c].first()
    return store.reset_index(), {"stores_out": int(len(store))}
