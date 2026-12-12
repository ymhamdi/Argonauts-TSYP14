"""Screen estimator settings offline (bench only, SIMULATED): record closed-loop MPC episodes once,
then replay their signed windows through candidate estimator settings.

    python edge_ai/bench/screen.py record --out <dir> [--seeds 1,2,3] [--scenarios ...]
    python edge_ai/bench/screen.py eval --out <dir> --candidates <json file or inline JSON list>
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))

import numpy as np  # noqa: E402


def _setup(contract: str):
    os.environ["SITE_JSON"] = contract
    from edge_ai.harness import _import_plantsim
    from edge_ai.rig import RigSpec
    _import_plantsim()
    return RigSpec.from_contract(contract)


def record_one(j: dict) -> str:
    spec = _setup(j["contract"])
    from argosec.siteconfig import load_site, machine_index
    from edge_ai.rig import CONFIG_DIR, load_json
    from edge_ai.tariff import Tariff

    from bench.episode import SCENARIOS, run_episode
    cfg = dict(load_json(CONFIG_DIR / "planner.json"))
    cfg.update(j["cfg_over"])
    ep = run_episode(policy="mpc", scenario=SCENARIOS[j["scenario"]], seed=j["seed"], t0=j["t0"], hours=j["hours"],
                     spec=spec, plant_index=machine_index(load_site(j["contract"])), cfg=cfg,
                     tariff=Tariff.load(CONFIG_DIR / "tariff.placeholder.json"),
                     flat=Tariff.load(CONFIG_DIR / "tariff.flat.json"), record=True)
    with open(j["path"], "wb") as f:
        pickle.dump(ep, f, protocol=pickle.HIGHEST_PROTOCOL)
    return j["path"]


def _brief(r: dict) -> dict:
    s1, s2, ol = r["stage1"], r["stage2"], r["model_open_loop"]
    return {"kf_rmse": {k: v["rmse"] for k, v in s1["states"].items()},
            "kf_max": max(v["max_abs"] for v in s1["states"].values()),
            "nis_dof": s1["nis"].get("mean_over_dof"), "nis_cov": s1["nis"].get("coverage95"),
            "rls_final_err": s2["final_err_pct"], "rls_mae6h": s2["mean_abs_err_pct_last6h"], "rls_conv": s2["conv_time_h"],
            "ol": {h: {v: ol[h][v]["rmse"] for v in ("T_top", "T_cold", "T_drive")} for h in ol},
            "ol_bias": {h: {v: ol[h][v]["bias"] for v in ("T_top", "T_cold", "T_drive")} for h in ol}}


def eval_one(j: dict) -> dict:
    spec = _setup(j["contract"])
    from bench.replay import replay
    with open(j["path"], "rb") as f:
        ep = pickle.load(f)
    r = replay(ep, spec, j["est_kw"])
    out = {"episode": Path(j["path"]).stem, "scenario": ep["scenario"], "seed": ep["seed"], "cand": j["cand"],
           "est_kw": j["est_kw"], **_brief(r)}
    if not j["est_kw"]:   # sanity: the recorded settings reproduce the recorded estimates
        out["replay_identical"] = bool(np.array_equal(r["xhat"], ep["windows"]["xhat"])
                                       and np.array_equal(r["theta"], ep["windows"]["theta"]))
    return out


def main(argv=None) -> int:
    from bench.run import prepare_contract, t0_of
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("record", "eval"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--scenarios", default="baseline,noise_x2,fouling_UAdrive_-30pct,priors_x0.7,priors_x1.3")
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--cfg", default=None)
    ap.add_argument("--candidates", default=None, help="JSON list of {name: est_kw} or a file")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    out = Path(a.out)
    (out / "rec").mkdir(parents=True, exist_ok=True)
    contract = str(prepare_contract("design-v4", out))
    if a.mode == "record":
        jobs = [{"scenario": sc, "seed": int(s), "t0": t0_of(int(s), "random"), "hours": a.hours, "contract": contract,
                 "cfg_over": json.loads(a.cfg) if a.cfg else {}, "path": str(out / "rec" / f"{sc}__mpc__s{s}.pkl")}
                for sc in a.scenarios.split(",") for s in a.seeds.split(",")]
        jobs = [j for j in jobs if not Path(j["path"]).exists()]
        t = time.perf_counter()
        with ProcessPoolExecutor(a.workers) as ex:
            for f in as_completed([ex.submit(record_one, j) for j in jobs]):
                print(f"recorded {f.result()} ({time.perf_counter() - t:.0f} s)", flush=True)
        return 0
    cands = json.loads(Path(a.candidates).read_text() if Path(a.candidates).exists() else a.candidates)
    eps = sorted((out / "rec").glob("*.pkl"))
    jobs = [{"path": str(p), "contract": contract, "cand": name, "est_kw": kw} for p in eps for name, kw in cands.items()]
    res = []
    t = time.perf_counter()
    with ProcessPoolExecutor(a.workers) as ex:
        for k, f in enumerate(as_completed([ex.submit(eval_one, j) for j in jobs]), 1):
            res.append(f.result())
            if k % 20 == 0:
                print(f"{k}/{len(jobs)} ({time.perf_counter() - t:.0f} s)", flush=True)
    dst = out / f"screen_{time.strftime('%Y%m%dT%H%M%S')}.json"
    dst.write_text(json.dumps({"candidates": cands, "results": res}, indent=1), encoding="utf-8")
    print(dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
