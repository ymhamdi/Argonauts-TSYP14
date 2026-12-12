# Since the 5 Dec pitch: before / after (SIMULATED)

_SIMULATED (PlantSim, design rig = contract v4 with the design sizes, 24 h, seeds 1-10, random 5-min start slot of 2026-11-16). Not rig or field data. Cost uses the labelled placeholder tariff and the flat reference; no sourced STEG tariff._

- Before: the 5 Dec planner (shipped planner.json). `python edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline --workers 6 --label 'Phase A baseline, shipped defaults'`
- After: opt-in profile edge_ai/settings/planner.upgrade.json. `python edge_ai/bench/run.py --out edge_ai/results/2026-12-12_phaseB/b5_margin --policies mpc --workers 10 --cfg '{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}}' --label 'B5: B3 + drive floor margin 0.3 -> 0 K (model bias removed), observers on (health, online plan-vs-actual)'`
- Seeds 1–10; the start time of each seed is in `summary.json` (`seeds_t0`). Paired = same seed, same start, same noise.

## Headline (baseline scenario, 10 seeds)

| | Fixed plan | Thermostat (no AI) | MPC, 5 Dec | MPC, upgrade |
|---|---|---|---|---|
| Electricity, mean Wh (min–max) | 5645 | 5345 | 4463 (4462–4471) | 4439 (4438–4447) |
| MPC vs fixed plan, paired | – | – | -20.9 % | -21.4 % |
| MPC vs thermostat, paired | – | – | -16.5 % | -16.9 % |
| Upgrade vs 5 Dec, paired (min, max) | | | | -0.54 % (-0.56, -0.53) |
| Cost, placeholder / flat tariff, vs 5 Dec | | | | -0.60 % / -0.54 % |
| Time in band hot / cold | | | 100.0 / 100.0 % | 100.0 / 100.0 % |
| Peltier cut by the STM32 (5 s windows, all seeds) | | | 0 | 0 |
| KF RMSE, mean of 5 states | | | 9.1 mK | 6.9 mK |
| KF NIS/dof (1 = consistent) / chi² coverage (95 % expected) | | | 0.07 / 4 % | 0.75 / 95 % |
| UA_drive error, last 6 h | | | 3.74 % | 0.04 % |
| Cold RLS error, last 6 h (eta0 / eta_slope / UA_cold_eff) | | | 5.0 / 6.0 / 4.5 % | 3.2 / 3.9 / 2.8 % |
| Model T_top error, open loop at 1 h / 3 h | | | 0.737 / 0.775 K | 0.011 / 0.011 K |
| Plan vs actual T_top at 1 h / 3 h | | | 0.158 / 0.524 K | 0.023 / 0.521 K |

## Every scenario (10 seeds each): upgrade vs 5 Dec, paired

| Scenario | Energy, mean (min, max) | MPC vs fixed, 5 Dec → upgrade | In band hot / cold, after | Peltier cuts before / after | Emulated Q_cold |
|---|---|---|---|---|---|
| ambient_minus5K | -0.34 % (-0.34, -0.34) | -8.6 → -8.9 % | 100.0 / 100.0 % | 0 / 0 | -0.36 % |
| ambient_plus5K | -0.75 % (-0.77, -0.65) | -31.2 → -31.7 % | 99.9 / 98.7 % | 0 / 0 | -0.91 % |
| baseline | -0.54 % (-0.56, -0.53) | -20.9 → -21.4 % | 100.0 / 100.0 % | 0 / 0 | -0.60 % |
| fouling_UAdrive_-30pct | -1.10 % (-1.12, -1.07) | -27.4 → -28.2 % | 100.0 / 100.0 % | 0 / 0 | -1.22 % |
| noise_x2 | -0.55 % (-0.56, -0.54) | -20.9 → -21.4 % | 100.0 / 100.0 % | 0 / 0 | -0.60 % |
| priors_x0.7 | -0.54 % (-0.55, -0.51) | -20.9 → -21.4 % | 100.0 / 100.0 % | 0 / 0 | -0.60 % |
| priors_x1.3 | -0.55 % (-0.56, -0.53) | -20.9 → -21.3 % | 100.0 / 100.0 % | 0 / 0 | -0.60 % |

## The ladder: one change at a time (energy vs the previous step, mean over 10 seeds)

| Step | Change (opt-in) | ambient_minus5K | ambient_plus5K | baseline | fouling_UAdrive_-30pct | noise_x2 | priors_x0.7 | priors_x1.3 |
|---|---|---|---|---|---|---|---|---|
| B1 | drive_exchanger_correction | +0.65 % | +0.56 % | +0.60 % | +0.48 % | +0.61 % | +0.60 % | +0.60 % |
| B1b | lam_drive 0.95 | -0.00 % | -0.00 % | +0.00 % | -0.46 % | -0.01 % | +0.00 % | +0.00 % |
| B2 | lam_cold 0.9995 | +0.00 % | +0.01 % | +0.01 % | +0.01 % | +0.00 % | +0.01 % | +0.00 % |
| B3 | KF r_temp 1.8e-4, q_temp 1e-5 | +0.00 % | +0.00 % | -0.00 % | -0.00 % | -0.00 % | -0.00 % | -0.00 % |
| B5 | drive_floor_margin_K 0.3 -> 0 (+ observers) | -0.98 % | -1.31 % | -1.14 % | -1.12 % | -1.14 % | -1.14 % | -1.14 % |

## Robustness: the same profile on today's contract (prototype sizes: 17 W Peltier, 1 L / 0.33 L tanks)

| Scenario | n | Energy vs shipped, paired (min, max) | In band hot / cold, before → after | Peltier cuts before / after | highest T_top over seeds, before / after |
|---|---|---|---|---|---|
| ambient_minus5K | 10 | +0.21 % (+0.20, +0.21) | 100.0 / 99.6 → 100.0 / 99.6 % | 0 / 0 | 53.91 / 54.53 °C |
| ambient_plus5K | 10 | -0.31 % (-0.31, -0.30) | 99.9 / 0.0 → 99.9 / 0.0 % | 0 / 0 | 58.50 / 58.50 °C |
| baseline | 10 | -0.02 % (-0.02, -0.02) | 100.0 / 97.9 → 100.0 / 97.9 % | 0 / 0 | 54.17 / 54.52 °C |
| fouling_UAdrive_-30pct | 10 | -1.10 % (-1.10, -1.09) | 100.0 / 97.9 → 100.0 / 97.9 % | 0 / 0 | 54.74 / 54.57 °C |

## Health monitor (opt-in observer)

- Fouling (UA_drive −30 % over 24 h): alert on 10/10 runs, first at 17.5 h; the true drop crossed 15 % at 12.0 h (delay 5.5 h).
- False alarms: 0 in 60 runs without fouling (1440 simulated hours).

## Stage 3 ambient forecast, offline (baseline scenario)

_SIMULATED (PlantSim ambient = deterministic 2 h sinusoid): an upper bound for seasonal methods_

| Method | 5min | 15min | 30min | 60min | 120min | 180min |
|---|---|---|---|---|---|---|
| persistence | 0.111 | 0.324 | 0.599 | 0.846 | 0.002 | 0.846 |
| seasonal_naive | 0.002 | 0.002 | 0.002 | 0.002 | 0.002 | 0.002 |
| seasonal_damped | 0.002 | 0.002 | 0.002 | 0.002 | 0.002 | 0.002 |

Figures (a)–(e) and their CSVs are in `figures/` (`edge_ai/bench/plots.py`).
