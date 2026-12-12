"""Planned vs executed trajectory over the MPC horizon, from a recorded closed-loop episode.

Recording: edge_ai/bench/screen.py record (see ../../2026-12-12_phaseB/screen/README.md):
baseline scenario, seed 1, MPC with the given settings, design-v4 rig, 24 h. Decisions after
the first 6 h whose whole horizon lies inside the episode. Usage:
    python tail_analysis.py <recording.pkl>
"""
import pickle
import sys

import numpy as np

ep = pickle.load(open(sys.argv[1], "rb"))
D, w = ep["decisions"], ep["windows"]
tw = w["t"]
idx = {int(v): i for i, v in enumerate(tw)}
ds = [d for d in D if d.get("T_pred") is not None and d["t"] - ep["t0"] > 6 * 3600
      and int(d["t"]) + 36 * 300 <= tw[-1]]
ic = ds[0]["T_pred"].shape[0] - 1
H = [0, 1, 6, 12, 24, 30, 32, 33, 34, 35, 36]
print(f"{len(ds)} decisions; steps of 300 s: {H}")
for row, name in ((0, "T_top"), (ic, "T_cold")):
    plan = np.array([d["T_pred"][row, :] for d in ds])
    act = np.array([[w["truth"][idx[int(d["t"]) + h * 300]][row] for h in range(37)] for d in ds])
    print(name, "plan - x0      ", (plan - plan[:, :1]).mean(0)[H].round(3))
    print(name, "executed - x0  ", (act - plan[:, :1]).mean(0)[H].round(3))
    print(name, "rmse plan-exec ", np.sqrt(((plan - act) ** 2).mean(0))[H].round(3))
