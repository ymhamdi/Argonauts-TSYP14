# edge_ai bench: screen: B5 + terminal value priced at the horizon MEAN (load-shifting variant), code b81600b (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `b81600bd78` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-12_phaseC_mpc/screen_mean_price --policies mpc --scenarios baseline --seed-list 1,2,3 --workers 3 --cfg '{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}, "terminal_value": {"enabled": true, "price": "mean"}}' --label 'screen: B5 + terminal value priced at the horizon MEAN (load-shifting variant), code b81600b'`
- Seeds: 1, 2, 3 (3). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35
- Rig: **design-v4** — contract `edge_ai/results/2026-12-12_phaseC_mpc/screen_mean_price/contract.design-v4.json` sha256 `5cda953c69c94ec1…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}, "terminal_value": {"enabled": true, "price": "mean"}}`
- Runs: 3. Episodes ran 3 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Scenarios

| Scenario | Definition |
|---|---|
| baseline | nominal: the simulator as the stack ships it |

## 1. Control

| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 4438 ± 1 [4437, 4439] | 0.877 ± 0.003 | 4.438 ± 0.001 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 1.13 / 1.41 |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0074 ± 0.0001 (0.0144) | 0.0068 ± 0.0001 (0.0140) | 0.0068 ± 0.0000 (0.0140) | 0.0070 ± 0.0001 (0.0141) | 0.0069 ± 0.0001 (0.0135) | 0.130 | 0.746 ± 0.000 | 0.948 ± 0.002 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | +0.2 ± 0.0 %, 0.1 h | -0.3 ± 0.2 %, 0.0 h | -0.0 ± 0.1 %, 0.0 h | +0.9 ± 0.5 %, 17.2 h | +2.2 ± 1.3 %, 17.7 h | +0.3 ± 0.1 %, 17.2 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.005 (+0.001) | 0.007 (+0.001) | 0.010 (+0.002) | 0.012 (+0.002) | 0.012 (+0.003) | 0.012 (+0.002) |
| baseline | mpc | T_cold | 0.011 (-0.001) | 0.067 (-0.008) | 0.140 (-0.020) | 0.223 (-0.037) | 0.228 (-0.027) | 0.308 (-0.030) |
| baseline | mpc | T_drive | 0.005 (+0.001) | 0.008 (+0.002) | 0.010 (+0.002) | 0.012 (+0.002) | 0.012 (+0.003) | 0.013 (+0.003) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.011 (+0.001) | 0.012 (+0.000) | 0.016 (+0.001) | 0.022 (+0.002) | 0.011 (+0.000) | 1.852 (+0.448) |
| baseline | mpc | T_cold | 0.012 (-0.001) | 0.067 (-0.007) | 0.132 (-0.016) | 0.175 (-0.033) | 0.152 (-0.028) | 1.296 (-0.336) |
| baseline | mpc | T_drive | 0.011 (+0.001) | 0.012 (+0.000) | 0.016 (+0.001) | 0.021 (+0.002) | 0.011 (+0.000) | 1.847 (+0.447) |

## 5. Stage 3: ambient forecast error per horizon

Persistence (the shipped forecaster) = the last measured ambient, held over the horizon; target = the TRUE 5-min mean ambient of each future step. No other forecaster exists on main (the GRU in gru.py forecasts states, has no trained checkpoint and is not wired in), so the skill score vs persistence is 0 by definition here. NOTE: PlantSim's ambient is a deterministic sinusoid (±0.6 K, 2 h period, rig_model.ambient); any forecaster scored on it must be read with that in mind.

| Scenario | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|
| baseline | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.248 / RMSE 0.275 | MAE 0.507 / RMSE 0.562 | MAE 0.762 / RMSE 0.846 | MAE 0.050 / RMSE 0.056 | MAE 0.762 / RMSE 0.847 |
| baseline | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.246 / RMSE 0.274 | MAE 0.502 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |

## 6. Descaling alert (opt-in health monitor): detection and false alarms

A raise in a scenario without fouling is a false alarm. Delay = first raise minus the time the TRUE UA_drive drop reached 15 % (the alert threshold).

| Scenario | Policy | Runs with a raise / runs | Raises per 24 h | First raise h | True drop at raise % | Delay after 15 % h |
|---|---|---|---|---|---|---|
| baseline | mpc | 0 / 3 | 0.00 | n/a | n/a | n/a |

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
