# edge_ai bench: today's contract as is (prototype sizes), baseline, 10 seeds (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `4fa21a38cd` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline/contract_rig --rig contract --scenarios baseline --policies mpc,fixed,thermostat --workers 4 --label today's contract as is (prototype sizes), baseline, 10 seeds`
- Seeds: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35, s4 20:35, s5 22:40, s6 10:05, s7 10:55, s8 06:10, s9 13:35, s10 23:30
- Rig: **contract** — contract `contract\site.example.json` sha256 `851868c59d2ee430…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{}` (none: the shipped defaults)
- Runs: 30. Episodes ran 4 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Scenarios

| Scenario | Definition |
|---|---|
| baseline | nominal: the simulator as the stack ships it |

## 1. Control

| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 4446 ± 0 [4446, 4447] | 0.885 ± 0.001 | 4.446 ± 0.000 | 100.0 ± 0.0 | 97.9 ± 0.1 | 0.00 / 7.00 (max over seeds) | 54.17 | 0.79 / 0.98 |
| baseline | fixed | 5438 ± 0 [5438, 5438] | 1.088 ± 0.000 | 5.438 ± 0.000 | 100.0 ± 0.0 | 0.0 ± 0.0 | 0.00 / 7.07 (max over seeds) | 54.10 | – |
| baseline | thermostat | 5234 ± 1 [5233, 5234] | 1.047 ± 0.000 | 5.234 ± 0.001 | 100.0 ± 0.0 | 0.0 ± 0.0 | 0.00 / 7.03 (max over seeds) | 54.06 | – |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|
| baseline | -992 ± 0 [-992, -992] | -18.2 ± 0.0 [-18.2, -18.2] | -18.2 / -18.2 / -18.2 | -18.6 ± 0.0 [-18.6, -18.6] | -18.2 ± 0.0 [-18.2, -18.2] | 97.9 ± 0.1 |

### MPC vs the local_fallback thermostat (no AI), paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | ΔIn band hot (pts) | ΔIn band cold (pts) |
|---|---|---|---|---|
| baseline | -787 ± 0 [-788, -787] | -15.0 ± 0.0 [-15.0, -15.0] | 0.0 ± 0.0 | 97.9 ± 0.1 |

Baseline, MPC vs fixed per seed (%): s1 -18.2, s2 -18.2, s3 -18.2, s4 -18.2, s5 -18.2, s6 -18.2, s7 -18.2, s8 -18.2, s9 -18.2, s10 -18.2

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0078 ± 0.0001 (0.0145) | 0.0076 ± 0.0001 (0.0142) | 0.0106 ± 0.0001 (0.0141) | 0.0230 ± 0.0001 (0.0142) | 0.0075 ± 0.0001 (0.0135) | 0.151 | 0.122 ± 0.001 | 0.217 ± 0.004 |
| baseline | fixed | 0.0064 ± 0.0000 (0.0134) | 0.0063 ± 0.0000 (0.0135) | 0.0116 ± 0.0001 (0.0134) | 0.0288 ± 0.0001 (0.0134) | 0.0074 ± 0.0001 (0.0134) | 0.057 | 0.171 ± 0.001 | 0.474 ± 0.006 |
| baseline | thermostat | 0.0771 ± 0.0022 (0.1238) | 0.0467 ± 0.0025 (0.0516) | 0.0588 ± 0.0016 (0.0605) | 0.0726 ± 0.0031 (0.0767) | 0.0074 ± 0.0001 (0.0134) | 0.179 | 0.903 ± 0.121 | 0.584 ± 0.152 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.9 ± 0.5 %, 0.0 h | +1.1 ± 0.6 %, 0.6 h | +0.9 ± 0.6 %, 0.2 h |
| baseline | fixed | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.2 %, 0.0 h | +0.0 ± 0.2 %, 0.0 h | +0.1 ± 0.2 %, 0.0 h |
| baseline | thermostat | +2.9 ± 41.1 %, – [10] | +0.0 ± 0.6 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.2 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.1 ± 0.2 %, 0.2 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.296 (+0.296) | 0.598 (+0.598) | 0.733 (+0.732) | 0.768 (+0.768) | 0.770 (+0.770) | 0.770 (+0.770) |
| baseline | mpc | T_cold | 0.008 (-0.001) | 0.048 (-0.007) | 0.145 (-0.019) | 0.328 (-0.041) | 0.347 (-0.044) | 0.427 (-0.054) |
| baseline | mpc | T_drive | 0.296 (+0.296) | 0.597 (+0.597) | 0.731 (+0.731) | 0.767 (+0.766) | 0.768 (+0.768) | 0.768 (+0.768) |
| baseline | fixed | T_top | 0.384 (+0.384) | 0.776 (+0.776) | 0.951 (+0.951) | 0.997 (+0.997) | 0.999 (+0.999) | 0.999 (+0.999) |
| baseline | fixed | T_cold | 0.007 (-0.000) | 0.008 (-0.000) | 0.021 (-0.000) | 0.053 (-0.000) | 0.045 (+0.000) | 0.062 (-0.000) |
| baseline | fixed | T_drive | 0.383 (+0.383) | 0.775 (+0.775) | 0.948 (+0.948) | 0.995 (+0.995) | 0.997 (+0.997) | 0.997 (+0.997) |
| baseline | thermostat | T_top | 0.847 (+0.323) | 1.384 (+0.645) | 1.629 (+0.802) | 1.699 (+0.850) | 1.710 (+0.849) | 1.720 (+0.851) |
| baseline | thermostat | T_cold | 0.007 (-0.000) | 0.018 (-0.002) | 0.058 (-0.007) | 0.152 (-0.018) | 0.178 (-0.032) | 0.229 (-0.040) |
| baseline | thermostat | T_drive | 0.826 (+0.323) | 1.366 (+0.644) | 1.612 (+0.800) | 1.683 (+0.848) | 1.695 (+0.848) | 1.707 (+0.849) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.297 (+0.296) | 0.297 (+0.296) | 0.297 (+0.296) | 0.297 (+0.296) | 0.296 (+0.296) | 0.522 (+0.268) |
| baseline | mpc | T_cold | 0.012 (-0.001) | 0.051 (-0.008) | 0.108 (-0.018) | 0.254 (-0.041) | 0.164 (-0.017) | 0.394 (+0.085) |
| baseline | mpc | T_drive | 0.296 (+0.295) | 0.296 (+0.295) | 0.296 (+0.295) | 0.296 (+0.295) | 0.296 (+0.295) | 0.520 (+0.268) |

## 5. Stage 3: ambient forecast error per horizon

Persistence (the shipped forecaster) = the last measured ambient, held over the horizon; target = the TRUE 5-min mean ambient of each future step. No other forecaster exists on main (the GRU in gru.py forecasts states, has no trained checkpoint and is not wired in), so the skill score vs persistence is 0 by definition here. NOTE: PlantSim's ambient is a deterministic sinusoid (±0.6 K, 2 h period, rig_model.ambient); any forecaster scored on it must be read with that in mind.

| Scenario | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|
| baseline | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| baseline | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
