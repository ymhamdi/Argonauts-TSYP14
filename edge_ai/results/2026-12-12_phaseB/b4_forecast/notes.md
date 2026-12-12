## B4 verdict: wired in as an opt-in, not in the profile (SIMULATED, an upper bound)

Change on top of B3: `"forecaster": "seasonal_naive", "forecaster_period_s": 7200`, the ported
Stage 3 forecaster with PlantSim's own 2 h room cycle. MPC only, 7 scenarios × 10 seeds. Paired
with B3 in `compare_vs_b3_kf.md`.

- **Offline** (`../forecast_offline_*.json`, `bench/forecast_eval.py`):
  - The ambient RMSE is 0.002 K at every horizon. Persistence scores 0.11–0.85 K, and 0.002 K at
    2 h only.
  - Skill > 0. This is an upper bound: PlantSim's room is a noise-free 2 h sinusoid.
- **Closed loop:**
  - Energy is unchanged: ±0.01 % on average in every scenario, worst seed −0.07 % / +0.01 %.
  - Plan-vs-actual T_cold error at 1 h is 0.009–0.014 K lower in every scenario.
  - T_top at 1 h: −0.027 K at ambient −5 K, ±0.006 K elsewhere.
  - Safety: Peltier cuts 0 / 0, rules 0 / 0, time in band identical.
- **Why it changes so little:** the room swings ±0.6 K, and the tanks' losses to it are small
  next to the heater and the drive load.
- **Why it is not in the profile:**
  - The period is the simulator's.
  - A real room's cycle is a day, and needs a day of history before the forecaster differs from
    persistence.
  - Its skill on a real room has never been measured.
- It stays available as an opt-in: `--forecaster seasonal_naive` or `"forecaster"` in the
  settings, with `forecaster_period_s`.
