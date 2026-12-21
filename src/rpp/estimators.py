"""Projection (weighting) methods. Each returns (weights, diagnostics) for one panel.

All methods give ONE weight per panel store (shared by all categories), as in a
production panel. The panel carries channel/region/size codes and selling area.
"""
from dataclasses import dataclass

import numpy as np

from . import config as C
from .universe import UniverseDef, cell_code


@dataclass
class Panel:
    ch: np.ndarray
    reg: np.ndarray
    sz: np.ndarray
    area: np.ndarray
    Y: np.ndarray  # (n, 4) mean weekly sales per category

    @property
    def n(self):
        return len(self.ch)

    @property
    def cell(self):
        return cell_code(self.ch, self.reg, self.sz)

    def take(self, idx):
        return Panel(self.ch[idx], self.reg[idx], self.sz[idx], self.area[idx], self.Y[idx])


def panel_from_frame(df, cat_cols):
    return Panel(df["channel" if "channel" in df else "ch"].to_numpy(int),
                 df["region" if "region" in df else "reg"].to_numpy(int),
                 df["size" if "size" in df else "sz"].to_numpy(int),
                 df["area"].to_numpy(float), df[cat_cols].to_numpy(float))


def _diag(w, ok=1.0, aux=0.0):
    sw, sw2 = w.sum(), (w ** 2).sum()
    deff = len(w) * sw2 / sw ** 2 if sw > 0 else np.nan
    return {"deff": deff, "max_w_over_mean": w.max() / w.mean(), "n_neg": float((w < 0).sum()),
            "ok": ok, "aux": aux}


def naive(p, U):
    """(a) one weight N/n for everybody."""
    n = p.n
    return np.full(n, U.N_cell.sum() / n), _diag(np.ones(n))


def collapse_keys(n_cell, N_cell, min_n=C.MIN_CELL_N):
    """Collapse strata with too few panel stores: sizes within channel x region, then regions
    within channel, then everything. Returns a group key for each of the 60 cells."""
    key = np.arange(C.NCELL)
    per = C.NREG * C.NSZ
    for c in range(C.NCH):
        for r in range(C.NREG):
            cells = np.arange(c * per + r * C.NSZ, c * per + (r + 1) * C.NSZ)
            live = cells[N_cell[cells] > 0]
            if len(live) and n_cell[live].min() < min_n:
                key[cells] = cells[0]
    for c in range(C.NCH):
        cells = np.arange(c * per, (c + 1) * per)
        ng = np.bincount(key[cells], weights=n_cell[cells], minlength=C.NCELL)
        ng = ng[np.unique(key[cells])]
        if ng.min() < min_n:
            key[cells] = c * per
    ng = np.bincount(key, weights=n_cell, minlength=C.NCELL)
    for c in range(C.NCH):
        if N_cell[c * per:(c + 1) * per].sum() > 0 and ng[key[c * per]] < min_n:
            key[:] = 0  # last resort: one national group
            break
    return key


def stratified(p, U, min_n=C.MIN_CELL_N):
    """(b) post-stratification by channel x region x size, w = N_g / n_g, with cell collapsing."""
    n_cell = np.bincount(p.cell, minlength=C.NCELL).astype(float)
    key = collapse_keys(n_cell, U.N_cell, min_n)
    Ng = np.bincount(key, weights=U.N_cell, minlength=C.NCELL)
    ng = np.bincount(key, weights=n_cell, minlength=C.NCELL)
    wg = np.where(ng > 0, Ng / np.where(ng > 0, ng, 1), 0.0)
    w = wg[key[p.cell]]
    collapsed = float((key != np.arange(C.NCELL))[U.N_cell > 0].sum())
    return w, _diag(w, ok=float(w.sum() > 0), aux=collapsed)


def _rake(w0, margins, cap=None, tol=C.RAKE_TOL, max_iter=C.RAKE_MAX_ITER):
    w = w0.copy()
    err = np.inf
    it = 0
    for it in range(1, max_iter + 1):
        for codes, tgt in margins:
            cur = np.bincount(codes, weights=w, minlength=len(tgt))
            f = np.where(cur > 0, tgt / np.where(cur > 0, cur, 1.0), 1.0)
            w = w * f[codes]
        if cap is not None:
            w = np.minimum(w, cap)
        err = 0.0
        for codes, tgt in margins:
            cur = np.bincount(codes, weights=w, minlength=len(tgt))
            m = tgt > 0
            err = max(err, float(np.max(np.abs(cur[m] - tgt[m]) / tgt[m])))
        if err < tol:
            break
    return w, err, it


def _margins(p, U):
    return [(p.ch, U.N_ch), (p.reg, U.N_reg), (p.sz, U.N_sz)]


def raking(p, U):
    """(c) iterative proportional fitting to the universe marginals channel, region, size band."""
    w, err, it = _rake(np.full(p.n, U.N_cell.sum() / p.n), _margins(p, U))
    return w, _diag(w, ok=float(err < 1e-6), aux=float(it))


def raking_trim(p, U):
    """(c') raking with weights capped at 5 x the mean weight inside each iteration."""
    d = U.N_cell.sum() / p.n
    w, err, it = _rake(np.full(p.n, d), _margins(p, U), cap=C.TRIM_CAP_MULT * d)
    return w, _diag(w, ok=float(err < 1e-6), aux=err)


def calib_design(p):
    """Auxiliary vector x_i: channel dummies, region dummies (reference dropped), area by channel."""
    n = p.n
    X = np.zeros((n, C.NCH + (C.NREG - 1) + C.NCH))
    X[np.arange(n), p.ch] = 1.0
    m = p.reg > 0
    X[np.flatnonzero(m), C.NCH + p.reg[m] - 1] = 1.0
    X[np.arange(n), C.NCH + C.NREG - 1 + p.ch] = p.area
    return X


def calib_totals(U):
    return np.concatenate([U.N_ch, U.N_reg[1:], U.A_ch])


def _greg(p, U, d):
    X, T = calib_design(p), calib_totals(U)
    M = X.T @ (d[:, None] * X)
    lam = np.linalg.lstsq(M, T - X.T @ d, rcond=None)[0]
    w = d * (1.0 + X @ lam)
    err = float(np.max(np.abs(X.T @ w - T) / np.maximum(T, 1e-12)))
    return w, _diag(w, ok=float(err < 1e-6), aux=err)


def calibration(p, U):
    """(d) GREG / linear calibration on selling area. Starts from the post-stratified weights d
    and solves w = d (1 + x' lambda) so that weighted x totals match the universe totals
    (store counts by channel and region, selling area by channel)."""
    d, _ = stratified(p, U)
    return _greg(p, U, d)


def calibration_flat(p, U):
    """Same calibration, but starting from flat weights d = N/n (ignores unequal recruitment)."""
    return _greg(p, U, np.full(p.n, U.N_cell.sum() / p.n))


METHODS = {"naive": naive, "stratified": stratified, "raking": raking,
           "raking_trim": raking_trim, "calibration": calibration,
           "calibration_flat": calibration_flat}
DIAG_KEYS = ["deff", "max_w_over_mean", "n_neg", "ok", "aux"]

# estimand layout per category: total, 4 channels, 5 regions, 20 channel x region cells
N_EST_CAT = 1 + C.NCH + C.NREG + C.NCH * C.NREG
SL_TOTAL, SL_CH = slice(0, 1), slice(1, 5)
SL_REG, SL_CELL = slice(5, 10), slice(10, 30)


def estimate_vector(w, p):
    """Weighted totals for every estimand and category, flattened to length 4 x 30."""
    out = []
    cr = p.ch * C.NREG + p.reg
    for k in range(C.NCAT):
        y = w * p.Y[:, k]
        out.append(np.concatenate([[y.sum()], np.bincount(p.ch, y, C.NCH),
                                   np.bincount(p.reg, y, C.NREG),
                                   np.bincount(cr, y, C.NCH * C.NREG)]))
    return np.concatenate(out)


def estimand_names():
    names = []
    for cat in C.CATEGORIES:
        names.append((cat, "total", "all"))
        names += [(cat, "channel", c) for c in C.CHANNELS]
        names += [(cat, "region", r) for r in C.REGIONS]
        names += [(cat, "cell", f"{c} | {r}") for c in C.CHANNELS for r in C.REGIONS]
    return names
