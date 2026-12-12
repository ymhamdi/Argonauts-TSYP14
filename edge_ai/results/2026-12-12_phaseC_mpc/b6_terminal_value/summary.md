# edge_ai bench: B6: B5 + MPC terminal value (stored energy used up by the horizon end, priced at the horizon minimum), code b81600b (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `b81600bd78` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-12_phaseC_mpc/b6_terminal_value --policies mpc --workers 10 --cfg '{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}, "terminal_value": {"enabled": true, "price": "min"}}' --label 'B6: B5 + MPC terminal value (stored energy used up by the horizon end, priced at the horizon minimum), code b81600b'`
- Seeds: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35, s4 20:35, s5 22:40, s6 10:05, s7 10:55, s8 06:10, s9 13:35, s10 23:30
- Rig: **design-v4** — contract `edge_ai/results/2026-12-12_phaseC_mpc/b6_terminal_value/contract.design-v4.json` sha256 `5cda953c69c94ec1…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}, "terminal_value": {"enabled": true, "price": "min"}}`
- Runs: 70. Episodes ran 10 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Scenarios

| Scenario | Definition |
|---|---|
| baseline | nominal: the simulator as the stack ships it |
| ambient_plus5K | ambient +5 K at every site |
| ambient_minus5K | ambient -5 K at every site |
| noise_x2 | sensor noise x2 (every PlantSim noise sigma) |
| fouling_UAdrive_-30pct | fouling: true UA_drive ramps linearly to x0.7 over 24 h |
| priors_x0.7 | Stage 2 priors x0.7 (UA_hot, UA_leg, UA_drive, eta0, UA_cold_eff) |
| priors_x1.3 | Stage 2 priors x1.3 (UA_hot, UA_leg, UA_drive, eta0, UA_cold_eff) |

## 1. Control

| Scenario | Policy | Electricity Wh | Cost placeholder | Cost flat | In band hot % | In band cold % | Worst viol. hot / cold K | Max T_top °C | Solve median / p95 s (pooled) |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 4439 ± 3 [4437, 4441] | 0.877 ± 0.002 | 4.439 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 0.95 / 1.05 |
| ambient_plus5K | mpc | 3833 ± 5 [3829, 3837] | 0.755 ± 0.002 | 3.833 ± 0.005 | 99.9 ± 0.0 | 98.7 ± 0.0 | 3.66 / 4.77 (max over seeds) | 58.66 | 1.04 / 1.14 |
| ambient_minus5K | mpc | 5143 ± 3 [5141, 5145] | 1.018 ± 0.002 | 5.143 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.52 | 1.06 / 1.18 |
| noise_x2 | mpc | 4439 ± 3 [4437, 4441] | 0.877 ± 0.002 | 4.439 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 1.15 / 1.41 |
| fouling_UAdrive_-30pct | mpc | 3933 ± 4 [3930, 3936] | 0.777 ± 0.027 | 3.933 ± 0.004 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.56 | 1.01 / 1.16 |
| priors_x0.7 | mpc | 4439 ± 3 [4437, 4441] | 0.876 ± 0.003 | 4.439 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.52 | 0.97 / 1.18 |
| priors_x1.3 | mpc | 4440 ± 3 [4438, 4442] | 0.877 ± 0.002 | 4.440 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 0.97 / 1.09 |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0073 ± 0.0001 (0.0144) | 0.0068 ± 0.0001 (0.0140) | 0.0068 ± 0.0001 (0.0140) | 0.0069 ± 0.0001 (0.0141) | 0.0068 ± 0.0001 (0.0134) | 0.143 | 0.749 ± 0.003 | 0.948 ± 0.001 |
| ambient_plus5K | mpc | 0.0075 ± 0.0001 (0.0145) | 0.0070 ± 0.0001 (0.0141) | 0.0069 ± 0.0000 (0.0141) | 0.0071 ± 0.0001 (0.0141) | 0.0069 ± 0.0001 (0.0135) | 0.153 | 0.747 ± 0.003 | 0.948 ± 0.001 |
| ambient_minus5K | mpc | 0.0067 ± 0.0001 (0.0140) | 0.0063 ± 0.0000 (0.0138) | 0.0063 ± 0.0001 (0.0138) | 0.0065 ± 0.0001 (0.0138) | 0.0069 ± 0.0001 (0.0135) | 0.096 | 0.749 ± 0.003 | 0.948 ± 0.001 |
| noise_x2 | mpc | 0.0122 ± 0.0001 (0.0273) | 0.0118 ± 0.0001 (0.0272) | 0.0117 ± 0.0001 (0.0271) | 0.0119 ± 0.0001 (0.0272) | 0.0136 ± 0.0001 (0.0268) | 0.156 | 2.983 ± 0.010 | 0.493 ± 0.005 |
| fouling_UAdrive_-30pct | mpc | 0.0072 ± 0.0001 (0.0143) | 0.0068 ± 0.0001 (0.0140) | 0.0067 ± 0.0001 (0.0140) | 0.0071 ± 0.0000 (0.0140) | 0.0068 ± 0.0001 (0.0134) | 0.143 | 0.755 ± 0.003 | 0.949 ± 0.002 |
| priors_x0.7 | mpc | 0.0073 ± 0.0001 (0.0144) | 0.0070 ± 0.0000 (0.0141) | 0.0074 ± 0.0001 (0.0140) | 0.0106 ± 0.0001 (0.0141) | 0.0068 ± 0.0001 (0.0134) | 0.245 | 0.819 ± 0.002 | 0.947 ± 0.001 |
| priors_x1.3 | mpc | 0.0072 ± 0.0001 (0.0143) | 0.0066 ± 0.0001 (0.0140) | 0.0065 ± 0.0000 (0.0139) | 0.0081 ± 0.0001 (0.0140) | 0.0068 ± 0.0001 (0.0134) | 0.148 | 0.819 ± 0.002 | 0.947 ± 0.001 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.5 ± 0.4 %, 15.1 h | +1.2 ± 1.2 %, 15.2 h | +0.2 ± 0.1 %, 15.1 h |
| ambient_plus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.2 ± 0.4 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.4 ± 0.2 %, 0.2 h | +0.6 ± 0.3 %, 0.4 h | +0.2 ± 0.1 %, 0.4 h |
| ambient_minus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.0 ± 0.0 %, 0.0 h | +0.3 ± 0.5 %, 1.4 h | +1.0 ± 1.8 %, 15.9 h | +0.1 ± 0.2 %, 0.0 h |
| noise_x2 | mpc | -0.0 ± 0.4 %, 0.1 h | -0.3 ± 0.7 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +1.3 ± 0.9 %, 15.5 h | +2.9 ± 2.4 %, 16.6 h [2] | +0.5 ± 0.2 %, 15.2 h |
| fouling_UAdrive_-30pct | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.7 ± 0.1 %, 0.0 h | +0.5 ± 0.4 %, 15.1 h | +1.2 ± 1.2 %, 15.2 h | +0.2 ± 0.1 %, 15.1 h |
| priors_x0.7 | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 1.0 h | +0.0 ± 0.1 %, 0.0 h | +0.4 ± 0.5 %, 2.8 h | +1.0 ± 1.2 %, 12.3 h | +0.2 ± 0.1 %, 0.2 h |
| priors_x1.3 | mpc | -0.0 ± 0.2 %, 0.2 h | -0.1 ± 0.3 %, 0.8 h | +0.0 ± 0.1 %, 0.0 h | +0.6 ± 0.4 %, 15.2 h | +1.3 ± 1.1 %, 15.5 h | +0.2 ± 0.1 %, 15.2 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.005 (+0.000) | 0.007 (+0.001) | 0.009 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) |
| baseline | mpc | T_cold | 0.010 (-0.001) | 0.059 (-0.007) | 0.125 (-0.018) | 0.211 (-0.034) | 0.227 (-0.033) | 0.314 (-0.041) |
| baseline | mpc | T_drive | 0.005 (+0.000) | 0.007 (+0.001) | 0.009 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) |
| ambient_plus5K | mpc | T_top | 0.005 (+0.000) | 0.006 (-0.000) | 0.008 (-0.000) | 0.010 (-0.001) | 0.010 (-0.001) | 0.010 (-0.001) |
| ambient_plus5K | mpc | T_cold | 0.009 (-0.001) | 0.052 (-0.008) | 0.146 (-0.022) | 0.309 (-0.045) | 0.401 (-0.050) | 0.544 (-0.067) |
| ambient_plus5K | mpc | T_drive | 0.005 (+0.000) | 0.006 (-0.000) | 0.008 (-0.000) | 0.010 (-0.001) | 0.010 (-0.001) | 0.010 (-0.001) |
| ambient_minus5K | mpc | T_top | 0.005 (+0.000) | 0.007 (+0.001) | 0.010 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) |
| ambient_minus5K | mpc | T_cold | 0.009 (-0.001) | 0.048 (-0.005) | 0.086 (-0.013) | 0.138 (-0.026) | 0.160 (-0.023) | 0.212 (-0.023) |
| ambient_minus5K | mpc | T_drive | 0.005 (+0.000) | 0.007 (+0.001) | 0.010 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) |
| noise_x2 | mpc | T_top | 0.008 (+0.000) | 0.012 (+0.001) | 0.017 (+0.001) | 0.020 (+0.001) | 0.021 (+0.001) | 0.021 (+0.001) |
| noise_x2 | mpc | T_cold | 0.019 (-0.001) | 0.080 (-0.009) | 0.147 (-0.021) | 0.225 (-0.035) | 0.225 (-0.031) | 0.312 (-0.038) |
| noise_x2 | mpc | T_drive | 0.008 (+0.000) | 0.012 (+0.001) | 0.017 (+0.001) | 0.020 (+0.001) | 0.021 (+0.001) | 0.021 (+0.001) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.022 (-0.021) | 0.069 (-0.068) | 0.141 (-0.140) | 0.284 (-0.283) | 0.569 (-0.567) | 0.851 (-0.848) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.010 (-0.001) | 0.060 (-0.007) | 0.128 (-0.018) | 0.210 (-0.033) | 0.225 (-0.032) | 0.312 (-0.040) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.022 (-0.021) | 0.069 (-0.068) | 0.141 (-0.140) | 0.284 (-0.282) | 0.568 (-0.566) | 0.849 (-0.846) |
| priors_x0.7 | mpc | T_top | 0.008 (+0.002) | 0.017 (+0.004) | 0.024 (+0.007) | 0.029 (+0.008) | 0.031 (+0.009) | 0.032 (+0.009) |
| priors_x0.7 | mpc | T_cold | 0.011 (-0.001) | 0.052 (-0.007) | 0.114 (-0.017) | 0.198 (-0.032) | 0.232 (-0.033) | 0.318 (-0.042) |
| priors_x0.7 | mpc | T_drive | 0.010 (+0.002) | 0.018 (+0.005) | 0.025 (+0.007) | 0.030 (+0.008) | 0.032 (+0.009) | 0.033 (+0.010) |
| priors_x1.3 | mpc | T_top | 0.005 (-0.001) | 0.012 (-0.003) | 0.018 (-0.005) | 0.022 (-0.006) | 0.023 (-0.007) | 0.024 (-0.007) |
| priors_x1.3 | mpc | T_cold | 0.013 (-0.001) | 0.072 (-0.008) | 0.141 (-0.020) | 0.224 (-0.036) | 0.226 (-0.032) | 0.315 (-0.039) |
| priors_x1.3 | mpc | T_drive | 0.006 (-0.001) | 0.013 (-0.004) | 0.019 (-0.005) | 0.023 (-0.006) | 0.024 (-0.007) | 0.025 (-0.008) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.011 (+0.000) | 0.012 (+0.000) | 0.018 (+0.001) | 0.023 (+0.002) | 0.012 (-0.000) | 0.521 (-0.045) |
| baseline | mpc | T_cold | 0.011 (-0.001) | 0.059 (-0.006) | 0.117 (-0.014) | 0.157 (-0.028) | 0.157 (-0.028) | 0.475 (+0.087) |
| baseline | mpc | T_drive | 0.011 (+0.000) | 0.012 (+0.000) | 0.018 (+0.001) | 0.023 (+0.002) | 0.011 (-0.000) | 0.519 (-0.044) |
| ambient_plus5K | mpc | T_top | 0.011 (+0.000) | 0.012 (+0.000) | 0.019 (+0.000) | 0.028 (+0.000) | 0.011 (-0.000) | 0.483 (-0.042) |
| ambient_plus5K | mpc | T_cold | 0.010 (-0.001) | 0.047 (-0.004) | 0.123 (-0.014) | 0.196 (-0.034) | 0.188 (-0.034) | 0.481 (+0.090) |
| ambient_plus5K | mpc | T_drive | 0.011 (-0.000) | 0.012 (+0.000) | 0.019 (+0.000) | 0.028 (+0.000) | 0.011 (-0.000) | 0.481 (-0.042) |
| ambient_minus5K | mpc | T_top | 0.011 (+0.000) | 0.027 (+0.002) | 0.059 (+0.005) | 0.056 (+0.006) | 0.015 (-0.001) | 0.603 (-0.063) |
| ambient_minus5K | mpc | T_cold | 0.010 (-0.001) | 0.044 (+0.002) | 0.056 (+0.002) | 0.073 (+0.000) | 0.189 (+0.014) | 0.680 (+0.154) |
| ambient_minus5K | mpc | T_drive | 0.011 (+0.000) | 0.027 (+0.002) | 0.059 (+0.005) | 0.056 (+0.006) | 0.015 (-0.001) | 0.601 (-0.063) |
| noise_x2 | mpc | T_top | 0.013 (+0.000) | 0.014 (+0.000) | 0.019 (+0.001) | 0.024 (+0.002) | 0.014 (-0.000) | 0.521 (-0.045) |
| noise_x2 | mpc | T_cold | 0.019 (-0.001) | 0.080 (-0.008) | 0.138 (-0.017) | 0.173 (-0.031) | 0.168 (-0.031) | 0.446 (+0.079) |
| noise_x2 | mpc | T_drive | 0.013 (+0.000) | 0.014 (+0.000) | 0.019 (+0.001) | 0.024 (+0.002) | 0.014 (-0.000) | 0.519 (-0.044) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.024 (-0.021) | 0.052 (-0.023) | 0.055 (-0.024) | 0.061 (-0.024) | 0.066 (-0.025) | 0.528 (-0.070) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.011 (-0.001) | 0.061 (-0.006) | 0.120 (-0.014) | 0.160 (-0.029) | 0.159 (-0.029) | 0.472 (+0.086) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.023 (-0.021) | 0.052 (-0.023) | 0.055 (-0.024) | 0.061 (-0.024) | 0.066 (-0.025) | 0.526 (-0.070) |
| priors_x0.7 | mpc | T_top | 0.013 (+0.002) | 0.012 (+0.001) | 0.018 (+0.002) | 0.023 (+0.002) | 0.012 (-0.000) | 0.521 (-0.045) |
| priors_x0.7 | mpc | T_cold | 0.012 (-0.001) | 0.051 (-0.005) | 0.104 (-0.012) | 0.147 (-0.027) | 0.159 (-0.028) | 0.496 (+0.092) |
| priors_x0.7 | mpc | T_drive | 0.014 (+0.002) | 0.013 (+0.002) | 0.018 (+0.002) | 0.023 (+0.003) | 0.012 (+0.000) | 0.519 (-0.044) |
| priors_x1.3 | mpc | T_top | 0.011 (-0.001) | 0.012 (-0.001) | 0.018 (+0.000) | 0.025 (+0.001) | 0.012 (-0.000) | 0.521 (-0.044) |
| priors_x1.3 | mpc | T_cold | 0.014 (-0.001) | 0.072 (-0.007) | 0.131 (-0.016) | 0.167 (-0.029) | 0.153 (-0.029) | 0.456 (+0.082) |
| priors_x1.3 | mpc | T_drive | 0.012 (-0.002) | 0.012 (-0.001) | 0.018 (+0.000) | 0.024 (+0.001) | 0.012 (-0.001) | 0.519 (-0.045) |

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
| noise_x2 | Ta1 | MAE 0.054 / RMSE 0.063 | MAE 0.247 / RMSE 0.275 | MAE 0.505 / RMSE 0.561 | MAE 0.763 / RMSE 0.847 | MAE 0.053 / RMSE 0.062 | MAE 0.763 / RMSE 0.847 |
| noise_x2 | Ta2 | MAE 0.054 / RMSE 0.063 | MAE 0.247 / RMSE 0.275 | MAE 0.504 / RMSE 0.560 | MAE 0.763 / RMSE 0.847 | MAE 0.052 / RMSE 0.061 | MAE 0.763 / RMSE 0.847 |
| fouling_UAdrive_-30pct | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| fouling_UAdrive_-30pct | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| priors_x0.7 | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| priors_x0.7 | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| priors_x1.3 | Ta1 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.505 / RMSE 0.561 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |
| priors_x1.3 | Ta2 | MAE 0.052 / RMSE 0.058 | MAE 0.247 / RMSE 0.274 | MAE 0.503 / RMSE 0.559 | MAE 0.762 / RMSE 0.846 | MAE 0.049 / RMSE 0.056 | MAE 0.762 / RMSE 0.846 |

## 6. Descaling alert (opt-in health monitor): detection and false alarms

A raise in a scenario without fouling is a false alarm. Delay = first raise minus the time the TRUE UA_drive drop reached 15 % (the alert threshold).

| Scenario | Policy | Runs with a raise / runs | Raises per 24 h | First raise h | True drop at raise % | Delay after 15 % h |
|---|---|---|---|---|---|---|
| ambient_minus5K | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| ambient_plus5K | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| baseline | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| fouling_UAdrive_-30pct | mpc | 10 / 10 | 1.00 | 17.5 ± 0.0 | 21.9 ± 0.0 | 5.5 ± 0.0 |
| noise_x2 | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| priors_x0.7 | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |
| priors_x1.3 | mpc | 0 / 10 | 0.00 | n/a | n/a | n/a |

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
