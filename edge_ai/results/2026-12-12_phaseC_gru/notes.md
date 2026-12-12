# Stage 3 GRU, trained on the GPU (SIMULATED: trained on simulator data)

**What this is.** `edge_ai.train_gru` trained on the laptop GPU, three seeds. The data is the
stack's rig model (`rig_model`) run under on/off thermostats, sampled every 15 min. The GRU
forecasts the tank states (hot layers and T_cold) up to 2 h ahead. **Trained on simulator data.
It says nothing about the physical rig.**

**What this is not.** The GRU is not wired into the planner, and nothing in `planner.json` or the
upgrade profile uses it. `make_forecaster("gru")` still refuses. The planner forecasts the
ambients, not the tank states (its own physical model predicts those), and on PlantSim's 2 h
ambient cycle the seasonal-naive forecaster already scores 0.002 K (`../2026-12-12_phaseB/b4_forecast/notes.md`).

## Command and seeds

`command.txt` (run from `edge_ai/`):

- `--days 24 --epochs 40 --device cuda`, hidden 32, lookback 16 steps, horizon 8 steps of 15 min (the script's defaults).
- Seed s: training data from seed s, held-out test data (3 days) from seed s + 7, weights initialised with seed s.
- Outputs:
  - seed 0: `gru.pt`, `gru.json`, `train.log`.
  - seeds 1 and 2: `seed1/`, `seed2/`.
- Each checkpoint is 24 KB.

Environment: torch 2.14.1+cu130 (CUDA 13.0) on an RTX 5050 Laptop GPU.

## Results (held-out simulator data, RMSE per forecast step, K)

| Seed | Fit time, 40 epochs | Val loss, first → last | GRU, range over the 8 steps | Persistence, range over the 8 steps | GRU / persistence (sum over steps) |
|---|---|---|---|---|---|
| 0 | 1.79 s | 1.94 → 0.0112 | 0.103–0.171 | 0.64–0.97 | 0.17 |
| 1 | 1.94 s | 1.91 → 0.0051 | 0.100–0.150 | 0.38–0.95 | 0.18 |
| 2 | 1.97 s | 1.89 → 0.0095 | 0.136–0.188 | 0.38–0.90 | 0.23 |

The per-step values are in each `gru.json`. The GRU's error mostly grows with the horizon; persistence's does not (see below).

- **On every seed and at every horizon, the GRU error is about a fifth of persistence's.**
- **The validation loss was still falling at epoch 40** on all three seeds. More epochs would
  probably lower it further. That was not run.
- **Persistence is a weak baseline here.** A thermostat makes the tank saw up and down, so
  "no change" is wrong by most of a cycle. Persistence's error does not grow with the horizon:
  at some horizons the tank is back near where it started. A cycle-aware baseline would be
  fairer. It was not run, so the "a fifth" claim is against persistence only.

## Verdict

- The GRU pipeline works end to end on the GPU: data, training, checkpoint, held-out
  evaluation. Each run is reproducible from `command.txt`.
- It brings no gain to the planner today: the planner does not forecast tank states, and the
  ambient forecast is already near-perfect on the simulator.
- It becomes worth wiring in once there is recorded rig telemetry to train on.
- Tests: `edge_ai/tests/test_gru.py`, 5 passed with torch installed (they are skipped without torch).
