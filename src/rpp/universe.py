"""Synthetic universe of FMCG stores (truth is known) and its imperfect census frame."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config as C

SALES_COLS = [f"sales_{c}" for c in C.CATEGORIES]
_Z = 0.4307  # z of the 1/3 and 2/3 quantiles
_CUT_LO = C.AREA_MEDIAN * np.exp(-_Z * C.AREA_SIGMA)
_CUT_HI = C.AREA_MEDIAN * np.exp(_Z * C.AREA_SIGMA)


def size_band(ch, area):
    """Size band S/M/L (0/1/2) from fixed per-channel area cut points."""
    return (area > _CUT_LO[ch]).astype(int) + (area > _CUT_HI[ch]).astype(int)


def cell_code(ch, reg, sz):
    return np.asarray(ch) * (C.NREG * C.NSZ) + np.asarray(reg) * C.NSZ + np.asarray(sz)


def _make_stores(rng, ch, reg, mult=1.0):
    n = len(ch)
    area = np.exp(np.log(C.AREA_MEDIAN[ch]) + C.AREA_SIGMA[ch] * rng.standard_normal(n))
    sz = size_band(ch, area)
    u = rng.standard_t(C.T_DF, n) / np.sqrt(C.T_DF / (C.T_DF - 2))  # heavy-tailed, unit variance
    sales = np.empty((n, C.NCAT))
    for k in range(C.NCAT):
        v = rng.standard_normal(n)
        e = 0.75 * u + 0.66 * v
        mu = (np.log(C.CAT_BASE[k]) + C.CAT_BETA[k] * np.log(area / 50.0)
              + np.log(C.CH_MULT[k][ch]) + np.log(C.REG_MULT[k][reg]))
        sales[:, k] = np.exp(mu + C.SALES_SIGMA * e) * mult
    df = pd.DataFrame({"ch": ch, "reg": reg, "sz": sz, "area": area, "u": u})
    for k, col in enumerate(SALES_COLS):
        df[col] = sales[:, k]
    return df


def generate_universe(seed=C.UNIVERSE_SEED, n_stores=C.N_STORES, new_chain=False, n_chain=C.N_CHAIN):
    """True population of active stores. `sales_*` are true mean weekly sales (KRW thousand)."""
    rng = np.random.default_rng(seed)
    ch = rng.choice(C.NCH, n_stores, p=C.CHANNEL_SHARE)
    reg = rng.choice(C.NREG, n_stores, p=C.REGION_SHARE)
    df = _make_stores(rng, ch, reg)
    df["is_new"] = rng.random(n_stores) < C.NEW_STORE_P[ch]
    df["is_chain"] = False
    df["in_frame"] = ~df["is_new"] | (rng.random(n_stores) > C.NEW_STORE_MISSING_P)
    if new_chain:
        cch = np.full(n_chain, 2)
        creg = rng.choice(C.NREG, n_chain, p=[0.35, 0.35, 0.10, 0.10, 0.10])
        cdf = _make_stores(rng, cch, creg, mult=C.CHAIN_MULT)
        cdf["is_new"], cdf["is_chain"], cdf["in_frame"] = True, True, False
        df = pd.concat([df, cdf], ignore_index=True)
    df.insert(0, "store_id", np.arange(len(df)))
    df["cell"] = cell_code(df.ch, df.reg, df.sz)
    return df


def build_frame(universe, seed=C.FRAME_SEED):
    """The store census as delivered: misses most new stores, contains closed (stale) records."""
    rng = np.random.default_rng(seed)
    live = universe[universe.in_frame][["store_id", "ch", "reg", "sz", "area"]].copy()
    live["open_true"] = True
    live["closed_flag"] = False
    stale_parts = []
    next_id = 10_000_000
    for c in range(C.NCH):
        pool = live[live.ch == c]
        n_stale = int(round(C.STALE_RATE[c] / (1 - C.STALE_RATE[c]) * len(pool)))
        s = pool.sample(n=n_stale, replace=True, random_state=int(rng.integers(1 << 30))).copy()
        s["store_id"] = np.arange(next_id, next_id + n_stale)
        next_id += n_stale
        s["open_true"] = False
        s["closed_flag"] = rng.random(n_stale) < C.STALE_FLAGGED_P
        stale_parts.append(s)
    frame = pd.concat([live] + stale_parts, ignore_index=True)
    frame["cell"] = cell_code(frame.ch, frame.reg, frame.sz)
    return frame


@dataclass
class UniverseDef:
    """Universe totals used for projection: counts and selling area per stratum cell."""
    N_cell: np.ndarray
    A_cell: np.ndarray
    stale_rate: np.ndarray = None
    coverage: np.ndarray = None
    adjusted: bool = False

    @property
    def N_ch(self):
        return self.N_cell.reshape(C.NCH, -1).sum(1)

    @property
    def N_reg(self):
        return self.N_cell.reshape(C.NCH, C.NREG, C.NSZ).sum((0, 2))

    @property
    def N_sz(self):
        return self.N_cell.reshape(C.NCH, C.NREG, C.NSZ).sum((0, 1))

    @property
    def A_ch(self):
        return self.A_cell.reshape(C.NCH, -1).sum(1)


def true_universe_def(universe):
    """Exact totals from the true population (used for sanity tests, not by the pipeline)."""
    N = np.bincount(universe.cell, minlength=C.NCELL).astype(float)
    A = np.bincount(universe.cell, weights=universe.area, minlength=C.NCELL)
    return UniverseDef(N, A)


def define_universe(frame, universe, rng, adjust=True, n_audit=C.N_AUDIT, n_cover=C.N_COVER):
    """Universe definition step.

    1. Drop records the census itself flags as closed.
    2. Audit a sample of remaining records per channel in the field -> stale (closed) rate.
    3. Coverage check: sample truly open stores per channel, see how many are in the census
       -> coverage rate (catches the new-store undercount).
    4. Counts and area per cell are scaled by (1 - stale) / coverage, per channel.
    With adjust=False the census is used exactly as delivered.
    """
    if not adjust:
        N = np.bincount(frame.cell, minlength=C.NCELL).astype(float)
        A = np.bincount(frame.cell, weights=frame.area, minlength=C.NCELL)
        return UniverseDef(N, A, adjusted=False)
    f1 = frame[~frame.closed_flag]
    N = np.bincount(f1.cell, minlength=C.NCELL).astype(float)
    A = np.bincount(f1.cell, weights=f1.area, minlength=C.NCELL)
    stale = np.zeros(C.NCH)
    cover = np.ones(C.NCH)
    open_ = f1.open_true.to_numpy()
    f1_ch = f1.ch.to_numpy()
    u_ch = universe.ch.to_numpy()
    u_in = universe.in_frame.to_numpy()
    for c in range(C.NCH):
        idx = np.flatnonzero(f1_ch == c)
        s = rng.choice(idx, size=min(n_audit, len(idx)), replace=False)
        stale[c] = 1.0 - open_[s].mean()
        idx = np.flatnonzero(u_ch == c)
        s = rng.choice(idx, size=min(n_cover, len(idx)), replace=False)
        cover[c] = max(u_in[s].mean(), 0.5)
    fac = (1.0 - stale) / cover
    ch_of_cell = np.repeat(np.arange(C.NCH), C.NREG * C.NSZ)
    return UniverseDef(N * fac[ch_of_cell], A * fac[ch_of_cell], stale, cover, True)


def validate_universe(udef, universe, frame):
    """Compare universe definition with truth by channel (possible only because this is synthetic)."""
    t = true_universe_def(universe)
    raw = np.bincount(frame.ch, minlength=C.NCH).astype(float)
    rows = []
    for c, name in enumerate(C.CHANNELS):
        rows.append({
            "channel": name, "true_stores": t.N_ch[c], "census_records": raw[c],
            "census_err_pct": 100 * (raw[c] / t.N_ch[c] - 1),
            "defined_stores": udef.N_ch[c], "defined_err_pct": 100 * (udef.N_ch[c] / t.N_ch[c] - 1),
            "true_area_m2": t.A_ch[c], "defined_area_err_pct": 100 * (udef.A_ch[c] / t.A_ch[c] - 1),
        })
    tot = {"channel": "TOTAL", "true_stores": t.N_cell.sum(), "census_records": raw.sum(),
           "census_err_pct": 100 * (raw.sum() / t.N_cell.sum() - 1),
           "defined_stores": udef.N_cell.sum(),
           "defined_err_pct": 100 * (udef.N_cell.sum() / t.N_cell.sum() - 1),
           "true_area_m2": t.A_cell.sum(),
           "defined_area_err_pct": 100 * (udef.A_cell.sum() / t.A_cell.sum() - 1)}
    rows.append(tot)
    return pd.DataFrame(rows)
