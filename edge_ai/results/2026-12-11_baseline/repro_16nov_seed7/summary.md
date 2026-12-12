# edge_ai bench: 16 Nov setting: design rig, seed 7, 2026-11-16 00:00 UTC (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `4fa21a38cd` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline/repro_16nov_seed7 --rig design-v4 --start fixed --seed-list 7 --scenarios baseline --policies mpc,fixed --workers 2 --label 16 Nov setting: design rig, seed 7, 2026-11-16 00:00 UTC`
- Seeds: 7 (1). Seed = PlantSim sensor-noise stream; every run starts 2026-11-16 00:00 UTC.
- Start times (UTC): s7 00:00
- Rig: **design-v4** — contract `edge_ai\results\2026-12-11_baseline\repro_16nov_seed7\contract.design-v4.json` sha256 `5cda953c69c94ec1…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{}` (none: the shipped defaults)
- Runs: 2. Episodes ran 2 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Scenarios

| Scenario | Definition |
|---|---|
| baseline | nominal: the simulator as the stack ships it |

## 1. Control

| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 4463 ± 0 | 0.883 ± 0.000 | 4.463 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.33 | 0.77 / 0.86 |
| baseline | fixed | 5645 ± 0 | 1.129 ± 0.000 | 5.645 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.00 | – |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|
| baseline | -1182 ± 0 | -20.9 ± 0.0 | -20.9 / -20.9 / -20.9 | -21.7 ± 0.0 | -20.9 ± 0.0 | 0.0 ± 0.0 |

Baseline, MPC vs fixed per seed (%): s7 -20.9

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0080 ± 0.0000 (0.0143) | 0.0073 ± 0.0000 (0.0140) | 0.0079 ± 0.0000 (0.0140) | 0.0153 ± 0.0000 (0.0141) | 0.0074 ± 0.0000 (0.0134) | 0.141 | 0.075 ± 0.000 | 0.040 ± 0.000 |
| baseline | fixed | 0.0065 ± 0.0000 (0.0134) | 0.0063 ± 0.0000 (0.0135) | 0.0071 ± 0.0000 (0.0134) | 0.0182 ± 0.0000 (0.0135) | 0.0073 ± 0.0000 (0.0134) | 0.043 | 0.091 ± 0.000 | 0.084 ± 0.000 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | -0.2 ± 0.0 %, 0.1 h | -0.1 ± 0.0 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.8 ± 0.0 %, 9.5 h | +1.0 ± 0.0 %, 23.9 h | +0.7 ± 0.0 %, 9.4 h |
| baseline | fixed | -0.2 ± 0.0 %, 0.1 h | -0.1 ± 0.0 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | -1.0 ± 0.0 %, 0.8 h | +1.0 ± 0.0 %, 0.7 h | -2.0 ± 0.0 %, 1.0 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.158 (+0.158) | 0.404 (+0.404) | 0.603 (+0.603) | 0.739 (+0.739) | 0.775 (+0.775) | 0.777 (+0.776) |
| baseline | mpc | T_cold | 0.009 (-0.001) | 0.051 (-0.006) | 0.114 (-0.016) | 0.208 (-0.032) | 0.241 (-0.037) | 0.349 (-0.051) |
| baseline | mpc | T_drive | 0.157 (+0.157) | 0.403 (+0.403) | 0.602 (+0.602) | 0.738 (+0.737) | 0.773 (+0.773) | 0.775 (+0.775) |
| baseline | fixed | T_top | 0.203 (+0.203) | 0.521 (+0.520) | 0.777 (+0.777) | 0.952 (+0.952) | 0.999 (+0.998) | 1.000 (+1.000) |
| baseline | fixed | T_cold | 0.007 (-0.000) | 0.011 (-0.000) | 0.031 (-0.000) | 0.090 (+0.000) | 0.116 (-0.000) | 0.157 (-0.001) |
| baseline | fixed | T_drive | 0.203 (+0.203) | 0.519 (+0.519) | 0.775 (+0.775) | 0.950 (+0.950) | 0.996 (+0.996) | 0.998 (+0.998) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.158 (+0.158) | 0.158 (+0.158) | 0.158 (+0.158) | 0.158 (+0.157) | 0.158 (+0.158) | 0.565 (+0.109) |
| baseline | mpc | T_cold | 0.010 (-0.001) | 0.052 (-0.006) | 0.109 (-0.014) | 0.156 (-0.029) | 0.160 (-0.031) | 0.562 (+0.107) |
| baseline | mpc | T_drive | 0.158 (+0.157) | 0.158 (+0.158) | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.563 (+0.109) |

## 5. Stage 3: ambient forecast error per horizon

Persistence (the shipped forecaster) = the last measured ambient, held over the horizon; target = the TRUE 5-min mean ambient of each future step. No other forecaster exists on main (the GRU in gru.py forecasts states, has no trained checkpoint and is not wired in), so the skill score vs persistence is 0 by definition here. NOTE: PlantSim's ambient is a deterministic sinusoid (±0.6 K, 2 h period, rig_model.ambient); any forecaster scored on it must be read with that in mind.

| Scenario | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|
| baseline | Ta1 | MAE 0.052 / RMSE 0.059 | MAE 0.245 / RMSE 0.273 | MAE 0.499 / RMSE 0.555 | MAE 0.760 / RMSE 0.844 | MAE 0.049 / RMSE 0.056 | MAE 0.760 / RMSE 0.844 |
| baseline | Ta2 | MAE 0.052 / RMSE 0.059 | MAE 0.249 / RMSE 0.276 | MAE 0.509 / RMSE 0.564 | MAE 0.761 / RMSE 0.845 | MAE 0.049 / RMSE 0.055 | MAE 0.762 / RMSE 0.845 |

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
