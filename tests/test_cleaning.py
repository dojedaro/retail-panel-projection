import numpy as np
import pandas as pd

from rpp import config as C
from rpp.cleaning import clean_panel


def _raw():
    rows = []
    rng = np.random.default_rng(0)
    for sid, ch, base in [(1, 3, 100.0), (2, 2, 200.0), (3, 1, 500.0), (4, 3, 80.0)]:
        for w in range(13):
            v = base * np.exp(0.05 * rng.standard_normal(4))
            rows.append([sid, w, ch, 0, 1, 40.0, *v])
    return pd.DataFrame(rows, columns=["store_id", "week", "channel", "region", "size", "area", *C.CATEGORIES])


def test_each_rule_fires_and_counts():
    raw = _raw()
    base = clean_panel(raw)[0].set_index("store_id")
    # defects
    raw = raw.copy()
    exact = raw.iloc[[0]]                                     # R1: exact duplicate
    conflict = raw.iloc[[14]].copy()                          # R2: same store-week, other values
    conflict[C.CATEGORIES] = conflict[C.CATEGORIES] * 3.0
    raw.loc[raw.index[20], "snacks"] = -50.0                  # R3: negative
    raw.loc[raw.index[30], "dairy"] *= 10.0                   # R4: x10 keying error
    raw.loc[(raw.store_id == 3) & (raw.week < 5), "channel"] = 0   # R5: channel label change
    raw = raw[~((raw.store_id == 4) & (raw.week >= 5))]       # R6: only 5 weeks reported
    dirty = pd.concat([raw, exact, conflict], ignore_index=True).sample(frac=1, random_state=1)
    out, log = clean_panel(dirty)
    assert log["R1_exact_duplicates_dropped"] == 1
    assert log["R2_conflicting_rows_resolved"] == 1
    assert log["R3_nonpositive_cells_set_missing"] == 1
    assert log["R4_outlier_cells_set_missing"] == 1
    assert log["R5_channel_label_fixed_stores"] == 1
    assert log["R6_stores_dropped_lt_min_weeks"] == 1
    out = out.set_index("store_id")
    assert 4 not in out.index
    assert out.loc[3, "channel"] == 1                        # label of last reported week
    # cleaned levels stay close to the defect-free values (conflict row of store 1 week 1 resolved)
    for sid in (1, 2, 3):
        assert np.allclose(out.loc[sid, C.CATEGORIES].to_numpy(float),
                           base.loc[sid, C.CATEGORIES].to_numpy(float), rtol=0.03)
