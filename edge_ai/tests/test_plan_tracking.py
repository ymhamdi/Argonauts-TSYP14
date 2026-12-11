"""Opt-in online plan-vs-actual (planner.json "plan_tracking"): off by default, an observer only."""
from __future__ import annotations

import math
import random

import numpy as np
import pytest

from edge_ai.harness import _import_plantsim
from edge_ai.plan_tracking import PlanTracker
from edge_ai.planner_core import Planner
from edge_ai.rig import CONFIG_DIR, RigSpec, load_json


def _pred(top, cold, n_states=5, ic=4):
    T = np.zeros((n_states, len(top)))
    T[0], T[ic] = top, cold
    return T


def test_errors_per_horizon_and_gaps():
    tr = PlanTracker(ix_cold=4, period_s=300, cfg={"horizons_steps": [1, 2], "max_lag_s": 30})
    tr.on_decision(0.0, _pred([50, 51, 52], [10, 11, 12]))
    x = np.zeros(5)
    for t in range(5, 300, 5):                       # nothing is due before t = 300
        tr.on_window(float(t), x)
    assert tr.acc[1]["n"] == 0
    x[0], x[4] = 50.5, 10.0                          # at 5 min: T_top +0.5 K over, T_cold +1 K over
    tr.on_window(300.0, x)
    s = tr.summary()["horizons"]
    assert s["5min"]["n"] == 1
    assert s["5min"]["T_top"]["bias"] == pytest.approx(0.5) and s["5min"]["T_cold"]["rmse"] == pytest.approx(1.0)
    tr.on_window(700.0, x)                           # the 10 min target (600 s) is 100 s late: a gap, skipped
    assert tr.summary()["horizons"]["10min"]["n"] == 0 and tr.skipped == 1


def test_checkpoint_round_trip():
    tr = PlanTracker(4, 300, {"horizons_steps": [1, 3]})
    tr.on_decision(0.0, _pred([50, 51, 52, 53], [10, 11, 12, 13]))
    tr.on_window(300.0, np.full(5, 50.0))
    tr2 = PlanTracker(4, 300, {"horizons_steps": [1, 3]})
    tr2.restore(tr.checkpoint())
    assert tr2.summary() == tr.summary()


def test_off_by_default(design_rig_contract):
    cfg = load_json(CONFIG_DIR / "planner.json")
    assert "plan_tracking" not in cfg
    p = Planner(RigSpec.from_contract(), cfg)
    assert p.tracker is None and p.plan_tracking() is None and "plan_tracking" not in p.checkpoint()


def test_online_metric_on_plantsim(design_rig_contract):
    """5 min after a decision the online metric has one sample per horizon-1, and it is small (SIMULATED)."""
    PlantSim, _ = _import_plantsim()
    cfg = {**load_json(CONFIG_DIR / "planner.json"), "plan_tracking": {"enabled": True}}
    spec = RigSpec.from_contract()
    p = Planner(spec, cfg)
    t0 = 1794787200
    plant = PlantSim(None, random.Random(3), t0, plan=None, warm=True)
    for t in range(t0, t0 + 35, 5):
        p.ingest(plant.window(t), t)
    d = p.decide(t0 + 30)
    assert d is not None and d.plan.T_pred is not None
    for t in range(t0 + 35, t0 + 30 + 300 + 5, 5):   # the plant ignores the plan here: plan vs actual still defined
        p.ingest(plant.window(t), t)
    h = p.plan_tracking()["horizons"]["5min"]
    assert h["n"] == 1 and math.isfinite(h["T_top"]["rmse"]) and h["T_top"]["rmse"] < 2.0
    ck = p.checkpoint()
    assert "plan_tracking" in ck
    q = Planner(spec, cfg)
    q.restore(ck)
    assert q.plan_tracking() == p.plan_tracking()
