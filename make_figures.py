"""Charts and the markdown results table, built only from the saved run in results/."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from rpp.evaluate import METHOD_NAMES

R = "results"
COL = {"stratified": "#0072B2", "raking": "#E69F00", "raking_trim": "#CC79A7",
       "calibration": "#009E73", "calibration_flat": "#999999", "naive": "#D55E00"}
acc = pd.read_csv(f"{R}/accuracy_by_method.csv")
shown = [m for m in METHOD_NAMES if m != "naive"]

# Chart 1: distribution of total-market error, baseline scenario
z = np.load(f"{R}/replicates_baseline.npz")
est, truth = z["est"], z["truth"]
tot_idx = [k * 30 for k in range(4)]
rel = 100 * (est[:, :, tot_idx] / truth[tot_idx] - 1).mean(axis=2)   # (R, M): mean over 4 categories
fig, ax = plt.subplots(figsize=(8, 4.6))
data = [rel[:, METHOD_NAMES.index(m)] for m in shown]
bp = ax.boxplot(data, tick_labels=[m.replace("_", "\n") for m in shown], patch_artist=True, showfliers=False)
for patch, m in zip(bp["boxes"], shown):
    patch.set_facecolor(COL[m]); patch.set_alpha(0.8)
ax.axhline(0, color="black", lw=1)
ax.set_ylabel("Error of total market vs truth (%)")
ax.set_title("Total-market error over 200 synthetic panels (baseline)", loc="left", fontsize=11)
nv = rel[:, 0]
ax.text(0.01, 0.03, f"naive expansion (not shown): median {np.median(nv):+.0f}%", transform=ax.transAxes,
        va="bottom", fontsize=9)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{R}/total_market_error.png", dpi=160); plt.close(fig)

# Chart 2: cell-level MAPE and coverage by scenario
cell = acc[acc.level == "cell (channel x region)"]
scn = list(cell.scenario.unique())
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
w = 0.16
for j, (col, title, fmt) in enumerate([("mape_pct", "Channel x region cell error (MAPE, %)", None),
                                        ("coverage_95", "Bootstrap 95% interval coverage of truth", None)]):
    ax = axs[j]
    for i, m in enumerate(shown):
        v = [cell[(cell.scenario == s) & (cell.method == m)][col].iloc[0] for s in scn]
        ax.bar(np.arange(len(scn)) + (i - 2) * w, v, w, label=m, color=COL[m])
    ax.set_xticks(np.arange(len(scn))); ax.set_xticklabels([s.replace("_", "\n") for s in scn], fontsize=8)
    ax.set_title(title, loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    if col == "coverage_95":
        ax.axhline(0.95, color="black", lw=1, ls="--"); ax.set_ylim(0, 1)
axs[0].legend(fontsize=8, frameon=False)
fig.tight_layout(); fig.savefig(f"{R}/cell_error_and_coverage.png", dpi=160); plt.close(fig)

# markdown tables
def md(df):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(f"{x:.2f}" if isinstance(x, float) else str(x) for x in r) + " |")
    return "\n".join(out)

b = acc[acc.scenario == "baseline"].set_index(["method", "level"])
rows = []
for m in METHOD_NAMES:
    rows.append({"method": m,
                 "total bias %": b.loc[(m, "total market"), "mean_rel_bias_pct"],
                 "total MAPE %": b.loc[(m, "total market"), "mape_pct"],
                 "channel MAPE %": b.loc[(m, "channel"), "mape_pct"],
                 "region MAPE %": b.loc[(m, "region"), "mape_pct"],
                 "cell MAPE %": b.loc[(m, "cell (channel x region)"), "mape_pct"],
                 "hyper-cell MAPE %": b.loc[(m, "cell: hypermarket"), "mape_pct"],
                 "total coverage": b.loc[(m, "total market"), "coverage_95"],
                 "cell coverage": b.loc[(m, "cell (channel x region)"), "coverage_95"]})
t1 = pd.DataFrame(rows)
sc = acc[acc.level == "cell (channel x region)"].pivot(index="method", columns="scenario", values="mape_pct")[scn].loc[METHOD_NAMES]
sc2 = acc[acc.level == "total market"].pivot(index="method", columns="scenario", values="mape_pct")[scn].loc[METHOD_NAMES]
wd = pd.read_csv(f"{R}/weight_diagnostics.csv")
wb = wd[wd.scenario == "baseline"][["method", "deff", "max_w_over_mean", "max_w_over_mean_p95",
                                    "share_reps_with_negative_weights", "share_reps_converged"]]
with open(f"{R}/results_tables.md", "w") as f:
    f.write("### Baseline accuracy (200 replicate panels)\n\n" + md(t1.round(2)) + "\n\n")
    f.write("### Total-market MAPE % by scenario\n\n" + md(sc2.round(1).reset_index()) + "\n\n")
    f.write("### Channel x region cell MAPE % by scenario\n\n" + md(sc.round(1).reset_index()) + "\n\n")
    f.write("### Weight diagnostics, baseline (mean over replicates)\n\n" + md(wb.round(2)) + "\n")
print("wrote figures and tables")
