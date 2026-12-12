"""Probe: one decision from a few states, terminal value off vs on (shipped planner.json)."""
import calendar, sys, numpy as np
sys.path.insert(0, "edge_ai")
from edge_ai.rig import CONFIG_DIR, RigSpec, RigTheta, load_json, loop_coeffs, affine
from edge_ai.rig_mpc import RigMPC
from edge_ai.tariff import Tariff
T0 = calendar.timegm((2026, 11, 16, 0, 0, 0))
spec = RigSpec.from_contract(); th = RigTheta.from_spec(spec)
def st(top, bot, cold):
    return np.array(list(np.linspace(top, bot, spec.n_layers)) + [cold])
print("columns: terminal_value setting | heater, chiller, pump_1 duty sent | T_top, T_cold at 3 h minus now (K) | plan energy cost (placeholder tariff) | solve s")
print("hour = time of day under the PLACEHOLDER tariff; shipped planner.json otherwise; SIMULATED model")
for hour, x0 in [(2, st(50, 48, 11)), (10, st(49, 47, 11.5)), (18, st(52, 50, 10.5)), (14, st(48, 46.5, 12.0))]:
    lc = loop_coeffs(spec, th, spec.flow_max_hot * 0.6)
    Td = affine(lc.T_drive, x0[0], 24.0, 23.0)
    out = []
    for tv in (None, {"enabled": False}, {"enabled": True}, {"enabled": True, "price": "mean"}):
        cfg = dict(load_json(CONFIG_DIR / "planner.json"))
        if tv is not None:
            cfg["terminal_value"] = tv
        p = RigMPC(spec, cfg, Tariff.load()).solve(x0, th, T0 + hour * 3600, 24.0, 23.0, Td, False)
        T = p.T_pred
        out.append((tv, round(p.duties["heater_1"], 3), round(p.duties["chiller_1"], 3), round(p.duties["pump_1"], 2),
                    round(float(T[0, -1] - x0[0]), 3), round(float(T[-1, -1] - x0[-1]), 3), round(p.energy_cost, 5), round(p.solve_time_s, 2)))
    print(f"h={hour}")
    for o in out:
        print("   ", o)
    assert np.array_equal(out[0][1:6], out[1][1:6])
