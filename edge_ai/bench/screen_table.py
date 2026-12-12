"""Text table of a screen.py eval result: per scenario, the mean over its recorded episodes of each
candidate's Stage 1 (KF RMSE in mK, max |err| in K, NIS/dof, chi2 coverage), Stage 2 (mean |err| % over
the last 6 h) and open-loop model error (RMSE in K at 1 h and 3 h). SIMULATED, like the recordings.

    python edge_ai/bench/screen_table.py <screen_*.json>
"""
import json, sys, collections
import numpy as np
d = json.load(open(sys.argv[1]))
R = d["results"]
eps = sorted({r["episode"] for r in R}); print("episodes:", eps)
print("replay_identical:", [r.get("replay_identical") for r in R if r["cand"] == "base"])
by = collections.defaultdict(lambda: collections.defaultdict(list))
for r in R:
    by[r["scenario"]][r["cand"]].append(r)
cands = list(d["candidates"].keys())
for sc in by:
    print(f"\n=== {sc} (n={len(by[sc]['base'])})")
    print(f"{'cand':34s} kfRMSEmK  kfmax  NIS/dof cov  | mae6h%: UAdrv  eta0  etaSl  UAcold UAhot UAleg | OL Ttop1h Ttop3h Tcold1h Tcold3h")
    for c in cands:
        L = by[sc][c]
        if not L: continue
        m = lambda f: np.mean([f(r) for r in L])
        print(f"{c:34s} {m(lambda r: np.mean(list(r['kf_rmse'].values())))*1e3:7.2f} {m(lambda r: r['kf_max']):6.3f} {m(lambda r: r['nis_dof']):6.3f} {m(lambda r: r['nis_cov']):5.2f} |"
              f" {m(lambda r: abs(r['rls_mae6h']['UA_drive'])):6.2f} {m(lambda r: r['rls_mae6h']['eta0']):5.2f} {m(lambda r: r['rls_mae6h']['eta_slope']):5.2f} {m(lambda r: r['rls_mae6h']['UA_cold_eff']):6.2f} {m(lambda r: r['rls_mae6h']['UA_hot']):5.2f} {m(lambda r: r['rls_mae6h']['UA_leg']):5.2f} |"
              f" {m(lambda r: r['ol']['60min']['T_top']):.3f} {m(lambda r: r['ol']['180min']['T_top']):.3f} {m(lambda r: r['ol']['60min']['T_cold']):.3f} {m(lambda r: r['ol']['180min']['T_cold']):.3f}")
