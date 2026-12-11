"""Opt-in estimator settings (planner.json "estimator"): absent = the shipped behaviour."""
from __future__ import annotations

import random

import pytest

from edge_ai.harness import KeeperEmulation, _import_plantsim
from edge_ai.planner_core import Planner
from edge_ai.rig import CONFIG_DIR, RigSpec, load_json


def _cfg(**est):
    cfg = dict(load_json(CONFIG_DIR / "planner.json"))
    if est:
        cfg["estimator"] = {"_comment": "ignored", **est}
    return cfg


def test_no_estimator_key_is_the_shipped_estimator(design_rig_contract):
    assert "estimator" not in load_json(CONFIG_DIR / "planner.json")      # the default stays the shipped one
    est = Planner(RigSpec.from_contract(), _cfg()).est
    assert (est.q, est.r, est.drive_corr) == (2e-4, 0.05 ** 2, False)
    assert est.rls["cold"].lam == 0.995 and est.rls["cold"].max_trace == 1e3
    assert est.rls["UA_drive"].lam == 0.995


def test_estimator_keys_reach_the_estimator(design_rig_contract):
    est = Planner(RigSpec.from_contract(), _cfg(r_temp=1e-4, q_temp=1e-5, drive_exchanger_correction=True,
                                                lam_drive=0.98, lam_cold=1.0, cold_max_trace=2.0)).est
    assert (est.q, est.r, est.drive_corr) == (1e-5, 1e-4, True)
    assert est.rls["cold"].lam == 1.0 and est.rls["cold"].max_trace == 2.0
    assert est.rls["UA_drive"].lam == 0.98
    assert est.rls["UA_hot"].lam == 0.995 and est.rls["UA_leg"].lam == 0.995


def _ua_drive_after(hours: float, **est) -> float:
    PlantSim, DEMO_PLAN = _import_plantsim()
    spec = RigSpec.from_contract()
    planner = Planner(spec, _cfg(**est))
    plant = PlantSim(None, random.Random(1), 1794787200, plan=None, warm=True)
    keeper = KeeperEmulation(spec.actuators)
    t = 1794787200
    planner.ingest(plant.window(t), t)
    while t < 1794787200 + hours * 3600:
        if (t - 1794787200) % 300 == 0:
            for m, v in DEMO_PLAN.items():
                keeper.request(m, v, 900, t)
        keeper.tick(t, plant)
        t += 5
        planner.ingest(plant.window(t), t)
    return planner.est.theta.UA_drive


@pytest.mark.slow
def test_drive_exchanger_correction_removes_the_bias(design_rig_contract):
    """True UA_drive 6.5 (rig_model.UA_DRIVE). Shipped regression: the effective UA / (1 + UA/2G),
    about -3.7 % at 1.2 L/min. With the exchanger's own law: the true value."""
    plain = _ua_drive_after(2.0)
    fixed = _ua_drive_after(2.0, drive_exchanger_correction=True)
    assert plain == pytest.approx(6.5 / (1 + 6.5 / (2 * 1.2 / 60 * 4186)), rel=0.005)
    assert fixed == pytest.approx(6.5, rel=0.005)
