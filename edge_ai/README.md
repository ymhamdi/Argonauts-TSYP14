# edge_ai

The planner for the live stack. It reads verified telemetry, runs Stage 1–2 estimation and an MPC in duties, and asks the setpoint keeper for heater_1, pump_1, chiller_1 and pump_2 setpoints every 300 s (`control.decision_period_s`).

There is **one plant model**: `security/tools/rig_model.py`, the rig the simulator runs. The planner imports it; it does not copy its equations or constants. Names and parameters come from the contract (`contract/site.example.json`) through the stack's own parser (`argosec.siteconfig`).

| Module | What |
|---|---|
| `edge_ai/rig.py` | `RigSpec.from_contract()`: machine roles, variable names and parameters from the contract, with no hand-copied machine ids. Any number of hot-tank layers (from the contract's tank variables). `RigTheta`: the parameters Stage 2 estimates, starting at rig_model's and the contract's values. `discrete_model()`: the linear model **evaluated from `rig_model.Rig.step`** around an operating point and composed over the decision period. It equals 300 one-second rig steps to 1e-6 K on the hot tank, and within 0.07 K on the cold tank (Peltier efficiency linearised at the current lift). `loop_coeffs()`: T_drive from `rig_model.Rig.loop` (the pipe inlet, contract v4) |
| `edge_ai/estimator.py` | Stage 1: Kalman filter on [hot layers top → bottom, T_cold], with the model above. Stage 2: RLS with forgetting (the original `rls.RLS` core) on UA_hot, the pipe-leg UA, the drive-exchanger UA, cold-tank UA (+K_back) and the Peltier η. COP is **not** estimated (circular: the emulated cold output is computed from it). Only window pairs with steady inputs update the RLS |
| `edge_ai/rig_mpc.py` | MILP (HiGHS) in duties, one solve per pump_1 duty in `{0, 0.6, 0.9}`, the cheapest kept (contract v4: a duty that moves water stays ≥ 0.55 so pipe_12 is inside the YF-S201 range, `flow_range_min` 1.0 L/min; checked at start-up). 5-min steps, 3 h horizon, every step its own decision (no move-blocking: with blocks the receding horizon kept postponing the reheat, see `results/2026-11-16_rejected_block3/`). The candidates are solved in parallel, stopping at a 1 % MIP gap: median 0.55 s per decision over 24 h |
| `edge_ai/gru.py` | Stage 3 forecaster interface, persistence baseline, optional GRU (PyTorch, lazy import). The planner runs on persistence; it refuses `gru` until a trained checkpoint exists |
| `edge_ai/planner_core.py` | Transport-free planner: `ingest(window, t)`, `decide(t)`, JSON checkpoint |
| `edge_ai/planner.py` | The NATS service (user `planner`, TLS) |
| `edge_ai/harness.py` | Validation track 1, "PlantSim in-process": the stack's `PlantSim` imported **unmodified**, plus a labelled keeper emulation outside it |
| `settings/planner.json` | Ceiling, bands, gates, horizon, pump candidates, pump_2's fixed duty; each with its source |
| `settings/tariff.placeholder.json` | **PLACEHOLDER, not a STEG tariff.** `tariff.flat.json` is the flat reference |

## Objective (decided at G1)

Keep both tanks in their bands at minimum electricity cost. Contract v4: 4 hot-tank layers; `T_drive` = the pipe inlet `meter_in_2.T_supply` (shared sensor); `P_peltier` read whatever its kind.

- **Hot-tank ceiling, HARD:** T_top ≤ `T_max_mpc` = 55 °C (`control.T_max_mpc`, no fallback) on every predicted step; the plan keeps 0.5 K of headroom (≤ 54.5 °C). Already above it: heater 0 until back under.
- **Peltier gate, REQUIREMENT:** the STM32 cuts the Peltier while T_drive < 45 °C and releases it at 46 °C. Step 0 checks the measured T_drive against exactly these (45 if the Peltier runs, 46 to start it).
- **Planning margin (tuning):** the plan aims 0.5 K above the gate (end of step 0 with the Peltier running ≥ 45.5 °C, predicted steps ≥ 46.5 °C), and a soft floor keeps T_drive ≥ 46.8 °C so the hot tank never coasts below the release. Without them (aiming exactly at 45.0 / 46.0) the real inlet landed just under the thresholds and the Peltier stayed off for hours (6 h v4 PlantSim: cold tank in band 11 %).
- **pump_1, REQUIREMENT:** `{0, 0.6, 0.9}` (pipe_12 inside the YF-S201 range).
- **Hot floor, soft:** T_top ≥ `T_in_min` (40 °C), below the drive floor in practice.
- **Cold band, soft:** T_cold from `T_min + 1` (6 °C) to `T_cold_nominal` (12 °C).

The soft limits use slack with a heavy penalty, so the MILP is never infeasible; the plan aims 0.3 K inside them.

Safety rules:
- **Heater:** `cutoff_tripped` true or unknown ⇒ heater 0.
- **Chiller:** on only when the measured T_drive passes the STM32 gate (45 running / 46 to start) and T_cold ≥ T_min + 1; planned on later only with T_drive ≥ 46.5 °C.
- **No solution:** nothing is sent, and the keeper and STM32 fall back as designed.

`chiller_1.Q_cold` (emulated: COP_used × Q_drive, signed by node 2's ESP32) is logged as a KPI only; it cools nothing.

## What the planner uses: measured, estimated, emulated

| Quantity | Source | Kind |
|---|---|---|
| Hot-tank layers, T_cold, T_amb (×2), T_drive, P_heater, P_peltier, pipe-meter flow and temperatures | `*.verified` | measured |
| Q_drive | node 2's ESP32, from `meter_in_2` | estimated (used by Stage 2 for UA_drive) |
| P_pump | P_nominal × duty | estimated (cost only) |
| Q_cold | COP_used × Q_drive | **emulated**, KPI only |
| UA_leg, UA_drive, Peltier η, K_back | `rig_model` constants (imported) | starting values, refined by Stage 2 |
| K_MIX, HEATER_TO_TOP | `rig_model` constants (imported) | used as they are (not identifiable) |
| UA_hot, UA_cold, volumes, powers, flows, thresholds | contract params (via `rig_model.RigParams.from_index`) | contract; UA_hot and UA_cold refined by Stage 2 |

## Run

```sh
# once (repo under OneDrive: uv needs copy mode)
export UV_LINK_MODE=copy
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -e "./security[tools]" -e ./gateway -e "./edge_ai[test]" bcrypt pytest

# validation track 1 (no NATS, no keys): fixed plan vs MPC, 24 h simulated
.venv/Scripts/python.exe -m edge_ai.harness --hours 24 --theta-scale 1.3 --out edge_ai/results/<date>

# live stack (the gateway/security lead's dev setup: infra/.env, certs, device keys)
python scripts/demo.py start --no-planner
python scripts/demo.py sim
.venv/Scripts/python.exe -m edge_ai.planner --dry-run      # first: decide and log only
.venv/Scripts/python.exe -m edge_ai.planner                # then: send setpoint requests
# opt-in 12 Dec profile (default stays planner.json; evidence: results/2026-12-11_upgrade/, CHANGELOG-AI.md)
.venv/Scripts/python.exe -m edge_ai.planner --dry-run --settings edge_ai/settings/planner.upgrade.json

# bench: every planner metric over seeds and scenarios, SIMULATED (see bench/README.md)
.venv/Scripts/python.exe edge_ai/bench/run.py --out edge_ai/results/<date>

# Stage 3 GRU on the GPU (optional; RTX 50xx = compute capability 12.0 needs a CUDA >= 12.8 build of torch).
# Use ONLY the PyTorch index: with --extra-index-url pypi.org, uv prefers PyPI and installs the CPU-only build.
uv pip install --python .venv/Scripts/python.exe --reinstall-package torch "torch==2.14.1+cu130" --index-url https://download.pytorch.org/whl/cu130
.venv/Scripts/python.exe -m edge_ai.train_gru --days 24 --epochs 40 --device cuda --out edge_ai/data/gru.pt

# tests
cd edge_ai && ../.venv/Scripts/python.exe -m pytest -q
```

`train_gru` trains on **simulator data** (rig_model under thermostats), not on rig telemetry. `--device cuda` stops with an error if no GPU is usable; it never falls back to the CPU silently (`--device auto` does). Checkpoints are saved with CPU tensors, so a GPU-trained model loads anywhere. The planner still runs Stage 3 on persistence until the GRU is wired in and trained on recorded telemetry. A 12 Dec GPU training, 3 seeds, is in `results/2026-12-12_phaseC_gru/`: on held-out simulator data its error is about a fifth of persistence's.

Run the commands from the repo root as shown.

## Results

`results/2026-11-16_v4/` ("PlantSim in-process", contract v4, 24 h, seed 7) holds `summary.md`, `summary.json` (stack commit, exact command) and per-run CSV series at 60 s:

| | Fixed plan | MPC | MPC, priors ×1.3 |
|---|---|---|---|
| Electricity | 5645 Wh | **4463 Wh (−21 %)** | 4464 Wh |
| Cost, placeholder tariff / flat tariff | 1.129 / 5.645 | 0.883 / 4.463 | 0.884 / 4.464 |
| Time in band hot / cold | 100 % / 100 % | 100 % / 100 % | 100 % / 100 % |
| T_top | 53.3 to 54.0 °C | 46.7 to 54.3 °C | 46.7 to 54.3 °C |
| Peltier cut by the STM32 | 0 | 0 | 0 |
| Solve time per decision | – | median 0.55 s, max 0.87 s | median 0.56 s, max 0.83 s |
| Emulated Q_cold (KPI, not optimised) | 3212 Wh | 2491 Wh | 2492 Wh |

The saving is the same with the flat tariff (−21 %), so it does not come from the placeholder tariff's shape: the MPC runs the hot tank cooler (less loss to the room and the drive exchanger) while keeping both bands. The emulated Q_cold is lower for the same reason (it follows Q_drive); it is a KPI, not an objective. With priors 30 % off, Stage 2 converges and the result is the same.

On the live stack, the gateway/security lead ran the planner when reviewing this branch on 2026-11-16: MPC solved in 3.8 s, the keeper accepted all 4 setpoints, the boards switched to remote with the planner's duties, and the twin mirrored them. **No result here comes from the live NATS stack.**

### Since the 5 Dec pitch (12 Dec, SIMULATED, 10 seeds)

`results/2026-12-11_upgrade/` (`summary.md`, `summary.json`, CSVs, figures (a)–(e)), built from the bench runs in `results/2026-12-11_baseline/` and `results/2026-12-12_phaseB/`. The run conditions:

- PlantSim, design rig, 24 h;
- seeds 1–10 with a random start slot;
- every pair has the same seed, start and noise.

The table compares the shipped planner with the opt-in profile `settings/planner.upgrade.json`. **The default is still `planner.json`.** Why, and every step one at a time: `CHANGELOG-AI.md`.

| Baseline scenario | Fixed plan | Thermostat (no AI) | MPC, 5 Dec (default) | MPC, upgrade profile |
|---|---|---|---|---|
| Electricity, mean of 10 seeds | 5645 Wh | 5345 Wh | 4463 Wh | **4439 Wh (−0.54 % on every seed)** |
| MPC vs fixed / vs thermostat, paired | – | – | −20.9 % / −16.5 % | −21.4 % / −16.9 % |
| Time in band hot / cold; Peltier cut by the STM32 | – | – | 100 / 100 %; 0 | 100 / 100 %; 0 |
| Kalman filter RMSE; NIS/dof (1 = consistent) | – | – | 9.1 mK; 0.07 | 6.9 mK; 0.75 |
| UA_drive error, last 6 h | – | – | 3.74 % | 0.04 % |
| Model T_top error at 1 h: open loop / plan vs actual | – | – | 0.737 / 0.158 K | 0.011 / 0.023 K |

The other six scenarios:

- **Energy:** −0.34 % (ambient −5 K) to −1.10 % (fouling −30 %), lower on every seed.
- **On today's contract (prototype sizes) there is no energy gain:** −0.02 % in the baseline,
  +0.21 % at ambient −5 K, −1.10 % under fouling. The model gains are larger there. See
  `results/2026-12-12_phaseB/b5_contract_rig/`.
- **Safety:** time in band and the Peltier cut count (0) are unchanged.
- **Opt-in observers:**
  - The descaling monitor raises its alert 5.5 h after a simulated 15 % fouling drop. It gave
    0 false alarms in 1,440 simulated hours.
  - The online plan-vs-actual agrees with the truth-based value within 0.004 K at 1 h and 3 h.
- **Tried, not kept** (`results/2026-12-12_phaseC_mpc/`):
  - An MPC terminal value (opt-in `terminal_value`, off). On 70 pairs on top of the profile:
    energy ±0.02 % at worst; 59 of 70 episodes bit-identical.
  - A solver warm start. HiGHS is 0.036 s of a 0.14 s solve.
  - The 3 h plan-vs-actual error is the finite horizon's tail, which is never executed. It is
    not a model error.
- **The Stage 3 GRU is trained** on the GPU (simulator data) but not wired in:
  `results/2026-12-12_phaseC_gru/`.

## Open questions

- **Firmware lead:** the official STEG tariff. Every cost here uses the placeholder; compare with the flat-tariff column.
- **Gateway/security lead:**
  - whether pump_2 matters thermally on the physical rig;
  - a demand profile, if objective (b) is ever wanted.
- **AI/forecasting lead:**
  - agreement to drop the COP regression;
  - the STM32's real local fixed schedule (the simulator's `FALLBACK` is a stand-in);
  - whether the planner model should move to the STM32 later.

## History

The AI/forecasting lead's first prototype (its own synthetic rig, RC model, Kalman filter, three-stage state and MPC) was removed from this package so there is one plant model. It is still on the first edge-AI prototype branch (`f9b7574`). This package keeps its RLS core (`rls.py`) and forecaster (`gru.py`).
