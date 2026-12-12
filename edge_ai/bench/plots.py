"""Slide-ready PNGs + CSVs comparing two bench directories (before / after). SIMULATED data only.

    python edge_ai/bench/plots.py --before edge_ai/results/2026-12-11_baseline \
        --after <bench dir> --forecast <forecast_offline_baseline.json> --out <dir>

(a) energy per seed: fixed plan, MPC before, MPC after (baseline scenario)
(b) Stage 1 RMSE per state: raw sensor, KF before, KF after (MPC, baseline scenario)
(c) Stage 2 error vs time: median and range over seeds, before vs after
(d) Stage 3 forecast error vs horizon (offline, simulated ambient = upper bound)
(e) model fidelity: open-loop error and plan-vs-actual per horizon, before vs after
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

# reference palette (categorical slots 1-3, fixed order) and text / grid inks
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e3e3e3"
HZ = ["5min", "15min", "30min", "60min", "120min", "180min"]
HZ_LABEL = ["5 min", "15 min", "30 min", "1 h", "2 h", "3 h"]


def style():
    plt.rcParams.update({"font.size": 12, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 14, "axes.titleweight": "bold",
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
                         "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
                         "legend.labelcolor": INK, "figure.dpi": 100, "savefig.dpi": 200, "lines.linewidth": 2})


def runs(d: Path, scenario: str, policy: str) -> dict[int, dict]:
    return {r["seed"]: r for r in (json.loads(p.read_text(encoding="utf-8"))
                                   for p in sorted((d / "runs").glob(f"{scenario}__{policy}__s*.json")))}


def foot(fig, text: str):
    fig.text(0.01, 0.01, text, color=INK2, fontsize=9, ha="left", va="bottom")


def write_csv(path: Path, header: list[str], rows: list[list]):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def fig_a(before: Path, after: Path, out: Path, note: str):
    fx, mb, ma = runs(before, "baseline", "fixed"), runs(before, "baseline", "mpc"), runs(after, "baseline", "mpc")
    seeds = sorted(set(fx) & set(mb) & set(ma))
    E = lambda rs: np.array([rs[s]["control"]["energy_Wh"]["total"] for s in seeds])  # noqa: E731
    ef, eb, ea = E(fx), E(mb), E(ma)
    write_csv(out / "a_energy_per_seed.csv", ["seed", "fixed_Wh", "mpc_before_Wh", "mpc_after_Wh"],
              [[s, round(a, 1), round(b, 1), round(c, 1)] for s, a, b, c in zip(seeds, ef, eb, ea)])
    fig, ax = plt.subplots(figsize=(10, 5.6))
    x = np.arange(len(seeds))
    w = 0.26
    for k, (v, c, lab) in enumerate(((ef, C1, f"Fixed plan ({np.mean(ef):.0f} Wh)"),
                                     (eb, C2, f"MPC, 5 Dec pitch ({np.mean(eb):.0f} Wh)"),
                                     (ea, C3, f"MPC, upgrade ({np.mean(ea):.0f} Wh)"))):
        ax.bar(x + (k - 1) * w, v, w - 0.03, color=c, label=lab)
    ax.set_xticks(x, [f"seed {s}" for s in seeds])
    ax.set_ylabel("Electricity over 24 h (Wh)")
    ax.set_ylim(0, max(ef) * 1.15)
    sv_b, sv_a = 100 * (eb / ef - 1), 100 * (ea / ef - 1)
    ax.set_title(f"Energy per seed: MPC {np.mean(sv_b):+.1f} % (pitch) and {np.mean(sv_a):+.1f} % (upgrade) vs the fixed plan")
    ax.legend(loc="upper center", ncol=3, bbox_to_anchor=(0.5, -0.08))
    foot(fig, note)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "a_energy_per_seed.png")
    plt.close(fig)


def fig_b(before: Path, after: Path, out: Path, note: str):
    mb, ma = runs(before, "baseline", "mpc"), runs(after, "baseline", "mpc")
    states = list(next(iter(mb.values()))["stage1"]["states"])
    m = lambda rs, key: np.array([[r["stage1"][key][s]["rmse"] for s in states] for r in rs.values()])  # noqa: E731
    raw, kb, ka = m(mb, "raw_measurement").mean(0), m(mb, "states").mean(0), m(ma, "states").mean(0)
    write_csv(out / "b_kf_rmse.csv", ["state", "raw_sensor_K", "kf_before_K", "kf_after_K"],
              [[s, round(a, 5), round(b, 5), round(c, 5)] for s, a, b, c in zip(states, raw, kb, ka)])
    fig, ax = plt.subplots(figsize=(10, 5.6))
    x = np.arange(len(states))
    w = 0.26
    for k, (v, c, lab) in enumerate(((raw, C1, "Raw sensor (5 s window mean)"), (kb, C2, "Kalman filter, 5 Dec"),
                                     (ka, C3, "Kalman filter, upgrade"))):
        ax.bar(x + (k - 1) * w, 1000 * v, w - 0.03, color=c, label=lab)
    for i in range(len(states)):
        ax.text(x[i] + w, 1000 * ka[i] + 0.3, f"{1000 * ka[i]:.1f}", ha="center", color=INK, fontsize=10)
    ax.set_xticks(x, states)
    ax.set_ylabel("RMSE vs true temperature (mK)")
    ax.set_title(f"Stage 1 state estimate: mean RMSE {1000 * kb.mean():.1f} mK -> {1000 * ka.mean():.1f} mK")
    ax.legend(loc="upper center", ncol=3, bbox_to_anchor=(0.5, -0.08))
    foot(fig, note)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out / "b_kf_rmse.png")
    plt.close(fig)


def fig_c(before: Path, after: Path, out: Path, note: str, scenario: str = "priors_x1.3"):
    keys = ("UA_drive", "eta0", "UA_cold_eff")
    mb, ma = runs(before, scenario, "mpc"), runs(after, scenario, "mpc")
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.8), sharex=True)
    rows = []
    for ax, k in zip(axes, keys):
        for rs, c, lab in ((mb, C2, "5 Dec"), (ma, C3, "upgrade")):
            t = np.asarray(next(iter(rs.values()))["stage2"]["traj"]["t_h"])
            E = np.array([100 * (np.asarray(r["stage2"]["traj"]["est"][k]) / np.asarray(r["stage2"]["traj"]["true"][k]) - 1)
                          for r in rs.values()])
            med, lo, hi = np.median(E, 0), E.min(0), E.max(0)
            ax.fill_between(t, lo, hi, color=c, alpha=0.18, linewidth=0)
            ax.plot(t, med, color=c, label=lab)
            rows += [[k, lab, round(tt, 3), round(a, 3), round(b, 3), round(cc, 3)] for tt, a, b, cc in zip(t, med, lo, hi)]
        ax.axhline(0, color=INK2, linewidth=1)
        ax.axhspan(-5, 5, color=GRID, alpha=0.5, linewidth=0)
        ax.set_title(k)
        ax.set_xlabel("hours")
    axes[0].set_ylabel("estimate error vs truth (%)")
    axes[0].legend(loc="upper right")
    fig.suptitle(f"Stage 2 parameter error over 24 h, priors x1.3 (median, range over seeds; grey band = ±5 %)",
                 color=INK, fontweight="bold")
    write_csv(out / "c_rls_error_vs_time.csv", ["param", "version", "t_h", "median_err_pct", "min_err_pct",
                                                 "max_err_pct"], rows)
    foot(fig, note)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(out / "c_rls_error_vs_time.png")
    plt.close(fig)


def fig_d(forecast_json: Path, out: Path, note: str):
    F = json.loads(forecast_json.read_text(encoding="utf-8"))
    meth = [("persistence", C1, "Persistence (shipped)"), ("seasonal_naive", C2, "Seasonal naive"),
            ("seasonal_damped", C3, "Seasonal damped")]
    fig, ax = plt.subplots(figsize=(10, 5.6))
    x = np.arange(len(HZ))
    rows = []
    for m, c, lab in meth:
        y = [F["methods"][m][h]["rmse"] for h in HZ]
        ax.plot(x, y, color=c, marker="o", markersize=8, label=lab,
                linestyle="--" if m == "seasonal_damped" else "-")
        rows += [[m, h, round(v, 5), round(F["methods"][m][h]["skill_vs_persistence"], 4)] for h, v in zip(HZ, y)]
    ax.set_yscale("log")
    ax.set_xticks(x, HZ_LABEL)
    ax.set_xlabel("forecast horizon")
    ax.set_ylabel("ambient RMSE (K, log scale)")
    ax.set_title("Stage 3: ambient forecast error vs horizon (simulated ambient: an upper bound)")
    ax.legend(loc="center left")
    write_csv(out / "d_forecast_vs_horizon.csv", ["method", "horizon", "rmse_K", "skill_vs_persistence"], rows)
    foot(fig, note + "\nPlantSim's room is a 2 h sinusoid, so persistence is exact at 2 h. A real room needs a 1-day period.")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "d_forecast_vs_horizon.png")
    plt.close(fig)


def fig_e(before: Path, after: Path, out: Path, note: str):
    mb, ma = runs(before, "baseline", "mpc"), runs(after, "baseline", "mpc")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    x = np.arange(len(HZ))
    rows = []
    for ax, key, title in ((axes[0], "model_open_loop", "Open loop: model fed the true inputs"),
                           (axes[1], "plan_vs_actual", "Closed loop: plan vs what the plant did")):
        for rs, c, lab in ((mb, C2, "5 Dec"), (ma, C3, "upgrade")):
            y = [np.mean([r[key][h]["T_top"]["rmse"] for r in rs.values()]) for h in HZ]
            ax.plot(x, y, color=c, marker="o", markersize=8, label=lab)
            rows += [[key, lab, h, round(v, 4)] for h, v in zip(HZ, y)]
        if key == "plan_vs_actual" and ma and all(r.get("plan_vs_actual_online") for r in ma.values()):
            # the opt-in online metric (edge_ai.plan_tracking): the same plan, scored against the KF estimate
            y = [np.mean([r["plan_vs_actual_online"]["horizons"][h]["T_top"]["rmse"] for r in ma.values()]) for h in HZ]
            ax.plot(x, y, color=C3, marker="s", markersize=7, linestyle="--", label="upgrade, online (vs KF)")
            rows += [["plan_vs_actual_online", "upgrade", h, round(v, 4)] for h, v in zip(HZ, y)]
            ax.legend(loc="upper left")
        ax.set_xticks(x, HZ_LABEL)
        ax.set_title(title)
        ax.set_xlabel("horizon")
    axes[0].set_ylabel("T_top error, RMSE (K)")
    axes[0].legend(loc="upper left")
    fig.suptitle("Model fidelity: hot-tank top temperature error per horizon (MPC, 10 seeds)", color=INK,
                 fontweight="bold")
    write_csv(out / "e_fidelity_vs_horizon.csv", ["metric", "version", "horizon", "T_top_rmse_K"], rows)
    foot(fig, note)
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(out / "e_fidelity_vs_horizon.png")
    plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--forecast", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    style()
    note = "SIMULATED (PlantSim, design rig, 24 h, 10 seeds). Not rig or field data."
    fig_a(Path(a.before), Path(a.after), out, note)
    fig_b(Path(a.before), Path(a.after), out, note)
    fig_c(Path(a.before), Path(a.after), out, note)
    fig_d(Path(a.forecast), out, note)
    fig_e(Path(a.before), Path(a.after), out, note)
    print("\n".join(sorted(p.name for p in out.glob("*.png"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
