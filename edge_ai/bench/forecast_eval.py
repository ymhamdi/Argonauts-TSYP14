"""Stage 3 offline benchmark on the bench's stored ambient series (SIMULATED, PlantSim).

Every bench run stores the 5-min mean ambients (measured = what the planner sees, true = the
target). From every 5-min origin with at least one period + 1 step of history, each method
forecasts 1..36 steps (5 min .. 3 h); errors are scored against the TRUE 5-min means.
Methods: edge_ai.forecast (persistence, seasonal_naive, seasonal_damped). The seasonal methods
need the period: PlantSim's room has a 2 h cycle (rig_model.AMB_PERIOD); a real room's is one
day. On PlantSim the seasonal methods therefore see a noise-free periodic signal: their score
here is an UPPER BOUND, not a claim about a real room.

    python edge_ai/bench/forecast_eval.py <bench out dir> [--period-s 7200] [--policy mpc] [--scenario baseline]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402

from edge_ai.forecast import METHODS, fit_phi, forecast  # noqa: E402

HZ_STEPS = (1, 3, 6, 12, 24, 36)


def score(runs: list[dict], period_s: float, step_s: float = 300.0, H: int = 36) -> dict:
    P = int(round(period_s / step_s))
    errs = {m: {h: [] for h in HZ_STEPS} for m in METHODS}
    per_seed = {m: {h: [] for h in HZ_STEPS} for m in METHODS}
    phis = []
    for r in runs:
        meas = np.asarray(r["stage3"]["series_5min"]["Ta_meas"], float)
        true = np.asarray(r["stage3"]["series_5min"]["Ta_true"], float)
        n = len(meas)
        origins = list(range(P + 1, n - 1))
        # phi fitted on the first half of this run's origins only (time-based), scored on all
        half = [i for i in origins if i <= n // 2 and i + H <= n]
        phi = fit_phi(meas, P, H, half) if half else 0.98
        phis.append(phi)
        run_err = {m: {h: [] for h in HZ_STEPS} for m in METHODS}
        for i in origins:
            for m in METHODS:
                f = forecast(m, meas, i, H, P, phi)
                for h in HZ_STEPS:
                    if i + h - 1 < n:
                        e = f[h - 1] - true[i + h - 1]
                        errs[m][h].extend(e.tolist())
                        run_err[m][h].extend(e.tolist())
        for m in METHODS:
            for h in HZ_STEPS:
                e = np.asarray(run_err[m][h])
                per_seed[m][h].append(float(np.sqrt(np.mean(e ** 2))) if e.size else math.nan)
    out = {"period_s": period_s, "n_runs": len(runs), "phi_fitted": phis, "methods": {}}
    for m in METHODS:
        out["methods"][m] = {}
        for h in HZ_STEPS:
            e = np.asarray(errs[m][h])
            pe = np.asarray(errs["persistence"][h])
            rmse = float(np.sqrt(np.mean(e ** 2)))
            rmse_p = float(np.sqrt(np.mean(pe ** 2)))
            seeds = np.asarray(per_seed[m][h])
            out["methods"][m][f"{h * 5}min"] = {
                "rmse": rmse, "mae": float(np.mean(np.abs(e))), "n": int(e.size),
                "skill_vs_persistence": 1.0 - rmse / rmse_p if rmse_p > 0 else math.nan,
                "rmse_per_seed_mean": float(np.nanmean(seeds)), "rmse_per_seed_std": float(np.nanstd(seeds, ddof=1))
                if seeds.size > 1 else 0.0}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("bench_out")
    ap.add_argument("--period-s", type=float, default=7200.0)
    ap.add_argument("--policy", default="mpc")
    ap.add_argument("--scenario", default="baseline")
    ap.add_argument("--save", default=None, help="write the result JSON here")
    a = ap.parse_args(argv)
    runs = [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(Path(a.bench_out, "runs").glob(f"{a.scenario}__{a.policy}__s*.json"))]
    res = score(runs, a.period_s)
    res.update(source=str(Path(a.bench_out)), scenario=a.scenario, policy=a.policy,
               label="SIMULATED (PlantSim ambient = deterministic 2 h sinusoid): an upper bound for seasonal methods")
    print(f"{len(runs)} runs, period {a.period_s:g} s")
    print("method            " + " ".join(f"{h * 5:>7d}m" for h in HZ_STEPS))
    for m, by in res["methods"].items():
        print(f"{m:17s} " + " ".join(f"{by[f'{h * 5}min']['rmse']:8.3f}" for h in HZ_STEPS) + "   RMSE K")
        print(f"{'':17s} " + " ".join(f"{100 * by[f'{h * 5}min']['skill_vs_persistence']:7.1f}%" for h in HZ_STEPS)
              + "   skill")
    if a.save:
        Path(a.save).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
