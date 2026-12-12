"""Offline screening of Stage 1 / Stage 2 settings (bench only): replay the windows recorded in
closed-loop episodes (``run_episode(..., record=True)``) through a fresh estimator with other
settings, and score it with the bench's own metrics against the same ground truth.

The replay is open loop: the inputs (the MPC's duties) are those of the recorded run, so this
screens estimator settings cheaply; a setting is only kept after a closed-loop bench run.
Sanity check: the replay with the recorded run's settings reproduces its estimates exactly.
"""

from __future__ import annotations

import math
from typing import Any, Mapping

import numpy as np

from edge_ai.estimator import RigEstimator
from edge_ai.rig import RigSpec, RigTheta

from .episode import STEP_S, THETA_KEYS, open_loop_errors
from .metrics import _horizon_table, stage1, stage2


def replay(ep: dict, spec: RigSpec, est_kw: Mapping[str, Any]) -> dict:
    prior = RigTheta.from_spec(spec, scale=ep["theta_scale"])
    est = RigEstimator(spec, prior, **dict(est_kw))
    t0 = ep["t0"]
    est.update(ep["vals0"], t0)
    xhat, nis, nm, th, D = [], [], [], [], []
    end = t0 + int(ep["hours"] * 3600)
    for t, vals in ep["vals"]:
        step = est.update(vals, t)
        xhat.append(est.x.copy())
        nis.append(step.nis if step is not None else math.nan)
        nm.append(step.n_used if step is not None else 0)
        th.append([getattr(est.theta, k) for k in THETA_KEYS])
        if (t - t0) % STEP_S == 0 and t < end:
            D.append({"t": t, "xhat": est.x.copy(), "theta": est.theta, "Ta1": est.last.get("Ta1", math.nan),
                      "Ta2": est.last.get("Ta2", math.nan)})
    w = dict(ep["windows"])
    w.update(xhat=np.asarray(xhat), nis=np.asarray(nis, float), n_meas=np.asarray(nm, float), theta=np.asarray(th))
    ep2 = {**ep, "windows": w, "decisions": D}
    return {"stage1": stage1(ep2, spec), "stage2": stage2(ep2), "model_open_loop": _horizon_table(open_loop_errors(ep2, spec)),
            "xhat": w["xhat"], "theta": w["theta"]}
