"""One instrumented closed-loop episode on the stack's PlantSim (bench only).

The control loop and its control metrics are the harness's (``edge_ai.harness.run``), line
for line, so a bench run with the same contract, seed and start time gives the harness's
numbers exactly (checked: README.md, "Cross-check"). On top of it the episode records the
ground truth the harness does not keep: the true tank states, the true parameters, the true
inputs, the true ambients. Scenarios are injected from OUTSIDE the simulator, which stays
unmodified:

* ambient shift: rig_model's ``ambient`` (a module global that Rig.step reads) is wrapped
  for the episode and restored after it;
* sensor noise x k: PlantSim takes its noise from the ``rng`` it is given; ``ScaledNoise``
  multiplies every gauss() sigma by k (same stream for k = 1);
* fouling: the rig's ``RigParams`` are replaced every window with UA_drive ramped down;
* priors: the planner's Stage 2 starts from every estimated parameter x scale
  (``RigTheta.from_spec(scale=...)``, as the harness's --theta-scale).

Policies: ``mpc`` (the planner), ``fixed`` (rig_model.DEMO_PLAN, what scripts/demo_planner.py
sends: the harness's baseline) and ``thermostat`` (no planner: one setpoint at the start,
then the STM32s time out after 60 s and run the firmware's local_fallback thermostat for
the rest of the episode -- the system's designed behaviour without the AI).
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, replace
from typing import Any, Mapping, Optional

import numpy as np

from edge_ai.harness import WINDOW_S, KeeperEmulation, _import_plantsim
from edge_ai.planner_core import Planner
from edge_ai.rig import RigSpec, RigTheta, discrete_model, loop_coeffs, rig_module
from edge_ai.rig_mpc import Bands, pump2_duty_of
from edge_ai.tariff import Tariff

STEP_S = 300                       # MPC step = decision period (contract control.decision_period_s)
HORIZONS_STEPS = (1, 3, 6, 12, 24, 36)   # 5 min, 15 min, 30 min, 1 h, 2 h, 3 h
THETA_KEYS = ("UA_hot", "UA_leg", "UA_drive", "eta0", "eta_slope", "UA_cold_eff")


@dataclass(frozen=True)
class Scenario:
    name: str
    amb_shift_K: float = 0.0           # added to every site's ambient (rig_model.ambient)
    noise_scale: float = 1.0           # x every sensor noise sigma of PlantSim
    ua_drive_end_factor: float = 1.0   # UA_drive x this after `fouling_hours` (linear ramp)
    fouling_hours: float = 24.0
    theta_scale: float = 1.0           # Stage 2 priors x this

    @property
    def physics_key(self) -> tuple:
        """Scenarios with the same physics share their fixed / thermostat runs."""
        return (self.amb_shift_K, self.noise_scale, self.ua_drive_end_factor, self.fouling_hours)

    def describe(self) -> str:
        parts = []
        if self.amb_shift_K:
            parts.append(f"ambient {self.amb_shift_K:+g} K at every site")
        if self.noise_scale != 1.0:
            parts.append(f"sensor noise x{self.noise_scale:g} (every PlantSim noise sigma)")
        if self.ua_drive_end_factor != 1.0:
            parts.append(f"fouling: true UA_drive ramps linearly to x{self.ua_drive_end_factor:g} "
                         f"over {self.fouling_hours:g} h")
        if self.theta_scale != 1.0:
            parts.append(f"Stage 2 priors x{self.theta_scale:g} (UA_hot, UA_leg, UA_drive, eta0, UA_cold_eff)")
        return "; ".join(parts) or "nominal: the simulator as the stack ships it"


SCENARIOS: dict[str, Scenario] = {s.name: s for s in (
    Scenario("baseline"),
    Scenario("ambient_plus5K", amb_shift_K=5.0),
    Scenario("ambient_minus5K", amb_shift_K=-5.0),
    Scenario("noise_x2", noise_scale=2.0),
    Scenario("fouling_UAdrive_-30pct", ua_drive_end_factor=0.7),
    Scenario("priors_x0.7", theta_scale=0.7),
    Scenario("priors_x1.3", theta_scale=1.3),
)}


class ScaledNoise(random.Random):
    """random.Random whose gauss() sigma is multiplied by ``scale`` (scale 1: the same stream)."""

    def __init__(self, seed: int, scale: float = 1.0):
        self.scale = float(scale)
        super().__init__(seed)

    def gauss(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        return super().gauss(mu, sigma * self.scale)


def true_theta(rig, RM) -> dict[str, float]:
    """The parameters Stage 2 estimates, as the simulated rig really has them now."""
    p = rig.p
    eta0 = RM.PELT_ETA0 if p.pelt_eta0 is None else p.pelt_eta0
    slope = RM.PELT_ETA_SLOPE if p.pelt_eta_slope is None else p.pelt_eta_slope
    k_back = RM.K_BACK if p.k_back is None else p.k_back
    return {"UA_hot": p.UA_hot, "UA_leg": p.UA_leg, "UA_drive": p.UA_drive, "eta0": eta0, "eta_slope": slope,
            "UA_cold_eff": p.UA_cold + k_back}


# ---------------------------------------------------------------------------- episode
def run_episode(*, policy: str, scenario: Scenario, seed: int, t0: int, hours: float, spec: RigSpec,
                plant_index: Mapping[str, Any], cfg: Mapping[str, Any], tariff: Tariff, flat: Tariff,
                planner_kwargs: Optional[Mapping[str, Any]] = None, record: bool = False) -> dict:
    """One episode. Returns the harness's control metrics plus the raw ground-truth traces the
    bench metrics are computed from (``edge_ai/bench/metrics.py``)."""
    PlantSim, DEMO_PLAN = _import_plantsim()
    RM = rig_module()
    wall0 = time.perf_counter()
    orig_ambient = RM.ambient
    if scenario.amb_shift_K:
        RM.ambient = lambda site, t, _o=orig_ambient, _s=scenario.amb_shift_K: _o(site, t) + _s
    try:
        return _run(PlantSim, DEMO_PLAN, RM, policy, scenario, seed, t0, hours, spec, plant_index, dict(cfg),
                    tariff, flat, dict(planner_kwargs or {}), wall0, record)
    finally:
        RM.ambient = orig_ambient


def _run(PlantSim, DEMO_PLAN, RM, policy, sc: Scenario, seed, t0, hours, spec, plant_index, cfg, tariff, flat,
         planner_kwargs, wall0, record=False) -> dict:
    bands = Bands.from_config(spec, cfg)
    plant = PlantSim(dict(plant_index), ScaledNoise(seed, sc.noise_scale), t0, plan=None, warm=True)
    p_nominal = plant.rig.p
    keeper = KeeperEmulation(spec.actuators)
    prior = RigTheta.from_spec(spec, scale=sc.theta_scale)
    planner = Planner(spec, cfg, tariff, prior=prior, **planner_kwargs)
    period = planner.period_s
    ttl = spec.setpoint_request_stale_s
    vals = plant.window(t0)
    planner.ingest(vals, t0)
    rec = {"vals0": vals, "vals": []} if record else None
    t = t0
    end = t0 + int(hours * 3600)
    # ---- the harness's metrics (edge_ai.harness.run), unchanged
    m = {"time_s": 0.0, "in_band_s": {"hot": 0.0, "cold": 0.0, "both": 0.0},
         "max_violation_K": {"hot_hi": 0.0, "hot_lo": 0.0, "cold_hi": 0.0, "cold_lo": 0.0},
         "T_top_max": -math.inf, "above_T_max_mpc_s": 0.0,
         "energy_Wh": {a: 0.0 for a in spec.actuators}, "cost": {"tariff": 0.0, "flat": 0.0},
         "Q_cold_emulated_Wh": 0.0, "Q_drive_true_Wh": 0.0, "duty_sum": {a: 0.0 for a in spec.actuators},
         "duty_min": {a: 1.0 for a in spec.actuators}, "duty_max": {a: 0.0 for a in spec.actuators},
         "interlock_windows": {"heater_inhibit": 0, "chiller_inhibit": 0, "ksd301_open": 0},
         "mode_windows": {}, "decisions": 0, "decision_failures": 0, "solve_s": [], "slack_K_max": {},
         "rules": {"cutoff_forced_heater_off": 0, "chiller_gated_step0": 0, "above_ceiling_heater_off": 0},
         "keeper_rejected": 0}
    stm = plant.stm
    dev_hot, dev_cold = plant.board_of[spec.heater], plant.board_of[spec.chiller]
    # ---- ground-truth traces (one row per 5 s window)
    W: dict[str, list] = {k: [] for k in ("t", "truth", "y", "xhat", "nis", "n_meas", "Ta_meas", "Ta_true", "P_heat",
                                          "P_pelt", "flow", "T_drive", "theta", "theta_true")}
    D: list[dict] = []   # one row per decision
    HA: list[dict] = []  # health alerts (opt-in planner.json "descaling")
    first_request = True
    while t < end:
        if (t - t0) % period == 0:
            plan = None
            if policy == "fixed":
                plan = dict(DEMO_PLAN)
            elif policy == "thermostat":
                # one setpoint at the start (boot_safe -> remote), then nothing: after the 60 s
                # timeout every STM32 runs its local_fallback thermostat (the design without AI)
                if first_request:
                    plan = dict(DEMO_PLAN)
            elif policy == "mpc":
                d = planner.decide(t)
                if d is None:
                    m["decision_failures"] += 1
                else:
                    plan = d.duties
                    m["solve_s"].append(d.plan.solve_time_s)
                    for k, v in d.plan.slack_K.items():
                        m["slack_K_max"][k] = max(m["slack_K_max"].get(k, 0.0), v)
                    for k, v in d.plan.rules.items():
                        m["rules"][k] += int(bool(v))
                    D.append(_decision_row(t, planner, d))
            else:
                raise ValueError(f"unknown policy {policy!r}")
            if policy != "mpc" and planner.est.x is not None:
                D.append(_decision_row(t, planner, None))
            m["decisions"] += 1
            if plan:
                req_ttl = 1.0 if policy == "thermostat" else ttl
                for mach, v in plan.items():
                    keeper.request(mach, float(v), req_ttl, t)
            first_request = False
        keeper.tick(t, plant)
        e0 = dict(plant.energy)
        vals = plant.window(t + WINDOW_S)
        t += WINDOW_S
        if sc.ua_drive_end_factor != 1.0:   # fouling of the drive exchanger (scenario)
            frac = min(max((t - t0) / (sc.fouling_hours * 3600.0), 0.0), 1.0)
            plant.rig.p = replace(p_nominal, UA_drive=p_nominal.UA_drive * (1.0 - (1.0 - sc.ua_drive_end_factor) * frac))
        step = planner.ingest(vals, t)
        if rec is not None:
            rec["vals"].append((t, vals))
        for a in (planner.pop_alerts() if hasattr(planner, "pop_alerts") else ()):
            HA.append({"t": t, "state": a["state"], "drop_pct": a.get("drop_pct"), "cf": a.get("cleanliness_factor"),
                       "baseline": a.get("baseline"), "estimate": a.get("estimate")})
        e1 = plant.energy
        dJ = lambda k: e1.get(k, 0.0) - e0.get(k, 0.0)  # noqa: E731
        T = [*reversed(plant.rig.T), plant.rig.T_cold]  # rig_model order is bottom -> top
        hot_ok = bands.hot_lo <= T[0] <= bands.hot_hi
        cold_ok = bands.cold_lo <= T[-1] <= bands.cold_hi
        m["T_top_max"] = max(m["T_top_max"], T[0])
        m["above_T_max_mpc_s"] += WINDOW_S * (T[0] > bands.hot_hi)
        m["time_s"] += WINDOW_S
        m["in_band_s"]["hot"] += WINDOW_S * hot_ok
        m["in_band_s"]["cold"] += WINDOW_S * cold_ok
        m["in_band_s"]["both"] += WINDOW_S * (hot_ok and cold_ok)
        mv = m["max_violation_K"]
        mv["hot_hi"] = max(mv["hot_hi"], T[0] - bands.hot_hi)
        mv["hot_lo"] = max(mv["hot_lo"], bands.hot_lo - T[0])
        mv["cold_hi"] = max(mv["cold_hi"], T[-1] - bands.cold_hi)
        mv["cold_lo"] = max(mv["cold_lo"], bands.cold_lo - T[-1])
        p_pump = lambda mach: float(vals.get(mach, {}).get(spec.names[f"P_pump:{mach}"][1]) or 0.0)  # noqa: E731
        wh = {spec.heater: dJ("P_heater") / 3600.0, spec.chiller: dJ("P_peltier") / 3600.0,
              spec.pump_hot: p_pump(spec.pump_hot) * WINDOW_S / 3600.0,
              spec.pump_cold: p_pump(spec.pump_cold) * WINDOW_S / 3600.0}
        tot_kwh = sum(wh.values()) / 1000.0
        mid = t - WINDOW_S / 2
        m["cost"]["tariff"] += float(tariff.price(mid)) * tot_kwh
        m["cost"]["flat"] += float(flat.price(mid)) * tot_kwh
        for a, v in wh.items():
            m["energy_Wh"][a] += v
        qc = spec.get(vals, "Q_cold")
        m["Q_cold_emulated_Wh"] += (qc if math.isfinite(qc) else 0.0) * WINDOW_S / 3600.0
        m["Q_drive_true_Wh"] += dJ("Q_drive") / 3600.0
        for a in spec.actuators:
            dv = float(plant.duty.get(a, 0.0))
            m["duty_sum"][a] += dv
            m["duty_min"][a] = min(m["duty_min"][a], dv)
            m["duty_max"][a] = max(m["duty_max"][a], dv)
        m["interlock_windows"]["heater_inhibit"] += int(stm[dev_hot].heater_inhibit)
        m["interlock_windows"]["chiller_inhibit"] += int(stm[dev_cold].chiller_inhibit)
        m["interlock_windows"]["ksd301_open"] += int(plant.rig.ksd301_open)
        for dev, mode in plant.modes().items():
            m["mode_windows"].setdefault(dev, {}).setdefault(mode, 0)
            m["mode_windows"][dev][mode] += 1
        # ---- ground truth for the bench metrics
        last = plant.rig.last
        W["t"].append(t)
        W["truth"].append(T)
        W["y"].append(spec.layers(vals).tolist())
        W["xhat"].append(planner.est.x.tolist() if planner.est.x is not None else [math.nan] * len(T))
        W["nis"].append(step.nis if step is not None else math.nan)
        W["n_meas"].append(step.n_used if step is not None else 0)
        W["Ta_meas"].append([spec.get(vals, "T_amb_hot"), spec.get(vals, "T_amb_cold")])
        W["Ta_true"].append([last["T_amb1"], last["T_amb2"]])
        W["P_heat"].append(dJ("P_heater") / WINDOW_S)
        W["P_pelt"].append(dJ("P_peltier") / WINDOW_S)
        W["flow"].append(last["flow"])
        W["T_drive"].append(last["T_drive"])
        W["theta"].append([getattr(planner.est.theta, k) for k in THETA_KEYS])
        tt = true_theta(plant.rig, RM)
        W["theta_true"].append([tt[k] for k in THETA_KEYS])
    m["keeper_rejected"] = keeper.rejected
    n_win = m["time_s"] / WINDOW_S
    m["duty_mean"] = {a: m["duty_sum"].pop(a) / n_win for a in list(m["duty_sum"])}
    del m["duty_sum"]
    m["energy_Wh"]["total"] = sum(v for k, v in m["energy_Wh"].items())
    s = np.asarray(m.pop("solve_s"), float)
    m["solve_time_s"] = ({"median": float(np.median(s)), "p95": float(np.percentile(s, 95)),
                          "max": float(s.max()), "n": int(s.size), "all": s.round(4).tolist()} if s.size else
                         {"median": None, "p95": None, "max": None, "n": 0, "all": []})
    m["final_theta"] = planner.est.theta.to_dict()
    m["rls_updates"] = planner.est.n_updates
    return {**(rec or {}), "policy": policy, "scenario": sc.name, "seed": seed, "t0": t0, "hours": hours,
            "theta_scale": sc.theta_scale, "period_s": period, "metrics": m, "bands": bands.__dict__,
            "windows": {k: np.asarray(v, float) for k, v in W.items()}, "decisions": D,
            "health": {"enabled": getattr(planner, "health", None) is not None, "alerts": HA},
            "plan_tracking_online": planner.plan_tracking() if hasattr(planner, "plan_tracking") else None,
            "pump2_duty": pump2_duty_of(spec, cfg), "wall_s": time.perf_counter() - wall0}


def _decision_row(t: float, planner: Planner, d) -> dict:
    est = planner.est
    row = {"t": t, "xhat": est.x.copy(), "theta": est.theta, "Ta1": est.last.get("Ta1", math.nan),
           "Ta2": est.last.get("Ta2", math.nan)}
    if d is not None:
        row.update(T_pred=np.asarray(d.plan.T_pred, float) if d.plan.T_pred is not None else None,
                   p1=float(d.duties[planner.spec.pump_hot]))
    return row


# ---------------------------------------------------------------------------- open-loop model checks
def open_loop_errors(ep: dict, spec: RigSpec, horizons=HORIZONS_STEPS) -> dict:
    """Model fidelity: from each decision, run the planner's own linear model (the theta and
    state estimate it had then, the Peltier linearised at that lift, as the MPC does) over the
    next steps with the TRUE inputs and ambients that followed, and compare with the true
    states. Isolates the model + estimation error from the forecast and the replanning."""
    w = ep["windows"]
    tw = w["t"]
    per_step = int(round(STEP_S / WINDOW_S))
    idx_of = {int(v): i for i, v in enumerate(tw)}
    out = {h: {"T_top": [], "T_cold": [], "T_drive": []} for h in horizons}
    Hmax = max(horizons)
    ic = spec.ix_cold
    for row in ep["decisions"]:
        t_d = int(row["t"])
        i0 = idx_of.get(t_d)   # the window ending at the decision time (None for t0: skip)
        if i0 is None or not np.all(np.isfinite(row["xhat"])):
            continue
        x = np.asarray(row["xhat"], float)
        lift = row["Ta2"] - x[ic]
        cache: dict[float, tuple] = {}
        for k in range(Hmax):
            a, b = i0 + 1 + k * per_step, i0 + 1 + (k + 1) * per_step   # windows of step k
            if b > len(tw):
                break
            flow = float(np.mean(w["flow"][a:b]))
            fkey = round(flow, 3)
            if fkey not in cache:
                dm = discrete_model(spec, row["theta"], fkey, lift, STEP_S, pump2_duty=ep["pump2_duty"])
                cache[fkey] = (dm, loop_coeffs(spec, row["theta"], fkey))
            dm, lc = cache[fkey]
            ta1, ta2 = (float(np.mean(w["Ta_true"][a:b, j])) for j in (0, 1))
            u = np.array([np.mean(w["P_heat"][a:b]), np.mean(w["P_pelt"][a:b]), ta1, ta2])
            x = dm.A @ x + dm.B @ u + dm.c
            h = k + 1
            if h in out:
                truth = w["truth"][b - 1]
                drv = lc.T_drive[0] * x[0] + lc.T_drive[1] * ta1 + lc.T_drive[2] * ta2 + lc.c0
                out[h]["T_top"].append(x[0] - truth[0])
                out[h]["T_cold"].append(x[ic] - truth[ic])
                out[h]["T_drive"].append(drv - w["T_drive"][b - 1])
    return out


def plan_vs_actual(ep: dict, spec: RigSpec, horizons=HORIZONS_STEPS) -> dict:
    """Closed loop: the MPC's planned trajectory (its own inputs, persistence ambients) against
    what the plant then did (with replanning every 5 min in between)."""
    w = ep["windows"]
    tw = w["t"]
    per_step = int(round(STEP_S / WINDOW_S))
    idx_of = {int(v): i for i, v in enumerate(tw)}
    out = {h: {"T_top": [], "T_cold": [], "T_drive": []} for h in horizons}
    ic = spec.ix_cold
    for row in ep["decisions"]:
        Tp = row.get("T_pred")
        i0 = idx_of.get(int(row["t"]))
        if Tp is None or i0 is None:
            continue
        lc = loop_coeffs(spec, row["theta"], spec.flow_max_hot * row["p1"])
        for h in horizons:
            b = i0 + h * per_step
            if b >= len(tw) or h >= Tp.shape[1]:
                continue
            truth = w["truth"][b]
            drv = lc.T_drive[0] * Tp[0, h] + lc.T_drive[1] * row["Ta1"] + lc.T_drive[2] * row["Ta2"] + lc.c0
            out[h]["T_top"].append(Tp[0, h] - truth[0])
            out[h]["T_cold"].append(Tp[ic, h] - truth[ic])
            out[h]["T_drive"].append(drv - w["T_drive"][b])
    return out
