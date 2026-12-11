"""edge_ai bench: every planner metric over N seeds x scenarios x policies, in one command.

    .venv/Scripts/python.exe edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline

ALL RESULTS ARE SIMULATED (the stack's PlantSim, security/tools/sim_nodes.py, unmodified).

Seed s sets PlantSim's sensor-noise stream and (``--start random``, the default) the start time:
t0 = 2026-11-16 00:00 UTC + 300 s x randrange(288) drawn from random.Random(10000 + s), i.e.
a random 5-min slot of the day (placeholder-tariff and ambient phase). ``--start fixed`` = 00:00.
Physics, ambient and the warm start are otherwise deterministic in PlantSim.

``--rig design-v4`` (default) runs on a copy of contract/site.example.json with the design
sizes put back (300 W heater, 60 W Peltier, 2 L / 1 L tanks: edge_ai/tests/conftest.py
DESIGN_V4), the rig the 16 Nov -21 % was measured on. ``--rig contract`` uses
contract/site.example.json as it is (prototype sizes since 18 Nov; the harness's default).
The contract files themselves are never written: the copy goes into --out with its sha256.

Per-run JSONs go to <out>/runs/ (re-running skips the ones that exist: --force to redo);
the report (summary.md / summary.json) is rebuilt from them at the end (--report-only).
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import os
import random
import shlex
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# one BLAS thread per episode: the estimator's matrices are 5x5, and OpenBLAS's per-thread buffers
# (about 3.9 GB of commit per process at 20 threads) exhaust the commit limit with 6+ workers,
# after which new Python processes die silently at `import scipy.optimize` (observed 2026-12-12)
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:      # edge_ai/ (outer): makes `bench` importable, here and in workers
    sys.path.insert(0, str(HERE.parent))

from edge_ai.rig import CONFIG_DIR, REPO_ROOT, load_json  # noqa: E402

BASE_T0 = calendar.timegm((2026, 11, 16, 0, 0, 0))
# the design sizes of contract v4 (before the 18 Nov prototype resize); MUST equal
# edge_ai/tests/conftest.py DESIGN_V4 (tests/test_bench.py checks it)
DESIGN_V4 = {("chiller_1", "P_nominal"): 60, ("twin_chiller_1", "P_nominal"): 60,
             ("tank_hot_1", "volume_m3"): 0.002, ("twin_tank_hot_1", "volume_m3"): 0.002,
             ("tank_cold_1", "volume_m3"): 0.001, ("twin_tank_cold_1", "volume_m3"): 0.001}
CONTRACT = REPO_ROOT / "contract" / "site.example.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare_contract(rig: str, out: Path) -> Path:
    if rig == "contract":
        return CONTRACT
    if rig != "design-v4":
        raise ValueError(f"--rig {rig!r}: design-v4 or contract")
    dep = json.loads(CONTRACT.read_text(encoding="utf-8"))
    hit = set()
    for site in dep["sites"]:
        for m in site["machines"]:
            for (mid, name), v in DESIGN_V4.items():
                if m["id"] == mid:
                    m["params"][name]["value"] = v
                    hit.add((mid, name))
    if hit != set(DESIGN_V4):
        raise RuntimeError(f"design-v4: contract has no {sorted(set(DESIGN_V4) - hit)}")
    dst = out / "contract.design-v4.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(dep, indent=2), encoding="utf-8")
    return dst


def _rel(path: Path, out: Path) -> str:
    """A path for the records without the machine's directories (no user names in results)."""
    path = Path(path).resolve()
    for base, pre in ((REPO_ROOT.resolve(), ""), (Path(out).resolve(), "<out>/")):
        if path.is_relative_to(base):
            return pre + path.relative_to(base).as_posix()
    return path.name


def t0_of(seed: int, start: str) -> int:
    if start == "fixed":
        return BASE_T0
    return BASE_T0 + 300 * random.Random(10_000 + seed).randrange(288)


def run_name(scenario: str, policy: str, seed: int) -> str:
    return f"{scenario}__{policy}__s{seed}"


def job(j: dict) -> dict:
    """One episode in a worker process; writes <out>/runs/<name>.json."""
    os.environ["SITE_JSON"] = j["contract"]
    from edge_ai.harness import _import_plantsim
    from edge_ai.rig import RigSpec
    from edge_ai.tariff import Tariff
    _import_plantsim()                                         # security/ on sys.path
    from argosec.siteconfig import load_site, machine_index    # noqa: E402

    from bench.episode import SCENARIOS, run_episode
    from bench.metrics import summarize
    spec = RigSpec.from_contract(j["contract"])
    index = machine_index(load_site(j["contract"]))
    cfg = dict(load_json(CONFIG_DIR / "planner.json"))
    cfg.update(j["cfg_over"])
    tariff, flat = Tariff.load(CONFIG_DIR / "tariff.placeholder.json"), Tariff.load(CONFIG_DIR / "tariff.flat.json")
    ep = run_episode(policy=j["policy"], scenario=SCENARIOS[j["scenario"]], seed=j["seed"], t0=j["t0"],
                     hours=j["hours"], spec=spec, plant_index=index, cfg=cfg, tariff=tariff, flat=flat)
    s = summarize(ep, spec)
    s["cfg_over"] = j["cfg_over"]
    dst = Path(j["path"])
    tmp = dst.with_suffix(".tmp")
    tmp.write_text(json.dumps(s), encoding="utf-8")
    tmp.replace(dst)
    return {"name": dst.stem, "wall_s": s["wall_s"],
            "E": s["control"]["energy_Wh"]["total"]}


def main(argv=None) -> int:
    from bench.episode import SCENARIOS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", type=int, default=10, help="seeds 1..N (default 10)")
    ap.add_argument("--seed-list", default=None, help="comma-separated seeds (overrides --seeds)")
    ap.add_argument("--scenarios", default=",".join(SCENARIOS))
    ap.add_argument("--policies", default="mpc,fixed,thermostat")
    ap.add_argument("--hours", type=float, default=24.0)
    ap.add_argument("--rig", default="design-v4", choices=("design-v4", "contract"))
    ap.add_argument("--start", default="random", choices=("random", "fixed"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--cfg", default=None, help="JSON object of planner.json overrides (opt-in changes)")
    ap.add_argument("--label", default="", help="free text for the report header")
    ap.add_argument("--force", action="store_true", help="re-run episodes whose JSON exists")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    (out / "runs").mkdir(parents=True, exist_ok=True)
    seeds = [int(s) for s in a.seed_list.split(",")] if a.seed_list else list(range(1, a.seeds + 1))
    scenarios = [s for s in a.scenarios.split(",") if s]
    policies = [p for p in a.policies.split(",") if p]
    unknown = [s for s in scenarios if s not in SCENARIOS]
    if unknown:
        ap.error(f"unknown scenarios {unknown}; known: {list(SCENARIOS)}")
    cfg_over = json.loads(a.cfg) if a.cfg else {}
    contract = prepare_contract(a.rig, out)
    meta = {"command": "python edge_ai/bench/run.py " + shlex.join(sys.argv[1:] if argv is None else argv),
            "seeds": seeds, "t0": {s: t0_of(s, a.start) for s in seeds}, "start": a.start, "hours": a.hours,
            "rig": a.rig, "contract": _rel(contract, out), "contract_sha256": sha256(contract),
            "contract_source_sha256": sha256(CONTRACT), "scenarios": scenarios, "policies": policies,
            "cfg_over": cfg_over, "workers": a.workers, "label": a.label, "report_only": a.report_only}
    if not a.report_only:
        jobs = []
        # long MPC episodes first, so the pool ends on short ones
        for pol in sorted(policies, key=lambda p: p != "mpc"):
            for sc in scenarios:
                for s in seeds:
                    path = out / "runs" / f"{run_name(sc, pol, s)}.json"
                    if path.exists() and not a.force:
                        continue
                    jobs.append({"policy": pol, "scenario": sc, "seed": s, "t0": t0_of(s, a.start), "hours": a.hours,
                                 "contract": str(contract), "cfg_over": cfg_over, "path": str(path)})
        print(f"{len(jobs)} episodes to run ({a.workers} workers)", flush=True)
        t_start = time.perf_counter()
        meta["started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if jobs:
            with ProcessPoolExecutor(max_workers=a.workers) as ex:
                futs = {ex.submit(job, j): j for j in jobs}
                for k, f in enumerate(as_completed(futs), 1):
                    j = futs[f]
                    try:
                        r = f.result()
                        print(f"[{k}/{len(jobs)}] {r['name']}: {r['E']:.0f} Wh, {r['wall_s']:.0f} s "
                              f"(elapsed {time.perf_counter() - t_start:.0f} s)", flush=True)
                    except Exception as e:  # noqa: BLE001
                        print(f"[{k}/{len(jobs)}] FAILED {run_name(j['scenario'], j['policy'], j['seed'])}: {e!r}",
                              flush=True)
        meta["wall_s"] = time.perf_counter() - t_start
    from bench.report import write_report
    write_report(out, meta)
    print(f"report: {out / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
