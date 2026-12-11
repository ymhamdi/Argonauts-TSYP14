# edge_ai bench

One command that measures every planner metric over N seeds, several scenarios and three
policies. **Everything it produces is SIMULATED** on the stack's `PlantSim`
(`security/tools/sim_nodes.py`, unmodified). None of it is rig or field data.

```bash
# Phase A baseline: 10 seeds x 7 scenarios x {mpc, fixed, thermostat}, design rig, shipped defaults (~1 h on 20 cores)
.venv/Scripts/python.exe edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline

# an opt-in planner change, everything else equal (planner.json keys)
.venv/Scripts/python.exe edge_ai/bench/run.py --out <dir> --cfg '{"ceiling_margin_K": 0.3}'

# rebuild summary.md / summary.json from the per-run JSONs
.venv/Scripts/python.exe edge_ai/bench/run.py --out <dir> --report-only

# check that the bench's loop is the harness's (same contract, seed 7, 00:00 UTC): must print IDENTICAL
.venv/Scripts/python.exe -m edge_ai.harness --hours 24 --out <h>
.venv/Scripts/python.exe edge_ai/bench/run.py --out <b> --rig contract --start fixed --seed-list 7 --scenarios baseline --policies mpc,fixed
.venv/Scripts/python.exe edge_ai/bench/crosscheck.py <h>/summary.json <b>
```

Nothing in the planner, the harness or the stack imports this folder.

## What a seed is

PlantSim's physics, its ambient (a deterministic sinusoid, `rig_model.ambient`) and its warm
start are deterministic. The seed sets two things:

- PlantSim's sensor-noise stream;
- with `--start random`, the default, the start time. It is a 5-min slot of 2026-11-16 UTC
  drawn from `random.Random(10000 + seed)`, so the placeholder tariff's peak and the ambient's
  phase fall at a different point of each episode.

`--start fixed` starts every episode at 00:00, the harness's start time. Only the noise then
differs.

## Rig

- `--rig design-v4` (default) uses a copy of `contract/site.example.json` with the design sizes
  put back: 60 W Peltier, 2 L hot tank, 1 L cold tank. This is the rig of the 16 Nov results
  and of `edge_ai/tests/conftest.py`.
- `--rig contract` uses the contract as it is. Since 18 Nov it has prototype sizes (17 W
  Peltier, 1 L / 0.33 L tanks) with the v4 physics, and it is the harness's default.

The contract files are never written. The copy goes into `--out`, and its sha256 is in
`summary.json`.

## Scenarios (injected from outside the simulator)

| Name | Injection |
|---|---|
| baseline | none |
| ambient_plus5K / ambient_minus5K | `rig_model.ambient` + or - 5 K at every site, for the episode, including the warm start; restored after |
| noise_x2 | every PlantSim noise sigma x2 (`ScaledNoise`, a `random.Random` subclass: x1 gives the same stream) |
| fouling_UAdrive_-30pct | the rig's true `UA_drive` ramps linearly to x0.7 over 24 h (`plant.rig.p` replaced every 5 s window) |
| priors_x0.7 / priors_x1.3 | Stage 2 starts from every estimated parameter x0.7 / x1.3 (the harness's `--theta-scale`) |

## Policies

- `mpc`: the planner.
- `fixed`: `rig_model.DEMO_PLAN` every 5 min, the harness's baseline.
- `thermostat`: no planner. One setpoint is sent at the start; the STM32s then time out after
  60 s into the firmware's `local_fallback` thermostat. This is the design without the AI.

The planner's estimator runs in every policy, so Stage 1 and Stage 2 are scored under each
policy's excitation.

## Metrics (per episode in `runs/*.json`, aggregated in `summary.json`)

1. **Control.** The harness's own metrics:
   - electricity in Wh, and cost under the placeholder and flat tariffs;
   - time in band and worst violation;
   - solve time, both the per-run median / p95 and pooled.

   MPC − fixed and MPC − thermostat are reported as paired differences per seed.
2. **Stage 1.** KF estimate − PlantSim truth for every state, every 5 s window: RMSE, bias and
   max |error|. The raw signed window mean is given as a reference. The NIS is reported as
   NIS/dof and as its 95 % chi² coverage.
3. **Stage 2.** The RLS estimate against the rig's true parameters, which move in the fouling
   scenario:
   - the final error in %;
   - the mean |error| over the last 6 h;
   - the convergence time, i.e. when the estimate is within 5 % and stays there;
   - the trajectory every 5 min.
4. **Model fidelity.**
   - Open loop: from each decision, the planner's linear model with its estimates of the
     moment, fed the true 5-min mean inputs and ambients. Error at 5 min, 15 min, 30 min,
     1 h, 2 h and 3 h for T_top, T_cold and T_drive.
   - Plan-vs-actual: the MPC's planned trajectory against the plant, with replanning in
     between.
5. **Stage 3.** Persistence of the measured ambients against the true 5-min mean ambient, per
   horizon. The 5-min ambient series is stored in every run, so other forecasters can be scored
   offline on the same data.

Statistics are the mean ± sample std over seeds, with a 95 % CI of the mean (Student t). Solve
times are measured with `--workers` episodes in parallel. The uncontended single-run harness is
the reference for solve time.

6. **Health** (only when `"descaling": {"enabled": true}` is in the planner config). The
   monitor's alerts against the true `UA_drive` drop: the first alert's time, and its delay
   after the true drop reaches 15 %. An alert in a scenario without fouling is a false alarm.

## Other tools in this folder

All of them are bench-only and SIMULATED, like the runs.

| Tool | What it does |
|---|---|
| `screen.py record` / `screen.py eval` | Records MPC episodes once (every signed 5 s window, about 16 MB per episode), then replays them through candidate estimator settings (`RigEstimator` kwargs) and scores them with the same metrics. This is open loop: the inputs are the recorded ones. The `{}` candidate must reproduce the recorded estimates exactly (`replay_identical`). A setting is only kept after a closed-loop `run.py` matrix. |
| `forecast_eval.py` | Scores the Stage 3 forecasters (`edge_ai.forecast`: persistence, seasonal naive, seasonal damped) offline on the ambient series stored in a bench run. PlantSim's room is a noise-free 2 h sinusoid, so a seasonal method's score here is an upper bound, not a claim about a real room. |
| `plots.py` | The slide figures (a)–(e) as PNG + CSV, from a before and an after bench directory. Every figure carries the SIMULATED footnote. |
| `planner_check.py` | Offline stand-in for `python -m edge_ai.planner --dry-run --once` when there is no NATS: it builds the planner as `planner.main` does, feeds it 30 s of PlantSim windows, decides once and round-trips the checkpoint. |
| `crosscheck.py` | Compares a harness `summary.json` with a bench run (must print IDENTICAL). |

`run.py`, `screen.py` and `planner_check.py` set `OPENBLAS_NUM_THREADS=1` (and the OMP / MKL
equivalents) before numpy loads; set it yourself for anything else you run next to them.
Without it, each worker reserves about 4 GB of commit for OpenBLAS thread buffers, and with six
or more workers new processes die silently at `import scipy` / `import cvxpy`.
