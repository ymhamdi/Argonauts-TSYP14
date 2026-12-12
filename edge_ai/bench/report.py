"""Aggregate the per-run JSONs of a bench directory into summary.json and summary.md."""

from __future__ import annotations

import json
import math
import os
import platform
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Optional

import numpy as np
from scipy import stats

from edge_ai.rig import CONFIG_DIR, REPO_ROOT

from .episode import HORIZONS_STEPS, SCENARIOS, STEP_S, THETA_KEYS

HZ = [f"{h * STEP_S // 60}min" for h in HORIZONS_STEPS]
HZ_LABEL = {"5min": "5 min", "15min": "15 min", "30min": "30 min", "60min": "1 h", "120min": "2 h", "180min": "3 h"}


# ---------------------------------------------------------------------------- stats
def agg(values: Iterable[Any]) -> dict:
    v = np.array([x for x in values if isinstance(x, (int, float)) and math.isfinite(x)], float)
    n = int(v.size)
    if not n:
        return {"n": 0}
    mean = float(v.mean())
    std = float(v.std(ddof=1)) if n > 1 else 0.0
    half = float(stats.t.ppf(0.975, n - 1) * std / math.sqrt(n)) if n > 1 else math.nan
    return {"n": n, "mean": mean, "std": std, "ci95": [mean - half, mean + half], "ci95_half": half,
            "min": float(v.min()), "median": float(np.median(v)), "max": float(v.max()), "values": v.tolist()}


def get(d: Any, path: str) -> Any:
    for k in path.split("."):
        if d is None:
            return None
        d = d.get(k) if isinstance(d, dict) else None
    return d


def f(a: dict, nd: int = 0, ci: bool = True, unit: str = "") -> str:
    """'mean ± std [CI lo, hi]' (n seeds)."""
    if not a or not a.get("n"):
        return "n/a"
    m, s = a["mean"], a["std"]
    txt = f"{m:.{nd}f} ± {s:.{nd}f}{unit}"
    if ci and a["n"] > 1:
        lo, hi = a["ci95"]
        txt += f" [{lo:.{nd}f}, {hi:.{nd}f}]"
    return txt


# ---------------------------------------------------------------------------- provenance
def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def provenance() -> dict:
    from edge_ai.harness import provenance as hp
    vers = {}
    for mod in ("numpy", "scipy", "cvxpy", "highspy"):
        try:
            vers[mod] = __import__(mod).__version__
        except Exception:  # noqa: BLE001
            vers[mod] = None
    dirty = _git("status", "--porcelain", "--", "edge_ai/edge_ai", "edge_ai/settings", "security/tools", "contract")
    return {**hp(), "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
            "planner_code_or_settings_uncommitted": bool(dirty), "uncommitted": dirty.splitlines(),
            "python": sys.version.split()[0], "packages": vers, "platform": platform.platform(),
            "cpu_count": os.cpu_count(),
            "planner_json_sha256": __import__("hashlib").sha256((CONFIG_DIR / "planner.json").read_bytes()).hexdigest()}


# ---------------------------------------------------------------------------- aggregate
def load_runs(out: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "runs").glob("*.json"))]


def aggregate(runs: list[dict]) -> dict:
    by: dict[tuple, list[dict]] = defaultdict(list)
    for r in runs:
        by[(r["scenario"], r["policy"])].append(r)
    res: dict[str, Any] = {"groups": {}, "paired": {}}
    ctrl_paths = ["control.energy_Wh.total", "control.energy_Wh.heater_1", "control.energy_Wh.chiller_1",
                  "control.cost_placeholder", "control.cost_flat", "control.in_band_pct.hot",
                  "control.in_band_pct.cold", "control.in_band_pct.both", "control.worst_violation_K.hot",
                  "control.worst_violation_K.cold", "control.T_top_max", "control.above_T_max_mpc_s",
                  "control.Q_cold_emulated_Wh", "control.solve_time_s.median", "control.solve_time_s.p95",
                  "control.solve_time_s.max", "control.decision_failures", "control.duty_mean.heater_1",
                  "control.duty_mean.chiller_1", "control.duty_mean.pump_1"]
    for (sc, pol), rs in sorted(by.items()):
        g: dict[str, Any] = {"seeds": sorted(r["seed"] for r in rs), "n": len(rs)}
        g["control"] = {p.split(".", 1)[1]: agg(get(r, p) for r in rs) for p in ctrl_paths}
        pooled = np.concatenate([np.asarray(r["control"]["solve_all_s"], float) for r in rs]) if rs else np.array([])
        g["control"]["solve_pooled_s"] = ({"n": int(pooled.size), "median": float(np.median(pooled)),
                                           "p95": float(np.percentile(pooled, 95)), "max": float(pooled.max())}
                                          if pooled.size else {"n": 0})
        states = list(rs[0]["stage1"]["states"])
        g["stage1"] = {
            "rmse": {s: agg(get(r, f"stage1.states.{s}.rmse") for r in rs) for s in states},
            "max_abs": {s: agg(get(r, f"stage1.states.{s}.max_abs") for r in rs) for s in states},
            "bias": {s: agg(get(r, f"stage1.states.{s}.bias") for r in rs) for s in states},
            "raw_rmse": {s: agg(get(r, f"stage1.raw_measurement.{s}.rmse") for r in rs) for s in states},
            "nis_mean_over_dof": agg(get(r, "stage1.nis.mean_over_dof") for r in rs),
            "nis_coverage95": agg(get(r, "stage1.nis.coverage95") for r in rs),
            "nis_frac_above_975": agg(get(r, "stage1.nis.frac_above_975") for r in rs),
            "nis_frac_below_025": agg(get(r, "stage1.nis.frac_below_025") for r in rs),
        }
        g["stage2"] = {
            "final_err_pct": {k: agg(get(r, f"stage2.final_err_pct.{k}") for r in rs) for k in THETA_KEYS},
            "abs_final_err_pct": {k: agg(abs(get(r, f"stage2.final_err_pct.{k}")) for r in rs) for k in THETA_KEYS},
            "mean_abs_err_pct_last6h": {k: agg(get(r, f"stage2.mean_abs_err_pct_last6h.{k}") for r in rs)
                                        for k in THETA_KEYS},
            "conv_time_h": {k: {**agg(get(r, f"stage2.conv_time_h.{k}") for r in rs),
                                "not_converged": sum(get(r, f"stage2.conv_time_h.{k}") is None for r in rs)}
                            for k in THETA_KEYS},
        }
        for key in ("model_open_loop", "plan_vs_actual"):
            if rs[0].get(key) is None:
                g[key] = None
                continue
            g[key] = {h: {v: {m: agg(get(r, f"{key}.{h}.{v}.{m}") for r in rs) for m in ("rmse", "bias", "max_abs")}
                          for v in ("T_top", "T_cold", "T_drive")} for h in HZ}
        g["stage3"] = {"persistence": {h: {v: {m: agg(get(r, f"stage3.persistence.{h}.{v}.{m}") for r in rs)
                                               for m in ("mae", "rmse", "bias")} for v in ("Ta1", "Ta2")}
                                       for h in HZ}}
        hs = [r.get("health") or {} for r in rs]
        if any(h.get("enabled") for h in hs):
            on = [h for h in hs if h.get("enabled")]
            g["health"] = {"runs": len(on), "runs_with_raise": sum(h["n_raised"] > 0 for h in on),
                           "raises": sum(h["n_raised"] for h in on), "hours": sum(h["hours"] for h in on),
                           "first_raise_h": agg(h["first_raise_h"] for h in on),
                           "true_drop_at_first_raise_pct": agg(next((a["true_drop_pct"] for a in h["alerts"]
                                                                     if a["state"] == "raised"), None) for h in on),
                           "delay_after_15pct_h": agg(h["delay_after_15pct_h"] for h in on)}
        res["groups"][f"{sc}|{pol}"] = g
    # paired per seed: the same scenario (physics, noise stream, start time) for both policies
    scen = sorted({sc for sc, _ in by})
    for sc in scen:
        for a, b in (("mpc", "fixed"), ("mpc", "thermostat"), ("fixed", "thermostat")):
            ra = {r["seed"]: r for r in by.get((sc, a), [])}
            rb = {r["seed"]: r for r in by.get((sc, b), [])}
            common = sorted(set(ra) & set(rb))
            if not common:
                continue
            d: dict[str, Any] = {"seeds": common}
            for name, p in (("energy_Wh", "control.energy_Wh.total"), ("cost_placeholder", "control.cost_placeholder"),
                            ("cost_flat", "control.cost_flat"), ("in_band_hot_pct", "control.in_band_pct.hot"),
                            ("in_band_cold_pct", "control.in_band_pct.cold")):
                xa = [get(ra[s], p) for s in common]
                xb = [get(rb[s], p) for s in common]
                d[name] = agg(x - y for x, y in zip(xa, xb))
                if name in ("energy_Wh", "cost_placeholder", "cost_flat"):
                    d[name + "_pct"] = agg(100.0 * (x - y) / y for x, y in zip(xa, xb))
            res["paired"][f"{sc}|{a}-{b}"] = d
    return res


# ---------------------------------------------------------------------------- report
def write_report(out: Path, meta: dict) -> None:
    out = Path(out)
    mpath = out / "meta.json"
    old = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    inv = old.get("invocations", [])
    if "started_utc" in meta:
        inv.append({k: meta[k] for k in ("command", "started_utc", "wall_s", "workers") if k in meta})
    if meta.get("report_only") and old:      # keep the command that produced the runs
        meta = {**old, "report_command": meta["command"]}
    else:
        meta = {**old, **{k: v for k, v in meta.items() if k not in ("started_utc", "wall_s", "report_only")},
                "invocations": inv}
    mpath.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    runs = load_runs(out)
    res = aggregate(runs)
    prov = provenance()
    summary = {"label": "SIMULATED: PlantSim (security/tools/sim_nodes.py), not rig or field data",
               "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "provenance": prov, "meta": meta,
               "scenarios": {s: {"definition": SCENARIOS[s].describe(), **SCENARIOS[s].__dict__}
                             for s in meta["scenarios"] if s in SCENARIOS},
               "tariffs": {"placeholder": json.loads((CONFIG_DIR / "tariff.placeholder.json").read_text())["label"],
                           "flat": json.loads((CONFIG_DIR / "tariff.flat.json").read_text())["label"]},
               "n_runs": len(runs), "runs": sorted(f"runs/{r['scenario']}__{r['policy']}__s{r['seed']}.json" for r in runs),
               "results": res}
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (out / "summary.md").write_text(render_md({**summary, "out_dir": str(out)}), encoding="utf-8")


def _g(res: dict, sc: str, pol: str) -> Optional[dict]:
    return res["groups"].get(f"{sc}|{pol}")


def render_md(S: dict) -> str:
    res, meta, prov = S["results"], S["meta"], S["provenance"]
    scen = [s for s in meta["scenarios"] if any(k.startswith(s + "|") for k in res["groups"])]
    pols = [p for p in ("mpc", "fixed", "thermostat") if any(k.endswith("|" + p) for k in res["groups"])]
    seeds = meta["seeds"]
    t0s = meta["t0"]
    L = [f"# edge_ai bench{': ' + meta['label'] if meta.get('label') else ''} (SIMULATED)", "",
         "**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, "
         f"files identical to `{prov['stack_ref']}`: **{prov['plantsim_files_identical_to_stack']}**). "
         "None of it is rig or field data.", "",
         f"- Commit `{prov['head_commit'][:10]}` on `{prov['branch']}`; planner code/settings uncommitted: "
         f"**{prov['planner_code_or_settings_uncommitted']}**. planner.json sha256 `{prov['planner_json_sha256'][:16]}…`.",
         f"- Command: `{meta['command']}`",
         f"- Seeds: {', '.join(map(str, seeds))} ({len(seeds)}). Seed = PlantSim sensor-noise stream"
         + (" + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed)." if meta["start"] == "random"
            else "; every run starts 2026-11-16 00:00 UTC."),
         "- Start times (UTC): " + ", ".join(
             f"s{s} {time.strftime('%H:%M', time.gmtime(int(t0s[str(s)] if str(s) in t0s else t0s[s])))}" for s in seeds),
         f"- Rig: **{meta['rig']}** — contract `{meta['contract']}` sha256 `{meta['contract_sha256'][:16]}…` "
         f"(source contract/site.example.json sha256 `{meta['contract_source_sha256'][:16]}…`, not modified).",
         f"- {meta['hours']:g} h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED "
         "(edge_ai.harness.KeeperEmulation).",
         f"- Tariff: **{S['tariffs']['placeholder']}**; flat reference: {S['tariffs']['flat']}.",
         f"- Planner overrides: `{json.dumps(meta['cfg_over'])}`" + (" (none: the shipped defaults)" if not meta["cfg_over"] else ""),
         f"- Runs: {S['n_runs']}. Episodes ran {meta.get('workers', '?')} at a time on {prov['cpu_count']} logical CPUs: "
         "solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).",
         "- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same "
         "seed (same noise stream, start time and physics) for both policies.", "",
         "Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = "
         "rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, "
         "then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).", "",
         ]
    notes = Path(S["out_dir"]) / "notes.md"
    if notes.exists():     # hand-written findings, kept when the tables are regenerated
        L += [notes.read_text(encoding="utf-8").rstrip(), ""]
    L += ["## Scenarios", "", "| Scenario | Definition |", "|---|---|"]
    for s in scen:
        L.append(f"| {s} | {S['scenarios'][s]['definition']} |")
    # ---- control
    L += ["", "## 1. Control", "",
          "| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | "
          "Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for s in scen:
        for p in pols:
            g = _g(res, s, p)
            if not g:
                continue
            c = g["control"]
            sp = c["solve_pooled_s"]
            L.append(f"| {s} | {p} | {f(c['energy_Wh.total'])} | {f(c['cost_placeholder'], 3, ci=False)} | "
                     f"{f(c['cost_flat'], 3, ci=False)} | {f(c['in_band_pct.hot'], 1, ci=False)} | "
                     f"{f(c['in_band_pct.cold'], 1, ci=False)} | {c['worst_violation_K.hot'].get('max', 0):.2f} / "
                     f"{c['worst_violation_K.cold'].get('max', 0):.2f} (max over seeds) | "
                     f"{c['T_top_max'].get('max', math.nan):.2f} | "
                     + (f"{sp['median']:.2f} / {sp['p95']:.2f}" if sp.get("n") else "–") + " |")
    L += ["", "### MPC vs fixed plan, paired per seed", "",
          "| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | "
          "ΔCost flat % | ΔIn band cold (pts) |", "|---|---|---|---|---|---|---|"]
    for s in scen:
        d = res["paired"].get(f"{s}|mpc-fixed")
        if not d:
            continue
        e = d["energy_Wh_pct"]
        L.append(f"| {s} | {f(d['energy_Wh'])} | {f(e, 1)} | {e['min']:.1f} / {e['median']:.1f} / {e['max']:.1f} | "
                 f"{f(d['cost_placeholder_pct'], 1)} | {f(d['cost_flat_pct'], 1)} | {f(d['in_band_cold_pct'], 1, ci=False)} |")
    if any(k.endswith("|mpc-thermostat") for k in res["paired"]):
        L += ["", "### MPC vs the local_fallback thermostat (no AI), paired per seed", "",
              "| Scenario | ΔElectricity Wh | ΔElectricity % | ΔIn band hot (pts) | ΔIn band cold (pts) |",
              "|---|---|---|---|---|"]
        for s in scen:
            d = res["paired"].get(f"{s}|mpc-thermostat")
            if d:
                L.append(f"| {s} | {f(d['energy_Wh'])} | {f(d['energy_Wh_pct'], 1)} | "
                         f"{f(d['in_band_hot_pct'], 1, ci=False)} | {f(d['in_band_cold_pct'], 1, ci=False)} |")
    # per-seed listing for the baseline
    d = res["paired"].get("baseline|mpc-fixed")
    if d:
        L += ["", "Baseline, MPC vs fixed per seed (%): " + ", ".join(
            f"s{s} {v:+.1f}" for s, v in zip(d["seeds"], d["energy_Wh_pct"]["values"]))]
    # ---- stage 1
    L += ["", "## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window", ""]
    any_g = next(iter(res["groups"].values()))
    states = list(any_g["stage1"]["rmse"])
    L += ["RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). "
          "NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.", "",
          "| Scenario | Policy | " + " | ".join(f"{s} RMSE (raw)" for s in states) + " | max abs err K (worst state, worst seed) "
          "| NIS/dof | NIS 95 % coverage |", "|---|---|" + "---|" * (len(states) + 3)]
    for s in scen:
        for p in pols:
            g = _g(res, s, p)
            if not g:
                continue
            st = g["stage1"]
            worst = max((st["max_abs"][k].get("max", 0) for k in states), default=math.nan)
            L.append(f"| {s} | {p} | " + " | ".join(
                f"{st['rmse'][k]['mean']:.4f} ± {st['rmse'][k]['std']:.4f} ({st['raw_rmse'][k]['mean']:.4f})"
                for k in states) + f" | {worst:.3f} | {f(st['nis_mean_over_dof'], 3, ci=False)} | "
                f"{f(st['nis_coverage95'], 3, ci=False)} |")
    # ---- stage 2
    L += ["", "## 3. Stage 2 (RLS): estimate vs the rig's true parameters", "",
          "Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % "
          "of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = "
          "UA_cold + K_back (only the sum is identifiable from the cold tank).", "",
          "| Scenario | Policy | " + " | ".join(THETA_KEYS) + " |", "|---|---|" + "---|" * len(THETA_KEYS)]
    for s in scen:
        for p in pols:
            g = _g(res, s, p)
            if not g:
                continue
            st = g["stage2"]
            cells = []
            for k in THETA_KEYS:
                e, c = st["final_err_pct"][k], st["conv_time_h"][k]
                conv = (f"{c['median']:.1f} h" if c.get("n") else "–") + (f" [{c['not_converged']}]" if c["not_converged"] else "")
                cells.append(f"{e['mean']:+.1f} ± {e['std']:.1f} %, {conv}")
            L.append(f"| {s} | {p} | " + " | ".join(cells) + " |")
    # ---- fidelity
    L += ["", "## 4. Model fidelity", "",
          "### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed", "",
          "RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).", ""]
    L += _fid_table(res, scen, pols, "model_open_loop")
    L += ["", "### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only", "",
          "RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).", ""]
    L += _fid_table(res, scen, ["mpc"], "plan_vs_actual")
    # ---- stage 3
    L += ["", "## 5. Stage 3: ambient forecast error per horizon", "",
          "Persistence (the shipped forecaster) = the last measured ambient, held over the horizon; target = the TRUE "
          "5-min mean ambient of each future step. No other forecaster exists on main (the GRU in gru.py forecasts "
          "states, has no trained checkpoint and is not wired in), so the skill score vs persistence is 0 by definition "
          "here. NOTE: PlantSim's ambient is a deterministic sinusoid (±0.6 K, 2 h period, rig_model.ambient); any "
          "forecaster scored on it must be read with that in mind.", "",
          "| Scenario | Var | " + " | ".join(HZ_LABEL[h] for h in HZ) + " |", "|---|---|" + "---|" * len(HZ)]
    for s in scen:
        g = _g(res, s, "mpc") or _g(res, s, pols[0])
        for v in ("Ta1", "Ta2"):
            L.append(f"| {s} | {v} | " + " | ".join(
                f"MAE {g['stage3']['persistence'][h][v]['mae'].get('mean', math.nan):.3f} / RMSE "
                f"{g['stage3']['persistence'][h][v]['rmse'].get('mean', math.nan):.3f}" for h in HZ) + " |")
    hg = {k: g["health"] for k, g in res["groups"].items() if g.get("health")}
    if hg:
        L += ["", "## 6. Descaling alert (opt-in health monitor): detection and false alarms", "",
              "A raise in a scenario without fouling is a false alarm. Delay = first raise minus the time the TRUE "
              "UA_drive drop reached 15 % (the alert threshold).", "",
              "| Scenario | Policy | Runs with a raise / runs | Raises per 24 h | First raise h | True drop at raise % "
              "| Delay after 15 % h |", "|---|---|---|---|---|---|---|"]
        for k, h in hg.items():
            s, p = k.split("|")
            L.append(f"| {s} | {p} | {h['runs_with_raise']} / {h['runs']} | {24 * h['raises'] / h['hours']:.2f} | "
                     f"{f(h['first_raise_h'], 1, ci=False)} | {f(h['true_drop_at_first_raise_pct'], 1, ci=False)} | "
                     f"{f(h['delay_after_15pct_h'], 1, ci=False)} |")
    L += ["", "## Files", "", "- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed "
          "values), provenance, scenario definitions, commands, seeds and start times.",
          "- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, "
          "the 5-min ambient series for offline forecaster scoring).", "- `meta.json`: the invocations (command, start, wall time).", ""]
    return "\n".join(L)


def _fid_table(res: dict, scen: list, pols: list, key: str) -> list[str]:
    L = ["| Scenario | Policy | Var | " + " | ".join(HZ_LABEL[h] for h in HZ) + " |", "|---|---|---|" + "---|" * len(HZ)]
    for s in scen:
        for p in pols:
            g = _g(res, s, p)
            if not g or not g.get(key):
                continue
            for v in ("T_top", "T_cold", "T_drive"):
                cells = []
                for h in HZ:
                    a = g[key][h][v]
                    cells.append(f"{a['rmse'].get('mean', math.nan):.3f} ({a['bias'].get('mean', math.nan):+.3f})"
                                 if a["rmse"].get("n") else "–")
                L.append(f"| {s} | {p} | {v} | " + " | ".join(cells) + " |")
    return L
