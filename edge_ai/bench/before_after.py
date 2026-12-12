"""Builds the before/after deliverable (summary.json, summary.md, CSVs). SIMULATED, like the runs.

Every number is read from the bench runs named on the command line. Nothing is typed in.

    python edge_ai/bench/before_after.py --out edge_ai/results/2026-12-11_upgrade

The defaults are the 12 Dec runs:
- before: the Phase A baseline (the 5 Dec planner, shipped planner.json);
- after: B5, the opt-in profile planner.upgrade.json;
- steps: B1 -> B1b -> B2 -> B3 -> B5, each compared with the one before;
- contract rig: the same profile on today's contract (prototype sizes).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

from bench.compare import compare  # noqa: E402

R = "edge_ai/results"
PB = f"{R}/2026-12-12_phaseB"
STEPS = [("B1", "drive_exchanger_correction", f"{PB}/b1_drive"), ("B1b", "lam_drive 0.95", f"{PB}/b1b_drive_lam"),
         ("B2", "lam_cold 0.9995", f"{PB}/b2_cold"), ("B3", "KF r_temp 1.8e-4, q_temp 1e-5", f"{PB}/b3_kf"),
         ("B5", "drive_floor_margin_K 0.3 -> 0 (+ observers)", f"{PB}/b5_margin")]
PARAMS = ("UA_hot", "UA_leg", "UA_drive", "eta0", "eta_slope", "UA_cold_eff")
HZ = ("5min", "15min", "30min", "60min", "120min", "180min")


def runs(d: str, policy: str) -> dict[tuple[str, int], dict]:
    out = {}
    for p in sorted(Path(d, "runs").glob(f"*__{policy}__s*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        out[(r["scenario"], int(r["seed"]))] = r
    return out


def st(v) -> dict:
    v = np.asarray(v, float)
    return {"mean": float(v.mean()), "std": float(v.std(ddof=1)) if v.size > 1 else 0.0, "min": float(v.min()),
            "max": float(v.max()), "n": int(v.size)}


def paired_pct(a: dict, b: dict, keys, f) -> dict:
    return st([100 * (f(b[k]) - f(a[k])) / f(a[k]) for k in keys])


def energy(r):
    return r["control"]["energy_Wh"]["total"]


def build(a) -> dict:
    B, A = runs(a.before, "mpc"), runs(a.after, "mpc")
    FX, TH = runs(a.before, "fixed"), runs(a.before, "thermostat")
    scen = sorted({k[0] for k in A} & {k[0] for k in B})
    out: dict = {"label": "SIMULATED (PlantSim, design rig = contract v4 with the design sizes, 24 h, seeds 1-10, random "
                          "5-min start slot of 2026-11-16). Not rig or field data. Cost uses the labelled placeholder tariff "
                          "and the flat reference; no sourced STEG tariff.",
                 "before": {"dir": a.before, "what": "the 5 Dec planner (shipped planner.json)",
                            "command": json.loads(Path(a.before, "meta.json").read_text(encoding="utf-8"))["command"]},
                 "after": {"dir": a.after, "what": "opt-in profile edge_ai/settings/planner.upgrade.json",
                           "command": json.loads(Path(a.after, "meta.json").read_text(encoding="utf-8"))["command"]},
                 "seeds_t0": json.loads(Path(a.before, "meta.json").read_text(encoding="utf-8"))["t0"],
                 "scenarios": {}}
    for sc in scen:
        ks = sorted(k for k in A if k[0] == sc and k in B)
        row = {"seeds": [k[1] for k in ks],
               "energy_Wh": {"mpc_before": st([energy(B[k]) for k in ks]), "mpc_after": st([energy(A[k]) for k in ks])},
               "after_vs_before_pct": paired_pct(B, A, ks, energy),
               "cost_placeholder_after_vs_before_pct": paired_pct(B, A, ks, lambda r: r["control"]["cost_placeholder"]),
               "cost_flat_after_vs_before_pct": paired_pct(B, A, ks, lambda r: r["control"]["cost_flat"]),
               "in_band_pct": {w: {s: float(np.mean([R_[k]["control"]["in_band_pct"][s] for k in ks]))
                                   for s in ("hot", "cold")} for w, R_ in (("before", B), ("after", A))},
               "T_top_max": {w: float(max(R_[k]["control"]["T_top_max"] for k in ks)) for w, R_ in (("before", B), ("after", A))},
               "peltier_cut_windows": {w: int(sum(R_[k]["control"]["interlock_windows"]["chiller_inhibit"] for k in ks))
                                       for w, R_ in (("before", B), ("after", A))},
               "Q_cold_emulated_after_vs_before_pct": paired_pct(B, A, ks, lambda r: r["control"]["Q_cold_emulated_Wh"])}
        if all(k in FX for k in ks):
            row["energy_Wh"]["fixed"] = st([energy(FX[k]) for k in ks])
            row["mpc_vs_fixed_pct"] = {"before": paired_pct(FX, B, ks, energy), "after": paired_pct(FX, A, ks, energy)}
        if all(k in TH for k in ks):
            row["energy_Wh"]["thermostat"] = st([energy(TH[k]) for k in ks])
            row["mpc_vs_thermostat_pct"] = {"before": paired_pct(TH, B, ks, energy), "after": paired_pct(TH, A, ks, energy)}
        est = {}
        for w, R_ in (("before", B), ("after", A)):
            s1 = [R_[k]["stage1"] for k in ks]
            est[w] = {"kf_rmse_mK": {s: 1e3 * float(np.mean([x["states"][s]["rmse"] for x in s1])) for s in s1[0]["states"]},
                      "raw_rmse_mK": {s: 1e3 * float(np.mean([x["raw_measurement"][s]["rmse"] for x in s1]))
                                      for s in s1[0]["raw_measurement"]} if "raw_measurement" in s1[0] else None,
                      "nis_over_dof": float(np.mean([x["nis"]["mean_over_dof"] for x in s1])),
                      "nis_coverage95": float(np.mean([x["nis"]["coverage95"] for x in s1])),
                      "rls_mae_last6h_pct": {p: float(np.mean([R_[k]["stage2"]["mean_abs_err_pct_last6h"][p] for k in ks]))
                                             for p in PARAMS},
                      "open_loop_rmse_K": {h: {v: float(np.mean([R_[k]["model_open_loop"][h][v]["rmse"] for k in ks]))
                                               for v in ("T_top", "T_cold")} for h in HZ},
                      "plan_vs_actual_rmse_K": {h: {v: float(np.mean([R_[k]["plan_vs_actual"][h][v]["rmse"] for k in ks]))
                                                    for v in ("T_top", "T_cold")} for h in HZ}}
        if all(A[k].get("plan_vs_actual_online") for k in ks):
            est["after"]["plan_vs_actual_online_rmse_K"] = {
                h: {v: float(np.mean([A[k]["plan_vs_actual_online"]["horizons"][h][v]["rmse"] for k in ks]))
                    for v in ("T_top", "T_cold")} for h in HZ}
        row["estimation"] = est
        h = [A[k].get("health") or {} for k in ks]
        if h and h[0].get("enabled"):
            row["health"] = {"runs_with_alert": sum(1 for x in h if x.get("n_raised")),
                             "first_raise_h": [x.get("first_raise_h") for x in h],
                             "true_drop_15pct_at_h": h[0].get("true_drop_15pct_at_h"),
                             "delay_after_15pct_h": [x.get("delay_after_15pct_h") for x in h]}
        out["scenarios"][sc] = row
    # the ladder: each step against the one before it
    ladder, prev = [], a.before
    for name, what, d in STEPS:
        if not Path(d, "runs").exists():
            continue
        c = compare(Path(prev), Path(d))
        ladder.append({"step": name, "change": what, "dir": d, "vs": prev,
                       "energy_pct": {sc: r["energy_pct"] for sc, r in c["scenarios"].items()}})
        prev = d
    out["steps"] = ladder
    # robustness: today's contract (prototype sizes)
    cb = {**runs(a.contract_before, "mpc"), **(runs(a.contract_before_extra, "mpc") if Path(a.contract_before_extra).exists() else {})}
    ca = runs(a.contract_after, "mpc") if Path(a.contract_after).exists() else {}
    cfx = runs(a.contract_before, "fixed")
    rob = {}
    for sc in sorted({k[0] for k in ca}):
        ks = sorted(k for k in ca if k[0] == sc and k in cb)
        if not ks:
            continue
        rob[sc] = {"n": len(ks), "after_vs_before_pct": paired_pct(cb, ca, ks, energy),
                   "in_band_pct": {w: {s: float(np.mean([R_[k]["control"]["in_band_pct"][s] for k in ks]))
                                       for s in ("hot", "cold")} for w, R_ in (("before", cb), ("after", ca))},
                   "peltier_cut_windows": {w: int(sum(R_[k]["control"]["interlock_windows"]["chiller_inhibit"] for k in ks))
                                           for w, R_ in (("before", cb), ("after", ca))},
                   "T_top_max": {w: float(max(R_[k]["control"]["T_top_max"] for k in ks)) for w, R_ in (("before", cb), ("after", ca))}}
        if all(k in cfx for k in ks):
            rob[sc]["mpc_vs_fixed_pct"] = {"before": paired_pct(cfx, cb, ks, energy), "after": paired_pct(cfx, ca, ks, energy)}
    out["contract_rig"] = {"dirs": [a.contract_before, a.contract_before_extra, a.contract_after], "scenarios": rob}
    # Stage 3 offline (persistence vs seasonal), baseline scenario
    fj = Path(a.forecast)
    if fj.exists():
        F = json.loads(fj.read_text(encoding="utf-8"))
        out["stage3_offline"] = {"source": str(fj.as_posix()), "label": F.get("label"),
                                 "rmse_K": {m: {h: F["methods"][m][h]["rmse"] for h in HZ} for m in F["methods"]}}
    return out


def f1(x, fmt="+.2f"):
    return format(x, fmt)


def _rng(v: list) -> str:
    lo, hi = min(v), max(v)
    return f"{lo:.1f}" if abs(hi - lo) < 0.05 else f"{lo:.1f}–{hi:.1f}"


def render(S: dict) -> str:
    sc = S["scenarios"]
    b = sc["baseline"]
    L = ["# Since the 5 Dec pitch: before / after (SIMULATED)", "", f"_{S['label']}_", "",
         f"- Before: {S['before']['what']}. `{S['before']['command']}`",
         f"- After: {S['after']['what']}. `{S['after']['command']}`",
         "- Seeds 1–10; the start time of each seed is in `summary.json` (`seeds_t0`). Paired = same seed, same start, "
         "same noise.", "",
         "## Headline (baseline scenario, 10 seeds)", "",
         "| | Fixed plan | Thermostat (no AI) | MPC, 5 Dec | MPC, upgrade |", "|---|---|---|---|---|",
         f"| Electricity, mean Wh (min–max) | {b['energy_Wh']['fixed']['mean']:.0f} | {b['energy_Wh']['thermostat']['mean']:.0f} "
         f"| {b['energy_Wh']['mpc_before']['mean']:.0f} ({b['energy_Wh']['mpc_before']['min']:.0f}–{b['energy_Wh']['mpc_before']['max']:.0f}) "
         f"| {b['energy_Wh']['mpc_after']['mean']:.0f} ({b['energy_Wh']['mpc_after']['min']:.0f}–{b['energy_Wh']['mpc_after']['max']:.0f}) |",
         f"| MPC vs fixed plan, paired | – | – | {b['mpc_vs_fixed_pct']['before']['mean']:+.1f} % | {b['mpc_vs_fixed_pct']['after']['mean']:+.1f} % |",
         f"| MPC vs thermostat, paired | – | – | {b['mpc_vs_thermostat_pct']['before']['mean']:+.1f} % | {b['mpc_vs_thermostat_pct']['after']['mean']:+.1f} % |",
         f"| Upgrade vs 5 Dec, paired (min, max) | | | | {b['after_vs_before_pct']['mean']:+.2f} % ({b['after_vs_before_pct']['min']:+.2f}, {b['after_vs_before_pct']['max']:+.2f}) |",
         f"| Cost, placeholder / flat tariff, vs 5 Dec | | | | {b['cost_placeholder_after_vs_before_pct']['mean']:+.2f} % / {b['cost_flat_after_vs_before_pct']['mean']:+.2f} % |",
         f"| Time in band hot / cold | | | {b['in_band_pct']['before']['hot']:.1f} / {b['in_band_pct']['before']['cold']:.1f} % | {b['in_band_pct']['after']['hot']:.1f} / {b['in_band_pct']['after']['cold']:.1f} % |",
         f"| Peltier cut by the STM32 (5 s windows, all seeds) | | | {b['peltier_cut_windows']['before']} | {b['peltier_cut_windows']['after']} |",
         f"| KF RMSE, mean of 5 states | | | {np.mean(list(b['estimation']['before']['kf_rmse_mK'].values())):.1f} mK | {np.mean(list(b['estimation']['after']['kf_rmse_mK'].values())):.1f} mK |",
         f"| KF NIS/dof (1 = consistent) / chi² coverage (95 % expected) | | | {b['estimation']['before']['nis_over_dof']:.2f} / {100*b['estimation']['before']['nis_coverage95']:.0f} % | {b['estimation']['after']['nis_over_dof']:.2f} / {100*b['estimation']['after']['nis_coverage95']:.0f} % |",
         f"| UA_drive error, last 6 h | | | {b['estimation']['before']['rls_mae_last6h_pct']['UA_drive']:.2f} % | {b['estimation']['after']['rls_mae_last6h_pct']['UA_drive']:.2f} % |",
         f"| Cold RLS error, last 6 h (eta0 / eta_slope / UA_cold_eff) | | | " + " / ".join(f"{b['estimation']['before']['rls_mae_last6h_pct'][p]:.1f}" for p in ('eta0', 'eta_slope', 'UA_cold_eff')) + " % | "
         + " / ".join(f"{b['estimation']['after']['rls_mae_last6h_pct'][p]:.1f}" for p in ('eta0', 'eta_slope', 'UA_cold_eff')) + " % |",
         f"| Model T_top error, open loop at 1 h / 3 h | | | {b['estimation']['before']['open_loop_rmse_K']['60min']['T_top']:.3f} / {b['estimation']['before']['open_loop_rmse_K']['180min']['T_top']:.3f} K | {b['estimation']['after']['open_loop_rmse_K']['60min']['T_top']:.3f} / {b['estimation']['after']['open_loop_rmse_K']['180min']['T_top']:.3f} K |",
         f"| Plan vs actual T_top at 1 h / 3 h | | | {b['estimation']['before']['plan_vs_actual_rmse_K']['60min']['T_top']:.3f} / {b['estimation']['before']['plan_vs_actual_rmse_K']['180min']['T_top']:.3f} K | {b['estimation']['after']['plan_vs_actual_rmse_K']['60min']['T_top']:.3f} / {b['estimation']['after']['plan_vs_actual_rmse_K']['180min']['T_top']:.3f} K |",
         "", "## Every scenario (10 seeds each): upgrade vs 5 Dec, paired", "",
         "| Scenario | Energy, mean (min, max) | MPC vs fixed, 5 Dec → upgrade | In band hot / cold, after | Peltier cuts before / after | Emulated Q_cold |",
         "|---|---|---|---|---|---|"]
    for name, r in sc.items():
        e = r["after_vs_before_pct"]
        mf = r.get("mpc_vs_fixed_pct")
        L.append(f"| {name} | {e['mean']:+.2f} % ({e['min']:+.2f}, {e['max']:+.2f}) | "
                 + (f"{mf['before']['mean']:+.1f} → {mf['after']['mean']:+.1f} %" if mf else "–")
                 + f" | {r['in_band_pct']['after']['hot']:.1f} / {r['in_band_pct']['after']['cold']:.1f} % | "
                 f"{r['peltier_cut_windows']['before']} / {r['peltier_cut_windows']['after']} | {r['Q_cold_emulated_after_vs_before_pct']['mean']:+.2f} % |")
    L += ["", "## The ladder: one change at a time (energy vs the previous step, mean over 10 seeds)", "",
          "| Step | Change (opt-in) | " + " | ".join(sc) + " |", "|---|---|" + "---|" * len(sc)]
    for s in S["steps"]:
        L.append(f"| {s['step']} | {s['change']} | " + " | ".join(f"{s['energy_pct'][n]['mean']:+.2f} %" if n in s['energy_pct'] else "–" for n in sc) + " |")
    rob = S["contract_rig"]["scenarios"]
    if rob:
        L += ["", "## Robustness: the same profile on today's contract (prototype sizes: 17 W Peltier, 1 L / 0.33 L tanks)", "",
              "| Scenario | n | Energy vs shipped, paired (min, max) | In band hot / cold, before → after | Peltier cuts before / after | highest T_top over seeds, before / after |",
              "|---|---|---|---|---|---|"]
        for name, r in rob.items():
            e = r["after_vs_before_pct"]
            L.append(f"| {name} | {r['n']} | {e['mean']:+.2f} % ({e['min']:+.2f}, {e['max']:+.2f}) | "
                     f"{r['in_band_pct']['before']['hot']:.1f} / {r['in_band_pct']['before']['cold']:.1f} → {r['in_band_pct']['after']['hot']:.1f} / {r['in_band_pct']['after']['cold']:.1f} % | "
                     f"{r['peltier_cut_windows']['before']} / {r['peltier_cut_windows']['after']} | {r['T_top_max']['before']:.2f} / {r['T_top_max']['after']:.2f} °C |")
    fo = sc.get("fouling_UAdrive_-30pct", {}).get("health")
    if fo:
        fa = sum(r.get("health", {}).get("runs_with_alert", 0) for n, r in sc.items() if n != "fouling_UAdrive_-30pct")
        nn = sum(len(r["seeds"]) for n, r in sc.items() if n != "fouling_UAdrive_-30pct")
        L += ["", "## Health monitor (opt-in observer)", "",
              f"- Fouling (UA_drive −30 % over 24 h): alert on {fo['runs_with_alert']}/{len(fo['first_raise_h'])} runs, first at "
              f"{min(x for x in fo['first_raise_h'] if x is not None):.1f} h; the true drop crossed 15 % at {fo['true_drop_15pct_at_h']:.1f} h "
              f"(delay {_rng([x for x in fo['delay_after_15pct_h'] if x is not None])} h).",
              f"- False alarms: {fa} in {nn} runs without fouling ({24 * nn} simulated hours)."]
    s3 = S.get("stage3_offline")
    if s3:
        L += ["", "## Stage 3 ambient forecast, offline (baseline scenario)", "", f"_{s3['label']}_", "",
              "| Method | " + " | ".join(HZ) + " |", "|---|" + "---|" * len(HZ)]
        for m, v in s3["rmse_K"].items():
            L.append(f"| {m} | " + " | ".join(f"{v[h]:.3f}" for h in HZ) + " |")
    L += ["", "Figures (a)–(e) and their CSVs are in `figures/` (`edge_ai/bench/plots.py`)."]
    return "\n".join(L) + "\n"


def write_csvs(S: dict, out: Path) -> None:
    with (out / "energy_per_scenario.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "mpc_before_Wh", "mpc_after_Wh", "after_vs_before_pct_mean", "pct_min", "pct_max",
                    "fixed_Wh", "thermostat_Wh"])
        for n, r in S["scenarios"].items():
            e = r["energy_Wh"]
            w.writerow([n, round(e["mpc_before"]["mean"], 1), round(e["mpc_after"]["mean"], 1),
                        round(r["after_vs_before_pct"]["mean"], 3), round(r["after_vs_before_pct"]["min"], 3),
                        round(r["after_vs_before_pct"]["max"], 3), round(e.get("fixed", {}).get("mean", np.nan), 1),
                        round(e.get("thermostat", {}).get("mean", np.nan), 1)])
    with (out / "steps.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["step", "change", "scenario", "energy_pct_vs_previous_mean", "min", "max"])
        for s in S["steps"]:
            for n, e in s["energy_pct"].items():
                w.writerow([s["step"], s["change"], n, round(e["mean"], 3), round(e["min"], 3), round(e["max"], 3)])
    with (out / "estimation.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "version", "kf_rmse_mean_mK", "nis_over_dof", "nis_coverage95"]
                   + [f"rls_mae6h_pct_{p}" for p in PARAMS] + ["open_loop_T_top_1h_K", "plan_vs_actual_T_top_1h_K"])
        for n, r in S["scenarios"].items():
            for v in ("before", "after"):
                e = r["estimation"][v]
                w.writerow([n, v, round(float(np.mean(list(e["kf_rmse_mK"].values()))), 3), round(e["nis_over_dof"], 4),
                            round(e["nis_coverage95"], 4)] + [round(e["rls_mae_last6h_pct"][p], 3) for p in PARAMS]
                           + [round(e["open_loop_rmse_K"]["60min"]["T_top"], 4), round(e["plan_vs_actual_rmse_K"]["60min"]["T_top"], 4)])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default=f"{R}/2026-12-11_baseline")
    ap.add_argument("--after", default=f"{PB}/b5_margin")
    ap.add_argument("--contract-before", default=f"{R}/2026-12-11_baseline/contract_rig")
    ap.add_argument("--contract-before-extra", default=f"{PB}/contract_rig_shipped")
    ap.add_argument("--contract-after", default=f"{PB}/b5_contract_rig")
    ap.add_argument("--forecast", default=f"{PB}/forecast_offline_baseline.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    warnings.simplefilter("ignore", RuntimeWarning)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    S = build(a)
    (out / "summary.json").write_text(json.dumps(S, indent=1), encoding="utf-8")
    (out / "summary.md").write_text(render(S), encoding="utf-8")
    write_csvs(S, out)
    print((out / "summary.md").as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main())
