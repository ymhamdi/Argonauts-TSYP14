"""Paired comparison of two bench directories for one policy (default MPC). SIMULATED, like the runs.

For every scenario and every seed present in both directories, it computes candidate minus
reference: energy (Wh and %), time in band, worst violation, max T_top, Stage 1 mean RMSE and
NIS/dof, Stage 2 mean |error| over the last 6 h, open-loop and plan-vs-actual T_top / T_cold
RMSE at 1 h and 3 h, and the median solve time. Each is given as a mean over seeds, with the
range of the per-seed differences.

    python edge_ai/bench/compare.py <reference dir[,dir...]> <candidate dir> [--policy mpc] [--out compare.json]
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np

PARAMS = ("UA_hot", "UA_leg", "UA_drive", "eta0", "eta_slope", "UA_cold_eff")


def _runs(d: Path, policy: str) -> dict[tuple[str, int], dict]:
    out = {}
    for p in sorted((d / "runs").glob(f"*__{policy}__s*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        out[(r["scenario"], int(r["seed"]))] = r
    return out


def _flat(r: dict) -> dict[str, float]:
    c, s1, s2 = r["control"], r["stage1"], r["stage2"]
    f = {"energy_Wh": c["energy_Wh"]["total"], "heater_Wh": c["energy_Wh"].get("heater_1", np.nan),
         "chiller_Wh": c["energy_Wh"].get("chiller_1", np.nan), "cost_placeholder": c["cost_placeholder"],
         "in_band_hot_pct": c["in_band_pct"]["hot"], "in_band_cold_pct": c["in_band_pct"]["cold"],
         "worst_violation_hot_K": c["worst_violation_K"]["hot"], "worst_violation_cold_K": c["worst_violation_K"]["cold"],
         "T_top_max": c["T_top_max"], "solve_median_s": c["solve_time_s"]["median"] or np.nan,
         "kf_rmse_mean_mK": 1e3 * float(np.mean([v["rmse"] for v in s1["states"].values()])),
         "kf_max_abs_K": max(v["max_abs"] for v in s1["states"].values()),
         "nis_over_dof": s1["nis"].get("mean_over_dof", np.nan), "nis_coverage95": s1["nis"].get("coverage95", np.nan)}
    for k in PARAMS:
        f[f"rls_mae6h_pct_{k}"] = s2["mean_abs_err_pct_last6h"].get(k, np.nan)
    for name, tab in (("open_loop", r.get("model_open_loop")), ("plan_vs_actual", r.get("plan_vs_actual"))):
        if not tab:
            continue
        for h in ("60min", "180min"):
            for v in ("T_top", "T_cold"):
                f[f"{name}_{v}_{h}_rmse_K"] = tab[h][v]["rmse"]
    on = r.get("plan_vs_actual_online")   # opt-in online metric (vs the KF), when the run had it on
    if on:
        for h in ("60min", "180min"):
            f[f"online_T_top_{h}_rmse_K"] = on["horizons"][h]["T_top"]["rmse"]
    return f


def compare(ref: Path, cand: Path, policy: str = "mpc") -> dict:
    # a reference may be several directories joined by "," (e.g. a baseline plus extra scenarios)
    A = {k: v for d in str(ref).split(",") for k, v in _runs(Path(d), policy).items()}
    B = _runs(cand, policy)
    keys = sorted(set(A) & set(B))
    out: dict = {"reference": ",".join(Path(d).as_posix() for d in str(ref).split(",")), "candidate": str(cand.as_posix()),
                 "policy": policy,
                 "pairs": len(keys), "scenarios": {}}
    for sc in sorted({k[0] for k in keys}):
        ks = [k for k in keys if k[0] == sc]
        fa, fb = [_flat(A[k]) for k in ks], [_flat(B[k]) for k in ks]
        row = {"seeds": [k[1] for k in ks]}
        for m in sorted(set().union(*fa, *fb), key=lambda k: list(fb[0]).index(k) if k in fb[0] else -1):
            a = np.array([x.get(m, np.nan) for x in fa], float)
            b = np.array([x.get(m, np.nan) for x in fb], float)
            d = b - a
            row[m] = {"ref": float(np.nanmean(a)), "cand": float(np.nanmean(b)), "diff_mean": float(np.nanmean(d)),
                      "diff_min": float(np.nanmin(d)), "diff_max": float(np.nanmax(d))}
            if m == "energy_Wh":
                pct = 100 * d / a
                row["energy_pct"] = {"mean": float(pct.mean()), "min": float(pct.min()), "max": float(pct.max())}
        out["scenarios"][sc] = row
    return out


def render(c: dict) -> str:
    L = [f"Paired {c['policy']} comparison, candidate - reference ({c['pairs']} pairs). SIMULATED.", ""]
    cols = [("energy_Wh", "energy Wh", ".0f"), ("in_band_hot_pct", "hot in band %", ".1f"),
            ("in_band_cold_pct", "cold in band %", ".1f"), ("worst_violation_hot_K", "worst hot viol K", ".3f"),
            ("T_top_max", "max T_top", ".2f"), ("kf_rmse_mean_mK", "KF RMSE mK", ".2f"), ("nis_over_dof", "NIS/dof", ".3f"),
            ("rls_mae6h_pct_UA_drive", "UA_drive err %", ".2f"), ("rls_mae6h_pct_eta0", "eta0 err %", ".2f"),
            ("open_loop_T_top_60min_rmse_K", "OL T_top 1h K", ".3f"), ("open_loop_T_cold_60min_rmse_K", "OL T_cold 1h K", ".3f"),
            ("plan_vs_actual_T_top_60min_rmse_K", "PvA T_top 1h K", ".3f"),
            ("plan_vs_actual_T_top_180min_rmse_K", "PvA T_top 3h K", ".3f"),
            ("online_T_top_60min_rmse_K", "online PvA T_top 1h K", ".3f"),
            ("online_T_top_180min_rmse_K", "online PvA T_top 3h K", ".3f")]
    for sc, row in c["scenarios"].items():
        e = row["energy_pct"]
        L.append(f"## {sc} (seeds {row['seeds'][0]}..{row['seeds'][-1]}, n={len(row['seeds'])}): "
                 f"energy {e['mean']:+.2f} % [{e['min']:+.2f}, {e['max']:+.2f}]")
        L.append("| metric | reference | candidate | diff (mean) | diff range |")
        L.append("|---|---|---|---|---|")
        for k, lab, fmt in cols:
            if k in row:
                v = row[k]
                L.append(f"| {lab} | {v['ref']:{fmt}} | {v['cand']:{fmt}} | {v['diff_mean']:+{fmt}} | "
                         f"[{v['diff_min']:+{fmt}}, {v['diff_max']:+{fmt}}] |")
        L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reference")
    ap.add_argument("candidate")
    ap.add_argument("--policy", default="mpc")
    ap.add_argument("--out", default=None, help="write the JSON here and the markdown next to it (.md)")
    a = ap.parse_args(argv)
    warnings.simplefilter("ignore", RuntimeWarning)   # all-nan metrics (only one side has them) print as nan
    c = compare(Path(a.reference), Path(a.candidate), a.policy)
    md = render(c)
    if a.out:
        Path(a.out).write_text(json.dumps(c, indent=1), encoding="utf-8")
        Path(a.out).with_suffix(".md").write_text(md + "\n", encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
