import numpy as np

from rpp import config as C
from rpp.universe import (define_universe, generate_universe, true_universe_def,
                          validate_universe, SALES_COLS)


def test_stratum_totals_reproduce(universe):
    t = true_universe_def(universe)
    assert t.N_cell.sum() == len(universe) == C.N_STORES
    for c in range(C.NCH):
        assert t.N_ch[c] == (universe.ch == c).sum()
    assert np.isclose(t.A_cell.sum(), universe.area.sum())
    assert np.isclose(t.A_ch.sum(), universe.area.sum())
    assert (universe[SALES_COLS] > 0).all().all()


def test_seed_reproducible():
    a = generate_universe(seed=5, n_stores=500)
    b = generate_universe(seed=5, n_stores=500)
    assert a.equals(b)


def test_census_is_imperfect_and_adjustment_helps(universe, frame):
    # raw census has stale records and misses new stores
    assert (frame.closed_flag.sum() > 0) and (~frame.open_true).sum() > 0
    assert (~universe.in_frame).sum() > 0
    rng = np.random.default_rng(1)
    errs = []
    for _ in range(40):  # the audit is a sample, so judge the definition on average over draws
        udef = define_universe(frame, universe, rng, adjust=True)
        errs.append(validate_universe(udef, universe, frame).set_index("channel")["defined_err_pct"])
    mean_err = sum(errs) / len(errs)
    v = validate_universe(udef, universe, frame).set_index("channel")
    assert abs(mean_err["TOTAL"]) < 1.0
    for ch in ("convenience", "traditional"):
        assert abs(mean_err[ch]) < 0.5 * abs(v.loc[ch, "census_err_pct"])


def test_new_chain_is_absent_from_census():
    u = generate_universe(seed=3, n_stores=3000, new_chain=True, n_chain=100)
    assert u.is_chain.sum() == 100 and not u.loc[u.is_chain, "in_frame"].any()
    assert len(u) == 3100
