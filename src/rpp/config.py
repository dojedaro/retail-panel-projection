"""All parameters of the synthetic world and of the (frozen) evaluation.

Everything here is SYNTHETIC and plausible-not-real. Nothing is calibrated to any
real retailer, census or measurement service.
"""
import numpy as np

CHANNELS = ["hypermarket", "supermarket", "convenience", "traditional"]
REGIONS = ["Seoul", "Gyeonggi", "Busan", "Other metro", "Rest of country"]
SIZES = ["S", "M", "L"]
CATEGORIES = ["instant_noodles", "soft_drinks", "snacks", "dairy"]
NCH, NREG, NSZ, NCAT = 4, 5, 3, 4
NCELL = NCH * NREG * NSZ  # 60 strata, cell = ch*15 + reg*3 + sz

# ---- synthetic universe -------------------------------------------------
UNIVERSE_SEED = 2026
FRAME_SEED = 7
N_STORES = 20_000
CHANNEL_SHARE = np.array([0.01, 0.14, 0.22, 0.63])
REGION_SHARE = np.array([0.19, 0.26, 0.07, 0.15, 0.33])
# selling area (m2): lognormal by channel
AREA_MEDIAN = np.array([3500.0, 600.0, 55.0, 45.0])
AREA_SIGMA = np.array([0.40, 0.45, 0.30, 0.60])
# weekly sales (KRW thousand) = C0 * (area/50)^beta * channel * region * noise
CAT_BASE = np.array([120.0, 300.0, 200.0, 220.0])
CAT_BETA = np.array([0.80, 0.90, 0.75, 0.85])
CH_MULT = np.array([[1.2, 1.0, 1.6, 0.9],
                    [1.1, 1.0, 1.9, 0.8],
                    [1.0, 1.0, 1.7, 0.85],
                    [1.3, 1.3, 0.9, 0.7]])          # [category, channel]
REG_MULT = np.array([[1.15, 1.05, 1.0, 0.95, 0.90],
                     [1.30, 1.05, 1.0, 0.95, 0.85],
                     [1.20, 1.05, 1.0, 0.95, 0.85],
                     [1.25, 1.10, 1.0, 0.95, 0.85]])  # [category, region]
SALES_SIGMA = 0.55
T_DF = 5  # heavy-tailed store-level factor
NEW_STORE_P = np.array([0.005, 0.02, 0.09, 0.03])   # share of stores that are "new"
NEW_STORE_MISSING_P = 0.70                           # new stores absent from the census
STALE_RATE = np.array([0.005, 0.02, 0.03, 0.06])     # share of census records that are closed
STALE_FLAGGED_P = 0.50                               # share of closed records flagged as closed
N_CHAIN = 600                                        # stress test: new convenience chain
CHAIN_MULT = 1.35

# ---- panel recruitment ---------------------------------------------------
CH_COOP = np.array([15.0, 6.0, 2.5, 0.6])
SIZE_COOP = np.array([0.8, 1.0, 1.3])
REG_COOP = np.array([1.3, 1.2, 1.0, 0.9, 0.6])
COOP_GAMMA = 0.25                                    # non-ignorable tilt towards high performers
N_RECRUIT = 590
RESPOND_P = np.array([0.95, 0.88, 0.82, 0.75])
WEEKS = 13
WEEK_SIGMA = 0.12
# raw-data defects
P_DROPOUT_STORE = 0.04
P_MISSING_WEEK = 0.03
P_OUTLIER_CELL = 0.004
P_NEGATIVE_CELL = 0.002
P_SWITCH_STORE = 0.008
P_DUP_EXACT = 0.010
P_DUP_CONFLICT = 0.003
MIN_WEEKS = 8
OUTLIER_K = 6.0

# ---- estimators ----------------------------------------------------------
MIN_CELL_N = 5       # stratified: collapse cells with fewer panel stores
TRIM_CAP_MULT = 5.0  # raking_trim: cap at 5 x mean weight
RAKE_TOL = 1e-8
RAKE_MAX_ITER = 200
N_AUDIT = 150        # census audit sample per channel
N_COVER = 150        # coverage check sample per channel

# ---- FROZEN EVALUATION SETUP (do not change after the freeze commit) -----
EVAL = {
    "seed": 20261221,
    "n_reps": 200,
    "n_boot": 100,
    "ci_level": 0.95,
    "scenarios": [
        {"name": "baseline", "desc": "biased panel, cleaning on, census adjusted by audit"},
        {"name": "trad_undercoverage", "desc": "traditional-store cooperation falls 0.6 -> 0.2",
         "ch_coop": [15.0, 6.0, 2.5, 0.2]},
        {"name": "attrition", "desc": "extra attrition after recruitment (hyper 10%, super 10%, conv 20%, trad 40%)",
         "attrition": [0.10, 0.10, 0.20, 0.40]},
        {"name": "new_chain", "desc": "600-store convenience chain opens after the census and the panel; sales x1.35",
         "new_chain": True},
        {"name": "no_cleaning", "desc": "baseline but raw panel files are aggregated without cleaning",
         "clean": False},
        {"name": "census_as_is", "desc": "baseline but census counts used as delivered (no audit adjustment)",
         "adjust": False},
    ],
}
