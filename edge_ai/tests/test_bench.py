"""edge_ai/bench: the scenario injection and one short episode (SIMULATED, PlantSim)."""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import numpy as np
import pytest

EDGE = Path(__file__).resolve().parents[1]
if str(EDGE) not in sys.path:
    sys.path.insert(0, str(EDGE))

from bench.episode import SCENARIOS, ScaledNoise, run_episode  # noqa: E402
from bench.metrics import summarize  # noqa: E402
from bench.run import DESIGN_V4 as BENCH_DESIGN_V4, t0_of  # noqa: E402
from conftest import DESIGN_V4  # noqa: E402

from edge_ai.harness import _import_plantsim  # noqa: E402
from edge_ai.rig import CONFIG_DIR, RigSpec, load_json, rig_module  # noqa: E402
from edge_ai.tariff import Tariff  # noqa: E402


def test_bench_design_rig_is_the_tests_design_rig():
    assert BENCH_DESIGN_V4 == DESIGN_V4


def test_scaled_noise_same_stream_at_1_and_scaled_at_2():
    a, b, c = random.Random(5), ScaledNoise(5, 1.0), ScaledNoise(5, 2.0)
    xa = [a.gauss(0.0, 0.03) for _ in range(50)]
    assert xa == [b.gauss(0.0, 0.03) for _ in range(50)]
    assert np.allclose([2 * x for x in xa], [c.gauss(0.0, 0.03) for _ in range(50)])


def test_start_times_are_5min_slots_of_the_day():
    t = [t0_of(s, "random") for s in range(1, 11)]
    assert all((x - t0_of(0, "fixed")) % 300 == 0 and 0 <= x - t0_of(0, "fixed") < 86400 for x in t)
    assert t == [t0_of(s, "random") for s in range(1, 11)]       # reproducible


@pytest.mark.parametrize("policy,scenario", [("fixed", "ambient_plus5K"), ("mpc", "fouling_UAdrive_-30pct")])
def test_short_episode_metrics(design_rig_contract, policy, scenario):
    _import_plantsim()
    from argosec.siteconfig import load_site, machine_index
    RM = rig_module()
    amb = RM.ambient
    spec = RigSpec.from_contract(design_rig_contract)
    cfg = load_json(CONFIG_DIR / "planner.json")
    tariff, flat = Tariff.load(CONFIG_DIR / "tariff.placeholder.json"), Tariff.load(CONFIG_DIR / "tariff.flat.json")
    ep = run_episode(policy=policy, scenario=SCENARIOS[scenario], seed=3, t0=t0_of(0, "fixed"), hours=0.25,
                     spec=spec, plant_index=machine_index(load_site(design_rig_contract)), cfg=cfg, tariff=tariff,
                     flat=flat)
    assert RM.ambient is amb                                  # the ambient patch is undone
    w = ep["windows"]
    assert len(w["t"]) == 180
    if scenario == "ambient_plus5K":                         # the plant saw the shift
        assert np.all(w["Ta_true"][:, 0] > RM.AMBIENT_BASE[spec.site_hot] + 5 - RM.AMB_AMPL - 1e-9)
    if scenario.startswith("fouling"):                        # true UA_drive ramps down from 6.5
        ua = w["theta_true"][:, 2]
        assert ua[0] < 6.5 and np.all(np.diff(ua) < 0) and math.isclose(ua[-1], 6.5 * (1 - 0.3 * 0.25 / 24))
    s = summarize(ep, spec)
    assert s["control"]["energy_Wh"]["total"] > 0
    assert all(math.isfinite(v["rmse"]) for v in s["stage1"]["states"].values())
    assert s["model_open_loop"]["5min"]["T_top"]["n"] >= 1
    assert (s["plan_vs_actual"] is None) == (policy != "mpc")
