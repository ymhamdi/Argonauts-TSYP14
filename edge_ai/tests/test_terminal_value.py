"""Opt-in MPC terminal value (planner.json ``terminal_value``): off unless enabled, and when
on it can only keep more stored energy at the end of the horizon, never less."""

import calendar

import numpy as np
import pytest

from edge_ai.rig import CONFIG_DIR, RigSpec, RigTheta, affine, load_json, loop_coeffs
from edge_ai.rig_mpc import RigMPC
from edge_ai.tariff import Tariff

T0 = calendar.timegm((2026, 11, 16, 0, 0, 0))


@pytest.fixture(scope="module")
def spec():
    return RigSpec.from_contract()


def _solve(spec, tv, hour, top, bot, cold):
    cfg = dict(load_json(CONFIG_DIR / "planner.json"))
    if tv is not None:
        cfg["terminal_value"] = tv
    th = RigTheta.from_spec(spec)
    x0 = np.array(list(np.linspace(top, bot, spec.n_layers)) + [cold])
    lc = loop_coeffs(spec, th, spec.flow_max_hot * 0.6)
    plan = RigMPC(spec, cfg, Tariff.load()).solve(x0, th, T0 + hour * 3600, 24.0, 23.0,
                                                  affine(lc.T_drive, top, 24.0, 23.0), False)
    assert plan.ok
    return plan, x0


def _stored_used_J(spec, plan, x0):
    """Heat the hot layers lost plus the heat the cold tank gained, end of horizon vs now."""
    ic = spec.ix_cold
    T = plan.T_pred
    return spec.C_hot / spec.n_layers * float(np.sum(x0[:ic] - T[:ic, -1])), float(T[ic, -1] - x0[ic])


def test_absent_and_disabled_give_the_shipped_plan(spec):
    a, _ = _solve(spec, None, 14, 48.0, 46.5, 12.0)
    b, _ = _solve(spec, {"enabled": False, "price": "mean", "weight": 5.0}, 14, 48.0, 46.5, 12.0)
    assert a.duties == b.duties
    np.testing.assert_array_equal(a.T_pred, b.T_pred)


def test_enabled_keeps_at_least_as_much_stored_energy(spec):
    """Adding a charge on the energy used up can only lower it at the optimum. At 14:00 under
    the placeholder tariff, "mean" pricing makes the plan store heat and cold for later."""
    off, x0 = _solve(spec, None, 14, 48.0, 46.5, 12.0)
    on, _ = _solve(spec, {"enabled": True, "price": "mean"}, 14, 48.0, 46.5, 12.0)
    hot_off, cold_off = _stored_used_J(spec, off, x0)
    hot_on, cold_on = _stored_used_J(spec, on, x0)
    assert hot_on < hot_off and cold_on < cold_off


def test_bad_price_mode_is_refused(spec):
    with pytest.raises(ValueError, match="terminal_value.price"):
        _solve(spec, {"enabled": True, "price": "last"}, 2, 50.0, 48.0, 11.0)
