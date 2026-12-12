"""The opt-in upgrade profile is planner.json plus the measured Phase B / C keys, nothing else."""
from __future__ import annotations

from edge_ai.planner_core import Planner
from edge_ai.rig import CONFIG_DIR, RigSpec, load_json

CHANGED = {"drive_floor_margin_K", "estimator", "descaling", "plan_tracking"}


def _data(cfg: dict) -> dict:
    return {k: v for k, v in cfg.items() if not k.startswith("_")}


def test_profile_is_planner_json_plus_the_phase_b_keys():
    base, up = _data(load_json(CONFIG_DIR / "planner.json")), _data(load_json(CONFIG_DIR / "planner.upgrade.json"))
    assert {k for k in up if k not in base or up[k] != base[k]} == CHANGED
    assert set(base) <= set(up)
    assert base["drive_floor_margin_K"] == 0.3 and "estimator" not in base   # the shipped default is untouched


def test_profile_reaches_the_planner(design_rig_contract):
    p = Planner(RigSpec.from_contract(), load_json(CONFIG_DIR / "planner.upgrade.json"))
    e = p.est
    assert e.drive_corr and (e.q, e.r) == (1e-5, 1.8e-4)
    assert e.rls["UA_drive"].lam == 0.95 and e.rls["cold"].lam == 0.9995 and e.rls["UA_hot"].lam == 0.995
    assert p.mpc.bands.drive_floor == p.mpc.bands.gate_T_drive
    assert p.health is not None and p.tracker is not None and p.forecaster.name == "persistence"
