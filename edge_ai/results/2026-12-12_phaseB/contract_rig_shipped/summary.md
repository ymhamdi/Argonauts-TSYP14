# edge_ai bench: shipped planner on today's contract as is (prototype sizes): reference for the B5 robustness check (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `5133e4a99e` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-12_phaseB/contract_rig_shipped --rig contract --scenarios ambient_plus5K,ambient_minus5K,fouling_UAdrive_-30pct --policies mpc --workers 8 --label 'shipped planner on today'"'"'s contract as is (prototype sizes): reference for the B5 robustness check'`
- Seeds: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35, s4 20:35, s5 22:40, s6 10:05, s7 10:55, s8 06:10, s9 13:35, s10 23:30
- Rig: **contract** — contract `contract/site.example.json` sha256 `851868c59d2ee430…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{}` (none: the shipped defaults)
- Runs: 30. Episodes ran 8 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Scenarios

| Scenario | Definition |
|---|---|
| ambient_plus5K | ambient +5 K at every site |
| ambient_minus5K | ambient -5 K at every site |
| fouling_UAdrive_-30pct | fouling: true UA_drive ramps linearly to x0.7 over 24 h |

## 1. Control

| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |
|---|---|---|---|---|---|---|---|---|---|
| ambient_plus5K | mpc | 3717 ± 0 [3716, 3717] | 0.740 ± 0.002 | 3.717 ± 0.000 | 99.9 ± 0.0 | 0.0 ± 0.0 | 3.50 / 12.00 (max over seeds) | 58.50 | 1.78 / 2.71 |
| ambient_minus5K | mpc | 5136 ± 0 [5135, 5136] | 1.023 ± 0.000 | 5.136 ± 0.000 | 100.0 ± 0.0 | 99.6 ± 0.1 | 0.00 / 2.00 (max over seeds) | 53.91 | 2.01 / 2.90 |
| fouling_UAdrive_-30pct | mpc | 3985 ± 0 [3985, 3985] | 0.794 ± 0.025 | 3.985 ± 0.000 | 100.0 ± 0.0 | 97.9 ± 0.1 | 0.00 / 7.00 (max over seeds) | 54.74 | 1.77 / 2.53 |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| ambient_plus5K | mpc | 0.0088 ± 0.0001 (0.0150) | 0.0083 ± 0.0001 (0.0146) | 0.0102 ± 0.0001 (0.0145) | 0.0191 ± 0.0001 (0.0146) | 0.0074 ± 0.0001 (0.0134) | 0.272 | 0.095 ± 0.001 | 0.102 ± 0.002 |
| ambient_minus5K | mpc | 0.0072 ± 0.0001 (0.0140) | 0.0071 ± 0.0000 (0.0139) | 0.0115 ± 0.0001 (0.0138) | 0.0271 ± 0.0001 (0.0138) | 0.0075 ± 0.0001 (0.0134) | 0.109 | 0.155 ± 0.001 | 0.390 ± 0.005 |
| fouling_UAdrive_-30pct | mpc | 0.0077 ± 0.0001 (0.0145) | 0.0074 ± 0.0001 (0.0142) | 0.0082 ± 0.0000 (0.0141) | 0.0127 ± 0.0001 (0.0142) | 0.0075 ± 0.0001 (0.0135) | 0.151 | 0.067 ± 0.000 | 0.032 ± 0.001 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| ambient_plus5K | mpc | -0.0 ± 0.3 %, 0.3 h | -0.2 ± 0.4 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.2 %, 0.0 h | +0.5 ± 0.7 %, 0.2 h | -0.2 ± 0.4 %, 0.2 h |
| ambient_minus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.7 ± 0.6 %, 0.0 h | +1.3 ± 1.2 %, 19.5 h | +0.5 ± 0.5 %, 0.3 h |
| fouling_UAdrive_-30pct | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +3.4 ± 0.0 %, 0.0 h | +1.0 ± 0.5 %, 0.0 h | +1.1 ± 0.5 %, 0.6 h | +0.9 ± 0.6 %, 0.2 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| ambient_plus5K | mpc | T_top | 0.235 (+0.235) | 0.474 (+0.474) | 0.580 (+0.580) | 0.609 (+0.608) | 0.610 (+0.610) | 0.610 (+0.610) |
| ambient_plus5K | mpc | T_cold | 0.008 (-0.001) | 0.048 (-0.008) | 0.154 (-0.024) | 0.388 (-0.061) | 0.550 (-0.104) | 0.663 (-0.126) |
| ambient_plus5K | mpc | T_drive | 0.234 (+0.234) | 0.473 (+0.473) | 0.579 (+0.579) | 0.607 (+0.607) | 0.609 (+0.608) | 0.609 (+0.608) |
| ambient_minus5K | mpc | T_top | 0.358 (+0.358) | 0.724 (+0.723) | 0.886 (+0.886) | 0.929 (+0.929) | 0.931 (+0.931) | 0.931 (+0.931) |
| ambient_minus5K | mpc | T_cold | 0.009 (-0.001) | 0.042 (-0.005) | 0.109 (-0.013) | 0.182 (-0.024) | 0.163 (-0.017) | 0.213 (-0.024) |
| ambient_minus5K | mpc | T_drive | 0.357 (+0.357) | 0.722 (+0.722) | 0.884 (+0.884) | 0.927 (+0.927) | 0.929 (+0.929) | 0.929 (+0.929) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.145 (-0.044) | 0.311 (-0.119) | 0.418 (-0.206) | 0.527 (-0.349) | 0.740 (-0.617) | 0.975 (-0.879) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.008 (-0.001) | 0.048 (-0.007) | 0.145 (-0.019) | 0.328 (-0.041) | 0.347 (-0.044) | 0.427 (-0.054) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.144 (-0.044) | 0.310 (-0.119) | 0.417 (-0.206) | 0.526 (-0.349) | 0.739 (-0.615) | 0.972 (-0.877) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| ambient_plus5K | mpc | T_top | 0.236 (+0.235) | 0.235 (+0.234) | 0.235 (+0.234) | 0.235 (+0.234) | 0.235 (+0.234) | 0.492 (+0.206) |
| ambient_plus5K | mpc | T_cold | 0.012 (-0.001) | 0.082 (-0.008) | 0.276 (-0.025) | 0.719 (-0.065) | 0.661 (-0.083) | 0.837 (-0.094) |
| ambient_plus5K | mpc | T_drive | 0.235 (+0.234) | 0.235 (+0.234) | 0.234 (+0.233) | 0.234 (+0.233) | 0.234 (+0.233) | 0.490 (+0.206) |
| ambient_minus5K | mpc | T_top | 0.359 (+0.358) | 0.360 (+0.359) | 0.362 (+0.360) | 0.364 (+0.361) | 0.359 (+0.358) | 0.559 (+0.323) |
| ambient_minus5K | mpc | T_cold | 0.012 (-0.001) | 0.046 (-0.004) | 0.110 (-0.011) | 0.143 (-0.020) | 0.125 (-0.022) | 0.449 (+0.074) |
| ambient_minus5K | mpc | T_drive | 0.358 (+0.357) | 0.359 (+0.358) | 0.361 (+0.359) | 0.363 (+0.360) | 0.358 (+0.357) | 0.557 (+0.322) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.146 (-0.044) | 0.144 (-0.047) | 0.141 (-0.050) | 0.138 (-0.057) | 0.133 (-0.070) | 0.470 (-0.109) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.012 (-0.001) | 0.060 (-0.009) | 0.113 (-0.019) | 0.257 (-0.042) | 0.155 (-0.015) | 0.393 (+0.085) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.145 (-0.044) | 0.143 (-0.047) | 0.141 (-0.050) | 0.137 (-0.057) | 0.132 (-0.070) | 0.468 (-0.108) |

## 5. Stage 3: ambient forecast error per horizon

Persistence (the shipped forecaster) = the last measured ambient, held over the horizon; target = the TRUE 5-min mean ambient of each future step. No other forecaster exists on main (the GRU in gru.py forecasts states, has no trained checkpoint and is not wired in), so the skill score vs persistence is 0 by definition here. NOTE: PlantSim's ambient is a deterministic sinusoid (±0.6 K, 2 h period, rig_model.ambient); any forecaster scored on it must be read with that in mind.

| Scenario | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|
| ambient_plus5K | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_plus5K | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_minus5K | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| ambient_minus5K | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| fouling_UAdrive_-30pct | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| fouling_UAdrive_-30pct | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
