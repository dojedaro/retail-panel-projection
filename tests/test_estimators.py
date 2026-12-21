import numpy as np
import pytest

from rpp import config as C
from rpp import estimators as E
from rpp.panel import recruit_panel
from rpp.universe import SALES_COLS, true_universe_def


def _panel(u, idx):
    return E.Panel(u.ch.to_numpy()[idx], u.reg.to_numpy()[idx], u.sz.to_numpy()[idx],
                   u.area.to_numpy()[idx], u[SALES_COLS].to_numpy()[idx])


def _truth(u):
    return E.estimate_vector(np.ones(len(u)), _panel(u, np.arange(len(u))))


@pytest.mark.parametrize("name", list(E.METHODS))
def test_unbiased_under_simple_random_sampling(universe, name):
    u = universe
    U = true_universe_def(u)
    truth = _truth(u)
    rng = np.random.default_rng(100)
    R, n = 300, 1000
    err = []
    for _ in range(R):
        idx = rng.choice(len(u), n, replace=False)
        p = _panel(u, idx)
        w, _ = E.METHODS[name](p, U)
        err.append(E.estimate_vector(w, p)[0] / truth[0] - 1)  # category 0 total
    err = np.array(err)
    se = err.std(ddof=1) / np.sqrt(R)
    assert abs(err.mean()) < 4 * se + 1e-9, (name, err.mean(), se)
    assert abs(err.mean()) < 0.03


def test_raking_converges_to_margins(universe):
    U = true_universe_def(universe)
    rng = np.random.default_rng(3)
    idx = recruit_panel(universe, rng)
    p = _panel(universe, idx)
    w, d = E.raking(p, U)
    assert d["ok"] == 1.0
    for codes, tgt in [(p.ch, U.N_ch), (p.reg, U.N_reg), (p.sz, U.N_sz)]:
        got = np.bincount(codes, weights=w, minlength=len(tgt))
        assert np.allclose(got, tgt, rtol=1e-6)
    assert (w > 0).all()


def test_trimmed_raking_respects_cap(universe):
    U = true_universe_def(universe)
    idx = recruit_panel(universe, np.random.default_rng(4))
    p = _panel(universe, idx)
    w, _ = E.raking_trim(p, U)
    assert w.max() <= C.TRIM_CAP_MULT * U.N_cell.sum() / p.n * (1 + 1e-9)


@pytest.mark.parametrize("name", ["calibration", "calibration_flat"])
def test_calibration_hits_auxiliary_totals(universe, name):
    U = true_universe_def(universe)
    idx = recruit_panel(universe, np.random.default_rng(5))
    p = _panel(universe, idx)
    w, d = E.METHODS[name](p, U)
    got = E.calib_design(p).T @ w
    assert np.allclose(got, E.calib_totals(U), rtol=1e-6)
    assert d["ok"] == 1.0


def test_stratified_collapses_empty_cells(universe):
    U = true_universe_def(universe)
    idx = recruit_panel(universe, np.random.default_rng(6))
    p = _panel(universe, idx)
    keep = ~((p.ch == 0) & (p.reg == 0))              # remove every Seoul hypermarket from the panel
    p = p.take(np.flatnonzero(keep))
    assert U.N_cell[:3].sum() > 0
    w, d = E.stratified(p, U)
    assert np.isfinite(w).all() and (w > 0).all()
    assert np.isclose(w.sum(), U.N_cell.sum(), rtol=1e-9)   # whole universe still represented
    assert d["aux"] > 0


def test_selection_bias_is_removed_when_selection_is_on_observables(universe, monkeypatch):
    U = true_universe_def(universe)
    truth = _truth(universe)

    def bias(gamma):
        monkeypatch.setattr(C, "COOP_GAMMA", gamma)
        rng = np.random.default_rng(8)
        e_naive, e_strat = [], []
        for _ in range(60):
            p = _panel(universe, recruit_panel(universe, rng))
            e_naive.append(E.estimate_vector(E.naive(p, U)[0], p)[0] / truth[0] - 1)
            e_strat.append(E.estimate_vector(E.stratified(p, U)[0], p)[0] / truth[0] - 1)
        return np.mean(e_naive), np.mean(e_strat)

    nb0, sb0 = bias(0.0)
    _, sb25 = bias(0.25)
    assert nb0 > 1.0           # naive expansion is badly biased by recruitment skew
    assert abs(sb0) < 0.05     # post-stratification fixes selection that depends on strata only
    assert sb25 > sb0 + 0.02   # an unobserved tilt towards strong stores is NOT fixed
