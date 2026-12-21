"""Run the frozen evaluation:  python run_eval.py   (smoke test: python run_eval.py --smoke)"""
import argparse
import json
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import numpy as np
import pandas as pd

from rpp import config as C
from rpp import evaluate as E
from rpp.universe import true_universe_def


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true", help="tiny run into results_smoke/")
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    a = ap.parse_args()
    ev = C.EVAL
    n_reps, n_boot = (6, 10) if a.smoke else (ev["n_reps"], ev["n_boot"])
    out = "results_smoke" if a.smoke else "results"
    os.makedirs(out, exist_ok=True)
    logf = open(os.path.join(out, "run_output.txt"), "w", encoding="utf-8")

    def log(*s):
        msg = " ".join(str(x) for x in s)
        print(msg, flush=True)
        logf.write(msg + "\n")
        logf.flush()

    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "src", "run_eval.py"],
                                capture_output=True, text=True).stdout.strip())
    meta = {"git_head": head, "source_dirty": dirty, "n_reps": n_reps, "n_boot": n_boot,
            "seed": ev["seed"], "scenarios": [s["name"] for s in ev["scenarios"]],
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}
    log("run meta:", json.dumps(meta))
    t0 = time.time()
    all_acc, all_diag, clean_rows, univ_rows = [], [], [], []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        for si, scn in enumerate(ev["scenarios"]):
            tasks = [(scn, r, ev["seed"], n_boot, ev["ci_level"]) for r in range(n_reps)]
            res = list(ex.map(E.run_replicate, tasks, chunksize=2))
            universe, frame, truth = E.scenario_world(scn)
            est = np.stack([r["est"] for r in res])
            lo = np.stack([r["lo"] for r in res])
            hi = np.stack([r["hi"] for r in res])
            diag = np.stack([r["diag"] for r in res])
            acc, dd = E.summarize(scn["name"], est, lo, hi, truth, diag)
            all_acc.append(acc)
            all_diag.append(dd)
            np.savez_compressed(os.path.join(out, f"replicates_{scn['name']}.npz"),
                                est=est, lo=lo, hi=hi, diag=diag, truth=truth,
                                n_panel=[r["n_panel"] for r in res])
            row = {"scenario": scn["name"], "mean_panel_n": np.mean([r["n_panel"] for r in res])}
            for k in res[0]["inj"]:
                row["injected_" + k] = np.mean([r["inj"][k] for r in res])
            for k in res[0]["clog"]:
                row["cleaned_" + k] = np.mean([r["clog"][k] for r in res])
            clean_rows.append(row)
            # universe definition quality (first replicate's audit draw, plus mean over reps)
            Nmean = np.mean([r["udef_N"] for r in res], axis=0)
            t = true_universe_def(universe)
            for c, cn in enumerate(C.CHANNELS):
                s = slice(c * 15, (c + 1) * 15)
                univ_rows.append({"scenario": scn["name"], "channel": cn, "true_stores": t.N_cell[s].sum(),
                                  "census_records": int((frame.ch == c).sum()),
                                  "defined_stores_mean_over_reps": Nmean[s].sum(),
                                  "defined_err_pct": 100 * (Nmean[s].sum() / t.N_cell[s].sum() - 1)})
            b = acc[(acc.level == "total market")].set_index("method")
            log(f"[{time.time()-t0:6.0f}s] {scn['name']}: total-market MAPE% " +
                ", ".join(f"{m}={b.loc[m,'mape_pct']:.2f}" for m in E.METHOD_NAMES))
    pd.concat(all_acc).to_csv(os.path.join(out, "accuracy_by_method.csv"), index=False)
    pd.concat(all_diag).to_csv(os.path.join(out, "weight_diagnostics.csv"), index=False)
    pd.DataFrame(clean_rows).T.to_csv(os.path.join(out, "cleaning_log.csv"), header=False)
    pd.DataFrame(univ_rows).to_csv(os.path.join(out, "universe_definition.csv"), index=False)
    meta["seconds"] = round(time.time() - t0)
    json.dump(meta, open(os.path.join(out, "run_meta.json"), "w"), indent=2)
    log("done in", meta["seconds"], "s; wrote", out)


if __name__ == "__main__":
    main()
