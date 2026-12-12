"""Per-episode metrics, from the ground-truth traces of ``episode.run_episode`` (bench only)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from edge_ai.rig import RigSpec

from .episode import HORIZONS_STEPS, STEP_S, THETA_KEYS, open_loop_errors, plan_vs_actual

CONV_TOL = 0.05     # Stage 2 "converged": within 5 % of the true value and staying there
TRAJ_EVERY = 60     # windows (5 min) between the stored Stage 2 trajectory points


def _err_stats(e) -> dict:
    e = np.asarray(e, float)
    e = e[np.isfinite(e)]
    if not e.size:
        return {"n": 0, "bias": None, "mae": None, "rmse": None, "max_abs": None}
    return {"n": int(e.size), "bias": float(e.mean()), "mae": float(np.abs(e).mean()),
            "rmse": float(np.sqrt((e ** 2).mean())), "max_abs": float(np.abs(e).max())}


def _horizon_table(d: dict) -> dict:
    return {str(h * STEP_S // 60) + "min": {v: _err_stats(e) for v, e in by.items()} for h, by in d.items()}


def stage1(ep: dict, spec: RigSpec) -> dict:
    """KF state estimate vs PlantSim truth, every 5 s window; NIS consistency."""
    w = ep["windows"]
    names = [*spec.hot_layers, spec.cold_var]
    err = w["xhat"] - w["truth"]
    raw = w["y"] - w["truth"]   # the signed 5 s window mean itself, as a reference for the KF
    out = {"states": {n: _err_stats(err[:, i]) for i, n in enumerate(names)},
           "raw_measurement": {n: _err_stats(raw[:, i]) for i, n in enumerate(names)}}
    nis, m = w["nis"], w["n_meas"].astype(int)
    ok = np.isfinite(nis) & (m > 0)
    if ok.any():
        lo, hi = stats.chi2.ppf(0.025, m[ok]), stats.chi2.ppf(0.975, m[ok])
        out["nis"] = {"n": int(ok.sum()), "mean": float(nis[ok].mean()), "dof": float(m[ok].mean()),
                      "mean_over_dof": float((nis[ok] / m[ok]).mean()),
                      "coverage95": float(((nis[ok] >= lo) & (nis[ok] <= hi)).mean()),
                      "frac_above_975": float((nis[ok] > hi).mean()), "frac_below_025": float((nis[ok] < lo).mean())}
    else:
        out["nis"] = {"n": 0}
    return out


def stage2(ep: dict) -> dict:
    """RLS estimates vs the rig's true parameters: final error, convergence time, trajectory."""
    w = ep["windows"]
    th, tr = w["theta"], w["theta_true"]
    t_h = (w["t"] - ep["t0"]) / 3600.0
    rel = th / tr - 1.0
    out: dict[str, Any] = {"final_est": {}, "final_true": {}, "final_err_pct": {}, "mean_abs_err_pct_last6h": {},
                           "conv_time_h": {}}
    last6 = t_h >= t_h[-1] - 6.0
    for j, k in enumerate(THETA_KEYS):
        r = rel[:, j]
        out["final_est"][k] = float(th[-1, j])
        out["final_true"][k] = float(tr[-1, j])
        out["final_err_pct"][k] = float(100 * r[-1])
        out["mean_abs_err_pct_last6h"][k] = float(100 * np.abs(r[last6]).mean())
        bad = np.nonzero(np.abs(r) > CONV_TOL)[0]
        if not bad.size:
            out["conv_time_h"][k] = 0.0
        elif bad[-1] == len(r) - 1:
            out["conv_time_h"][k] = None          # not within 5 % at the end
        else:
            out["conv_time_h"][k] = float(t_h[bad[-1] + 1])
    sel = slice(TRAJ_EVERY - 1, None, TRAJ_EVERY)
    out["traj"] = {"t_h": t_h[sel].round(4).tolist(),
                   "est": {k: th[sel, j].round(5).tolist() for j, k in enumerate(THETA_KEYS)},
                   "true": {k: tr[sel, j].round(5).tolist() for j, k in enumerate(THETA_KEYS)}}
    return out


def stage3(ep: dict, horizons=HORIZONS_STEPS) -> dict:
    """Ambient forecasts at each decision vs the true 5-min mean ambient of each future step.
    Persistence = the last measured ambient (planner_core.PersistenceForecaster). The 5-min
    series are stored so other forecasters can be scored offline on the same data."""
    w = ep["windows"]
    per_step = int(round(STEP_S / 5))
    n_steps = len(w["t"]) // per_step
    true5 = w["Ta_true"][: n_steps * per_step].reshape(n_steps, per_step, 2).mean(axis=1)
    meas5 = w["Ta_meas"][: n_steps * per_step].reshape(n_steps, per_step, 2).mean(axis=1)
    idx_of = {int(v): i for i, v in enumerate(w["t"])}
    pers = {h: {"Ta1": [], "Ta2": []} for h in horizons}
    for row in ep["decisions"]:
        i0 = idx_of.get(int(row["t"]))
        if i0 is None or (i0 + 1) % per_step:
            continue
        s0 = (i0 + 1) // per_step   # first future step
        for h in horizons:
            s = s0 + h - 1
            if s < n_steps:
                pers[h]["Ta1"].append(row["Ta1"] - true5[s, 0])
                pers[h]["Ta2"].append(row["Ta2"] - true5[s, 1])
    return {"persistence": _horizon_table(pers),
            "series_5min": {"t": [int(ep["t0"] + STEP_S * (k + 1)) for k in range(n_steps)],
                            "Ta_true": true5.round(4).tolist(), "Ta_meas": meas5.round(4).tolist()}}


def health(ep: dict) -> dict:
    """Descaling alerts (opt-in monitor) against the true UA_drive drop since t0."""
    h = ep.get("health") or {"enabled": False, "alerts": []}
    if not h["enabled"]:
        return {"enabled": False}
    w = ep["windows"]
    ua = w["theta_true"][:, THETA_KEYS.index("UA_drive")]
    drop = 1.0 - ua / ua[0]
    t_h = (w["t"] - ep["t0"]) / 3600.0
    idx_of = {int(v): i for i, v in enumerate(w["t"])}
    alerts = []
    for a in h["alerts"]:
        i = idx_of.get(int(a["t"]))
        alerts.append({**a, "t_h": (a["t"] - ep["t0"]) / 3600.0,
                       "true_drop_pct": float(100 * drop[i]) if i is not None else None})
    raised = [a for a in alerts if a["state"] == "raised"]
    cross = np.nonzero(drop >= 0.15)[0]
    t15 = float(t_h[cross[0]]) if cross.size else None
    return {"enabled": True, "alerts": alerts, "n_raised": len(raised),
            "first_raise_h": raised[0]["t_h"] if raised else None,
            "true_drop_15pct_at_h": t15,
            "delay_after_15pct_h": (raised[0]["t_h"] - t15) if raised and t15 is not None else None,
            "hours": float(t_h[-1])}


def summarize(ep: dict, spec: RigSpec) -> dict:
    m = ep["metrics"]
    T = m["time_s"]
    mv = m["max_violation_K"]
    solve = m["solve_time_s"]
    modes = {}
    for dev, cnt in m["mode_windows"].items():
        n = sum(cnt.values())
        modes[dev] = {k: v / n for k, v in cnt.items()}
    control = {
        "energy_Wh": m["energy_Wh"], "cost_placeholder": m["cost"]["tariff"], "cost_flat": m["cost"]["flat"],
        "in_band_pct": {k: 100 * v / T for k, v in m["in_band_s"].items()},
        "worst_violation_K": {"hot": max(mv["hot_hi"], mv["hot_lo"], 0.0), "cold": max(mv["cold_hi"], mv["cold_lo"], 0.0),
                              **mv},
        "T_top_max": m["T_top_max"], "above_T_max_mpc_s": m["above_T_max_mpc_s"],
        "Q_cold_emulated_Wh": m["Q_cold_emulated_Wh"], "Q_drive_true_Wh": m["Q_drive_true_Wh"],
        "solve_time_s": {k: solve[k] for k in ("median", "p95", "max", "n")}, "solve_all_s": solve["all"],
        "decisions": m["decisions"], "decision_failures": m["decision_failures"], "rules": m["rules"],
        "slack_K_max": m["slack_K_max"], "interlock_windows": m["interlock_windows"], "mode_fraction": modes,
        "duty_mean": m["duty_mean"], "keeper_rejected": m["keeper_rejected"], "rls_updates": m["rls_updates"],
    }
    out = {k: ep[k] for k in ("policy", "scenario", "seed", "t0", "hours", "theta_scale", "wall_s")}
    out.update(control=control, stage1=stage1(ep, spec), stage2=stage2(ep),
               model_open_loop=_horizon_table(open_loop_errors(ep, spec)), stage3=stage3(ep))
    out["plan_vs_actual"] = _horizon_table(plan_vs_actual(ep, spec)) if ep["policy"] == "mpc" else None
    out["health"] = health(ep)
    if ep.get("plan_tracking_online") is not None:   # opt-in online metric (vs the KF), next to the offline one (vs truth)
        out["plan_vs_actual_online"] = ep["plan_tracking_online"]
    return out
