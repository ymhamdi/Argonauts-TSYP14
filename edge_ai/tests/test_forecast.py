"""Stage 3 forecasters (opt-in): the methods, the planner wiring, persistence as the default."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from edge_ai.forecast import AmbientForecaster, forecast
from edge_ai.planner_core import PersistenceForecaster, Planner, make_forecaster
from edge_ai.rig import CONFIG_DIR, RigSpec, load_json


def test_methods_on_a_periodic_signal():
    P, H = 24, 36
    x = 20 + np.sin(2 * np.pi * np.arange(200) / P)[:, None]
    i = 150
    assert np.allclose(forecast("persistence", x, i, H, P), x[i - 1])
    assert np.allclose(forecast("seasonal_naive", x, i, H, P), x[i:i + H], atol=1e-12)
    assert np.allclose(forecast("seasonal_damped", x, i, H, P, phi=0.9), x[i:i + H], atol=1e-12)


def test_ambient_forecaster_falls_back_until_one_period():
    f = AmbientForecaster("seasonal_naive", step_s=300, period_s=3600)
    est = SimpleNamespace(last={"Ta1": 24.0, "Ta2": 23.0})
    for k in range(5):
        f.observe(k * 300.0, est)
    a1, a2 = f.ambients(est, 6, 5 * 300.0)
    assert f.fallback and np.all(a1 == 24.0) and np.all(a2 == 23.0)
    for k in range(5, 40):
        est.last = {"Ta1": 24 + math.sin(2 * math.pi * k / 12), "Ta2": 23.0}
        f.observe(k * 300.0, est)
    a1, _ = f.ambients(est, 6, 39 * 300.0 + 1)
    assert not f.fallback
    assert a1 == pytest.approx([24 + math.sin(2 * math.pi * k / 12) for k in range(40, 46)], abs=1e-9)


def test_default_is_persistence_and_seasonal_is_opt_in(design_rig_contract):
    cfg = dict(load_json(CONFIG_DIR / "planner.json"))
    assert cfg["forecaster"] == "persistence"
    assert isinstance(Planner(RigSpec.from_contract(), cfg).forecaster, PersistenceForecaster)
    f = make_forecaster("seasonal_damped", {"forecaster_period_s": 7200, "forecaster_phi": 0.5}, 300.0)
    assert isinstance(f, AmbientForecaster) and f.period_s == 7200 and f.phi == 0.5
    with pytest.raises(RuntimeError):
        make_forecaster("gru")
