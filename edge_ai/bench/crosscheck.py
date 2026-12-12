"""Check that the bench's control loop is the harness's: same contract, seed and start time
must give the harness's numbers exactly (solve times excepted: wall clock).

    python edge_ai/bench/crosscheck.py <harness summary.json> <bench out dir> [--seed 7]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

KEYS = ["energy_Wh", "cost", "in_band_s", "max_violation_K", "T_top_max", "above_T_max_mpc_s", "Q_cold_emulated_Wh",
        "Q_drive_true_Wh", "duty_mean", "duty_min", "duty_max", "interlock_windows", "mode_windows", "decisions",
        "decision_failures", "rules", "slack_K_max", "keeper_rejected", "final_theta", "rls_updates"]


def flat(d, pre=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from flat(v, f"{pre}.{k}" if pre else str(k))
    else:
        yield pre, d


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("harness_summary")
    ap.add_argument("bench_out")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)
    H = json.loads(Path(a.harness_summary).read_text(encoding="utf-8"))
    out = {"harness": a.harness_summary, "bench": a.bench_out, "policies": {}}
    ok_all = True
    for hr in H["runs"]:
        if hr["theta_scale"] != 1.0:
            continue
        pol = hr["policy"]
        p = Path(a.bench_out) / "runs" / f"baseline__{pol}__s{a.seed}.json"
        if not p.exists():
            continue
        br = json.loads(p.read_text(encoding="utf-8"))
        # rebuild the harness's metric dict from the bench run
        c = br["control"]
        T = 86400.0 * br["hours"] / 24.0
        bm = {"energy_Wh": c["energy_Wh"], "cost": {"tariff": c["cost_placeholder"], "flat": c["cost_flat"]},
              "in_band_s": {k: v * T / 100 for k, v in c["in_band_pct"].items()},
              "max_violation_K": {k: c["worst_violation_K"][k] for k in ("hot_hi", "hot_lo", "cold_hi", "cold_lo")},
              "T_top_max": c["T_top_max"], "above_T_max_mpc_s": c["above_T_max_mpc_s"],
              "Q_cold_emulated_Wh": c["Q_cold_emulated_Wh"], "Q_drive_true_Wh": c["Q_drive_true_Wh"],
              "duty_mean": c["duty_mean"], "interlock_windows": c["interlock_windows"],
              "decisions": c["decisions"], "decision_failures": c["decision_failures"], "rules": c["rules"],
              "slack_K_max": c["slack_K_max"], "keeper_rejected": c["keeper_rejected"],
              "final_theta": br["stage2"]["final_est"], "rls_updates": c["rls_updates"]}
        hm = {k: hr["metrics"][k] for k in bm}
        diffs = []
        hf, bf = dict(flat(hm)), dict(flat(bm))
        for k in sorted(set(hf) | set(bf)):
            x, y = hf.get(k), bf.get(k)
            same = (x == y) or (isinstance(x, float) and isinstance(y, float) and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9))
            if not same:
                diffs.append({"key": k, "harness": x, "bench": y})
        out["policies"][pol] = {"compared": len(hf), "differences": diffs,
                                "solve_n": [hr["metrics"]["solve_time_s"]["n"], c["solve_time_s"]["n"]]}
        ok_all &= not diffs and hr["metrics"]["solve_time_s"]["n"] == c["solve_time_s"]["n"]
        print(f"{pol}: {len(hf)} values compared, {len(diffs)} differ" + "".join(f"\n  {d}" for d in diffs[:10]))
    out["identical"] = ok_all
    (Path(a.bench_out) / "crosscheck.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("IDENTICAL" if ok_all else "DIFFERENT")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
