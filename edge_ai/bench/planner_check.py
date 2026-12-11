"""Offline stand-in for ``python -m edge_ai.planner --dry-run --once`` when there is no live stack
(no infra/.env / NATS): builds the planner exactly as ``edge_ai.planner.main`` does (contract,
planner.json, forecaster), feeds it the warm-up's 5 s windows from PlantSim (SIMULATED), makes
one decision, and round-trips the checkpoint. Everything --dry-run does except the NATS I/O.

    .venv/Scripts/python.exe edge_ai/bench/planner_check.py [--settings <json>] [--cfg '{"estimator": {...}}']
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

from edge_ai.harness import _import_plantsim  # noqa: E402
from edge_ai.planner_core import Planner  # noqa: E402
from edge_ai.rig import CONFIG_DIR, RigSpec, load_json  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cfg", default=None, help="JSON object of planner.json overrides")
    ap.add_argument("--settings", default=None, help="settings file instead of planner.json (planner --settings)")
    ap.add_argument("--warmup", type=float, default=30.0)
    a = ap.parse_args(argv)
    PlantSim, _ = _import_plantsim()
    cfg = dict(load_json(a.settings or CONFIG_DIR / "planner.json"))
    cfg.update(json.loads(a.cfg) if a.cfg else {})
    planner = Planner(RigSpec.from_contract(), cfg)          # what planner.main builds (+ overrides)
    t0 = 1794787200
    plant = PlantSim(None, random.Random(0), t0, plan=None, warm=True)
    t = t0
    while t < t0 + a.warmup:
        t += 5
        planner.ingest(plant.window(t), t)
    d = planner.decide(t)
    if d is None:
        print("FAIL: no decision")
        return 1
    ck = json.loads(json.dumps(planner.checkpoint()))
    p2 = Planner(RigSpec.from_contract(), cfg)
    p2.restore(ck)
    same = p2.est.theta == planner.est.theta and (p2.est.x == planner.est.x).all()
    print(f"OK: contract {os.environ.get('SITE_JSON', 'contract/site.example.json')}, forecaster {planner.forecaster.name}, "
          f"decision {d.plan_id} duties { {m: round(v, 3) for m, v in d.duties.items()} } "
          f"solve {d.plan.solve_time_s:.2f} s, checkpoint round trip {'identical' if same else 'DIFFERENT'}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
