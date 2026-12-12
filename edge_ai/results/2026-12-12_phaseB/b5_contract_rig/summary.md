# edge_ai bench: B5 profile on today's contract as is (prototype sizes): robustness check (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `5133e4a99e` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-12_phaseB/b5_contract_rig --rig contract --scenarios baseline,ambient_plus5K,ambient_minus5K,fouling_UAdrive_-30pct --policies mpc --workers 8 --cfg '{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}}' --label 'B5 profile on today'"'"'s contract as is (prototype sizes): robustness check'`
- Seeds: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35, s4 20:35, s5 22:40, s6 10:05, s7 10:55, s8 06:10, s9 13:35, s10 23:30
- Rig: **contract** — contract `contract/site.example.json` sha256 `851868c59d2ee430…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}}`
- Runs: 40. Episodes ran 8 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Scenarios

| Scenario | Definition |
|---|---|
| baseline | nominal: the simulator as the stack ships it |
| ambient_plus5K | ambient +5 K at every site |
| ambient_minus5K | ambient -5 K at every site |
| fouling_UAdrive_-30pct | fouling: true UA_drive ramps linearly to x0.7 over 24 h |

## 1. Control

| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 4446 ± 0 [4445, 4446] | 0.885 ± 0.001 | 4.446 ± 0.000 | 100.0 ± 0.0 | 97.9 ± 0.1 | 0.00 / 7.00 (max over seeds) | 54.52 | 1.83 / 2.79 |
| ambient_plus5K | mpc | 3705 ± 0 [3705, 3705] | 0.737 ± 0.002 | 3.705 ± 0.000 | 99.9 ± 0.0 | 0.0 ± 0.0 | 3.50 / 12.00 (max over seeds) | 58.50 | 1.82 / 2.69 |
| ambient_minus5K | mpc | 5146 ± 1 [5146, 5147] | 1.025 ± 0.000 | 5.146 ± 0.001 | 100.0 ± 0.0 | 99.6 ± 0.1 | 0.00 / 2.00 (max over seeds) | 54.53 | 1.84 / 2.63 |
| fouling_UAdrive_-30pct | mpc | 3941 ± 0 [3941, 3941] | 0.785 ± 0.026 | 3.941 ± 0.000 | 100.0 ± 0.0 | 97.9 ± 0.1 | 0.00 / 7.00 (max over seeds) | 54.57 | 1.31 / 2.00 |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0073 ± 0.0001 (0.0145) | 0.0068 ± 0.0001 (0.0142) | 0.0067 ± 0.0001 (0.0142) | 0.0069 ± 0.0001 (0.0142) | 0.0069 ± 0.0001 (0.0135) | 0.157 | 0.766 ± 0.003 | 0.950 ± 0.001 |
| ambient_plus5K | mpc | 0.0084 ± 0.0001 (0.0151) | 0.0077 ± 0.0001 (0.0147) | 0.0076 ± 0.0001 (0.0146) | 0.0077 ± 0.0001 (0.0147) | 0.0069 ± 0.0001 (0.0134) | 0.273 | 0.764 ± 0.003 | 0.950 ± 0.001 |
| ambient_minus5K | mpc | 0.0065 ± 0.0001 (0.0141) | 0.0061 ± 0.0000 (0.0139) | 0.0060 ± 0.0000 (0.0139) | 0.0062 ± 0.0001 (0.0139) | 0.0069 ± 0.0001 (0.0135) | 0.078 | 0.768 ± 0.003 | 0.950 ± 0.001 |
| fouling_UAdrive_-30pct | mpc | 0.0073 ± 0.0001 (0.0145) | 0.0068 ± 0.0001 (0.0142) | 0.0068 ± 0.0000 (0.0142) | 0.0075 ± 0.0000 (0.0143) | 0.0069 ± 0.0001 (0.0135) | 0.157 | 0.784 ± 0.003 | 0.950 ± 0.001 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.3 ± 0.1 %, 0.0 h | +0.1 ± 0.4 %, 0.6 h | +0.4 ± 0.2 %, 0.2 h |
| ambient_plus5K | mpc | -0.1 ± 0.3 %, 0.2 h | -0.2 ± 0.4 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.1 ± 0.1 %, 0.0 h | +0.5 ± 0.7 %, 0.2 h | -0.2 ± 0.3 %, 0.2 h |
| ambient_minus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.0 ± 0.0 %, 0.0 h | +0.7 ± 0.4 %, 0.0 h | +1.8 ± 1.2 %, 4.2 h | +0.4 ± 0.2 %, 0.2 h |
| fouling_UAdrive_-30pct | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.7 ± 0.1 %, 0.0 h | +0.3 ± 0.1 %, 0.0 h | +0.1 ± 0.4 %, 0.6 h | +0.4 ± 0.2 %, 0.2 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.006 (+0.001) | 0.010 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) |
| baseline | mpc | T_cold | 0.008 (-0.001) | 0.048 (-0.006) | 0.144 (-0.019) | 0.327 (-0.041) | 0.346 (-0.044) | 0.426 (-0.054) |
| baseline | mpc | T_drive | 0.006 (+0.001) | 0.010 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) |
| ambient_plus5K | mpc | T_top | 0.007 (+0.001) | 0.011 (+0.002) | 0.013 (+0.002) | 0.014 (+0.002) | 0.014 (+0.002) | 0.014 (+0.002) |
| ambient_plus5K | mpc | T_cold | 0.008 (-0.001) | 0.048 (-0.007) | 0.154 (-0.024) | 0.387 (-0.060) | 0.549 (-0.103) | 0.663 (-0.125) |
| ambient_plus5K | mpc | T_drive | 0.008 (+0.001) | 0.011 (+0.002) | 0.013 (+0.002) | 0.014 (+0.002) | 0.014 (+0.002) | 0.014 (+0.002) |
| ambient_minus5K | mpc | T_top | 0.006 (+0.000) | 0.010 (+0.000) | 0.012 (+0.000) | 0.012 (+0.000) | 0.012 (+0.000) | 0.013 (+0.000) |
| ambient_minus5K | mpc | T_cold | 0.008 (-0.001) | 0.039 (-0.004) | 0.104 (-0.012) | 0.180 (-0.023) | 0.163 (-0.017) | 0.214 (-0.025) |
| ambient_minus5K | mpc | T_drive | 0.006 (+0.000) | 0.010 (+0.000) | 0.012 (+0.000) | 0.013 (+0.000) | 0.012 (+0.000) | 0.013 (+0.000) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.042 (-0.041) | 0.109 (-0.108) | 0.191 (-0.190) | 0.338 (-0.336) | 0.623 (-0.620) | 0.904 (-0.900) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.008 (-0.001) | 0.048 (-0.006) | 0.144 (-0.019) | 0.327 (-0.041) | 0.346 (-0.044) | 0.426 (-0.054) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.042 (-0.041) | 0.109 (-0.108) | 0.191 (-0.189) | 0.338 (-0.336) | 0.622 (-0.619) | 0.902 (-0.898) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.021 (+0.001) | 0.021 (+0.000) | 0.022 (+0.000) | 0.026 (+0.001) | 0.021 (-0.000) | 0.454 (-0.028) |
| baseline | mpc | T_cold | 0.012 (-0.001) | 0.059 (-0.009) | 0.116 (-0.019) | 0.254 (-0.040) | 0.155 (-0.015) | 0.393 (+0.085) |
| baseline | mpc | T_drive | 0.021 (+0.001) | 0.021 (+0.000) | 0.021 (+0.000) | 0.025 (+0.001) | 0.021 (-0.000) | 0.452 (-0.028) |
| ambient_plus5K | mpc | T_top | 0.022 (+0.001) | 0.021 (+0.001) | 0.021 (+0.000) | 0.023 (+0.000) | 0.021 (+0.000) | 0.455 (-0.028) |
| ambient_plus5K | mpc | T_cold | 0.012 (-0.001) | 0.082 (-0.008) | 0.276 (-0.025) | 0.718 (-0.064) | 0.662 (-0.083) | 0.837 (-0.093) |
| ambient_plus5K | mpc | T_drive | 0.022 (+0.001) | 0.021 (+0.001) | 0.021 (+0.000) | 0.021 (+0.000) | 0.021 (+0.000) | 0.452 (-0.028) |
| ambient_minus5K | mpc | T_top | 0.021 (+0.000) | 0.023 (+0.000) | 0.035 (+0.002) | 0.046 (+0.002) | 0.021 (-0.000) | 0.493 (-0.040) |
| ambient_minus5K | mpc | T_cold | 0.011 (-0.001) | 0.043 (-0.004) | 0.106 (-0.011) | 0.140 (-0.020) | 0.122 (-0.022) | 0.460 (+0.076) |
| ambient_minus5K | mpc | T_drive | 0.021 (+0.000) | 0.023 (+0.000) | 0.035 (+0.002) | 0.046 (+0.002) | 0.021 (-0.000) | 0.490 (-0.040) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.045 (-0.041) | 0.045 (-0.041) | 0.046 (-0.042) | 0.047 (-0.042) | 0.046 (-0.042) | 0.461 (-0.071) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.012 (-0.001) | 0.057 (-0.009) | 0.113 (-0.019) | 0.255 (-0.041) | 0.155 (-0.015) | 0.393 (+0.084) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.045 (-0.041) | 0.045 (-0.041) | 0.045 (-0.042) | 0.046 (-0.042) | 0.046 (-0.042) | 0.458 (-0.071) |

## 5. Stage 3: ambient forecast error per horizon

Persistence (the shipped forecaster) = the last measured ambient, held over the horizon; target = the TRUE 5-min mean ambient of each future step. No other forecaster exists on main (the GRU in gru.py forecasts states, has no trained checkpoint and is not wired in), so the skill score vs persistence is 0 by definition here. NOTE: PlantSim's ambient is a deterministic sinusoid (±0.6 K, 2 h period, rig_model.ambient); any forecaster scored on it must be read with that in mind.

| Scenario | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|
| baseline | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| baseline | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_plus5K | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_plus5K | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_minus5K | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_minus5K | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| fouling_UAdrive_-30pct | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| fouling_UAdrive_-30pct | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |

## 6. Descaling alert (opt-in health monitor): detection and false alarms

A raise in a scenario without fouling is a false alarm. Delay = first raise minus the time the TRUE UA_drive drop reached 15 % (the alert threshold).

| Scenario | Policy | Runs with a raise / runs | Raises per 24 h | First raise h | True drop at raise % | Delay after 15 % h |
|---|---|---|---|---|---|---|
| ambient_minus5K | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| ambient_plus5K | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| baseline | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| fouling_UAdrive_-30pct | mpc | 10 / 10 | 1.00 | 17.5 ± 0.0 | 21.9 ± 0.0 | 5.5 ± 0.0 |

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
