# edge_ai bench: B1b: B1 + UA_drive forgetting 0.95 (opt-in) (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `2e7502f855` on `HEAD`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-12_phaseB/b1b_drive_lam --policies mpc --workers 10 --cfg '{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95}}' --label 'B1b: B1 + UA_drive forgetting 0.95 (opt-in)'`
- Seeds: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35, s4 20:35, s5 22:40, s6 10:05, s7 10:55, s8 06:10, s9 13:35, s10 23:30
- Rig: **design-v4** — contract `edge_ai/results/2026-12-12_phaseB/b1b_drive_lam/contract.design-v4.json` sha256 `5cda953c69c94ec1…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95}}`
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
| baseline | mpc | 4490 ± 3 [4488, 4492] | 0.887 ± 0.002 | 4.490 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 1.85 / 2.76 |
| ambient_plus5K | mpc | 3883 ± 4 [3881, 3886] | 0.765 ± 0.002 | 3.883 ± 0.004 | 99.9 ± 0.0 | 98.7 ± 0.0 | 3.66 / 4.77 (max over seeds) | 58.66 | 2.13 / 3.06 |
| ambient_minus5K | mpc | 5194 ± 3 [5192, 5196] | 1.028 ± 0.002 | 5.194 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.52 | 2.19 / 3.32 |
| noise_x2 | mpc | 4490 ± 3 [4488, 4492] | 0.887 ± 0.002 | 4.490 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 2.18 / 3.05 |
| fouling_UAdrive_-30pct | mpc | 3977 ± 4 [3974, 3980] | 0.786 ± 0.027 | 3.977 ± 0.004 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.56 | 1.99 / 3.01 |
| priors_x0.7 | mpc | 4490 ± 3 [4488, 4492] | 0.887 ± 0.002 | 4.490 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.52 | 2.09 / 3.04 |
| priors_x1.3 | mpc | 4491 ± 3 [4489, 4493] | 0.888 ± 0.002 | 4.491 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.53 | 2.07 / 2.97 |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0078 ± 0.0001 (0.0143) | 0.0074 ± 0.0001 (0.0140) | 0.0073 ± 0.0001 (0.0139) | 0.0075 ± 0.0001 (0.0140) | 0.0074 ± 0.0001 (0.0134) | 0.138 | 0.050 ± 0.000 | 0.006 ± 0.000 |
| ambient_plus5K | mpc | 0.0081 ± 0.0001 (0.0144) | 0.0076 ± 0.0001 (0.0141) | 0.0075 ± 0.0000 (0.0140) | 0.0076 ± 0.0000 (0.0141) | 0.0075 ± 0.0001 (0.0135) | 0.153 | 0.050 ± 0.000 | 0.005 ± 0.000 |
| ambient_minus5K | mpc | 0.0073 ± 0.0001 (0.0140) | 0.0070 ± 0.0000 (0.0138) | 0.0069 ± 0.0000 (0.0137) | 0.0071 ± 0.0001 (0.0138) | 0.0075 ± 0.0001 (0.0135) | 0.101 | 0.050 ± 0.000 | 0.006 ± 0.000 |
| noise_x2 | mpc | 0.0135 ± 0.0001 (0.0273) | 0.0132 ± 0.0001 (0.0272) | 0.0131 ± 0.0001 (0.0271) | 0.0132 ± 0.0001 (0.0271) | 0.0147 ± 0.0001 (0.0268) | 0.150 | 0.200 ± 0.001 | 0.525 ± 0.004 |
| fouling_UAdrive_-30pct | mpc | 0.0078 ± 0.0001 (0.0143) | 0.0073 ± 0.0001 (0.0140) | 0.0073 ± 0.0001 (0.0139) | 0.0076 ± 0.0000 (0.0140) | 0.0074 ± 0.0001 (0.0134) | 0.138 | 0.050 ± 0.000 | 0.006 ± 0.000 |
| priors_x0.7 | mpc | 0.0079 ± 0.0001 (0.0144) | 0.0075 ± 0.0000 (0.0140) | 0.0077 ± 0.0001 (0.0140) | 0.0102 ± 0.0001 (0.0141) | 0.0074 ± 0.0001 (0.0134) | 0.220 | 0.054 ± 0.000 | 0.006 ± 0.000 |
| priors_x1.3 | mpc | 0.0077 ± 0.0001 (0.0142) | 0.0072 ± 0.0001 (0.0139) | 0.0071 ± 0.0000 (0.0139) | 0.0081 ± 0.0001 (0.0139) | 0.0074 ± 0.0001 (0.0134) | 0.121 | 0.054 ± 0.000 | 0.006 ± 0.000 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| ambient_plus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.2 ± 0.4 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +0.5 ± 0.6 %, 0.2 h | +0.7 ± 0.8 %, 1.9 h | +0.4 ± 0.5 %, 0.4 h |
| ambient_minus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.0 ± 0.0 %, 0.0 h | +0.6 ± 1.0 %, 18.0 h | +1.7 ± 2.9 %, 20.4 h [1] | +0.4 ± 0.6 %, 0.1 h |
| noise_x2 | mpc | -0.1 ± 0.4 %, 0.1 h | -0.3 ± 0.6 %, 0.0 h | +0.0 ± 0.1 %, 0.0 h | +2.2 ± 2.1 %, 20.4 h [1] | +4.1 ± 3.7 %, 23.5 h [3] | +1.3 ± 1.5 %, 19.4 h |
| fouling_UAdrive_-30pct | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +0.7 ± 0.1 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| priors_x0.7 | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 1.0 h | +0.0 ± 0.1 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| priors_x1.3 | mpc | -0.0 ± 0.2 %, 0.2 h | -0.1 ± 0.3 %, 0.8 h | +0.0 ± 0.1 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.005 (+0.000) | 0.007 (+0.001) | 0.009 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) |
| baseline | mpc | T_cold | 0.014 (-0.001) | 0.075 (-0.008) | 0.145 (-0.020) | 0.227 (-0.036) | 0.232 (-0.034) | 0.315 (-0.039) |
| baseline | mpc | T_drive | 0.005 (+0.000) | 0.007 (+0.001) | 0.009 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) | 0.011 (+0.001) |
| ambient_plus5K | mpc | T_top | 0.005 (+0.000) | 0.006 (+0.000) | 0.008 (-0.000) | 0.010 (-0.000) | 0.010 (-0.000) | 0.010 (-0.000) |
| ambient_plus5K | mpc | T_cold | 0.009 (-0.001) | 0.052 (-0.008) | 0.147 (-0.022) | 0.307 (-0.044) | 0.396 (-0.050) | 0.537 (-0.066) |
| ambient_plus5K | mpc | T_drive | 0.005 (+0.000) | 0.006 (+0.000) | 0.008 (-0.000) | 0.010 (-0.000) | 0.010 (-0.000) | 0.010 (-0.000) |
| ambient_minus5K | mpc | T_top | 0.005 (+0.000) | 0.007 (+0.000) | 0.010 (+0.001) | 0.011 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) |
| ambient_minus5K | mpc | T_cold | 0.011 (-0.001) | 0.057 (-0.006) | 0.100 (-0.014) | 0.154 (-0.029) | 0.170 (-0.025) | 0.220 (-0.024) |
| ambient_minus5K | mpc | T_drive | 0.005 (+0.000) | 0.007 (+0.000) | 0.010 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) | 0.012 (+0.001) |
| noise_x2 | mpc | T_top | 0.008 (+0.001) | 0.012 (+0.001) | 0.017 (+0.001) | 0.020 (+0.001) | 0.021 (+0.001) | 0.021 (+0.001) |
| noise_x2 | mpc | T_cold | 0.021 (-0.002) | 0.086 (-0.009) | 0.153 (-0.022) | 0.234 (-0.037) | 0.233 (-0.033) | 0.318 (-0.038) |
| noise_x2 | mpc | T_drive | 0.008 (+0.001) | 0.012 (+0.001) | 0.017 (+0.001) | 0.021 (+0.001) | 0.021 (+0.001) | 0.021 (+0.001) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.022 (-0.021) | 0.070 (-0.069) | 0.143 (-0.141) | 0.288 (-0.286) | 0.576 (-0.574) | 0.861 (-0.859) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.014 (-0.001) | 0.075 (-0.008) | 0.145 (-0.020) | 0.227 (-0.036) | 0.232 (-0.034) | 0.315 (-0.039) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.022 (-0.021) | 0.070 (-0.069) | 0.142 (-0.141) | 0.287 (-0.286) | 0.575 (-0.573) | 0.859 (-0.857) |
| priors_x0.7 | mpc | T_top | 0.008 (+0.002) | 0.017 (+0.005) | 0.024 (+0.007) | 0.029 (+0.008) | 0.031 (+0.009) | 0.032 (+0.009) |
| priors_x0.7 | mpc | T_cold | 0.015 (-0.001) | 0.067 (-0.008) | 0.131 (-0.019) | 0.214 (-0.035) | 0.240 (-0.035) | 0.326 (-0.042) |
| priors_x0.7 | mpc | T_drive | 0.010 (+0.002) | 0.018 (+0.005) | 0.025 (+0.007) | 0.031 (+0.009) | 0.032 (+0.009) | 0.033 (+0.010) |
| priors_x1.3 | mpc | T_top | 0.005 (-0.001) | 0.012 (-0.003) | 0.018 (-0.005) | 0.022 (-0.006) | 0.023 (-0.007) | 0.024 (-0.007) |
| priors_x1.3 | mpc | T_cold | 0.016 (-0.001) | 0.081 (-0.009) | 0.150 (-0.021) | 0.233 (-0.037) | 0.233 (-0.033) | 0.318 (-0.039) |
| priors_x1.3 | mpc | T_drive | 0.007 (-0.001) | 0.013 (-0.004) | 0.019 (-0.005) | 0.023 (-0.006) | 0.025 (-0.007) | 0.025 (-0.008) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.011 (+0.000) | 0.013 (+0.000) | 0.017 (+0.001) | 0.021 (+0.001) | 0.012 (-0.000) | 0.498 (-0.042) |
| baseline | mpc | T_cold | 0.015 (-0.001) | 0.074 (-0.007) | 0.133 (-0.016) | 0.167 (-0.030) | 0.158 (-0.029) | 0.448 (+0.080) |
| baseline | mpc | T_drive | 0.011 (+0.000) | 0.013 (+0.000) | 0.016 (+0.001) | 0.020 (+0.001) | 0.012 (-0.000) | 0.495 (-0.042) |
| ambient_plus5K | mpc | T_top | 0.011 (+0.000) | 0.012 (+0.000) | 0.019 (+0.000) | 0.028 (+0.000) | 0.011 (-0.000) | 0.460 (-0.039) |
| ambient_plus5K | mpc | T_cold | 0.010 (-0.001) | 0.043 (-0.005) | 0.126 (-0.015) | 0.208 (-0.036) | 0.197 (-0.036) | 0.467 (+0.086) |
| ambient_plus5K | mpc | T_drive | 0.011 (+0.000) | 0.012 (+0.000) | 0.019 (+0.000) | 0.028 (+0.000) | 0.011 (-0.000) | 0.458 (-0.039) |
| ambient_minus5K | mpc | T_top | 0.011 (+0.000) | 0.021 (+0.002) | 0.052 (+0.005) | 0.050 (+0.005) | 0.012 (-0.000) | 0.574 (-0.059) |
| ambient_minus5K | mpc | T_cold | 0.011 (-0.001) | 0.048 (+0.002) | 0.060 (+0.002) | 0.076 (+0.002) | 0.176 (+0.013) | 0.678 (+0.153) |
| ambient_minus5K | mpc | T_drive | 0.011 (+0.000) | 0.021 (+0.002) | 0.052 (+0.005) | 0.050 (+0.005) | 0.012 (-0.000) | 0.572 (-0.059) |
| noise_x2 | mpc | T_top | 0.013 (+0.000) | 0.015 (+0.000) | 0.018 (+0.001) | 0.022 (+0.001) | 0.015 (-0.000) | 0.498 (-0.042) |
| noise_x2 | mpc | T_cold | 0.021 (-0.002) | 0.087 (-0.008) | 0.142 (-0.018) | 0.174 (-0.031) | 0.163 (-0.029) | 0.439 (+0.077) |
| noise_x2 | mpc | T_drive | 0.013 (+0.000) | 0.015 (+0.000) | 0.018 (+0.001) | 0.022 (+0.001) | 0.015 (-0.000) | 0.496 (-0.042) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.024 (-0.021) | 0.056 (-0.024) | 0.057 (-0.024) | 0.061 (-0.024) | 0.071 (-0.026) | 0.508 (-0.067) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.015 (-0.001) | 0.074 (-0.007) | 0.133 (-0.016) | 0.167 (-0.030) | 0.158 (-0.029) | 0.448 (+0.080) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.024 (-0.021) | 0.055 (-0.024) | 0.057 (-0.024) | 0.061 (-0.024) | 0.070 (-0.026) | 0.506 (-0.067) |
| priors_x0.7 | mpc | T_top | 0.013 (+0.002) | 0.014 (+0.001) | 0.017 (+0.001) | 0.021 (+0.001) | 0.012 (-0.000) | 0.498 (-0.042) |
| priors_x0.7 | mpc | T_cold | 0.015 (-0.001) | 0.066 (-0.006) | 0.120 (-0.014) | 0.157 (-0.028) | 0.161 (-0.028) | 0.469 (+0.085) |
| priors_x0.7 | mpc | T_drive | 0.014 (+0.002) | 0.014 (+0.002) | 0.017 (+0.002) | 0.020 (+0.002) | 0.012 (+0.000) | 0.495 (-0.042) |
| priors_x1.3 | mpc | T_top | 0.011 (-0.001) | 0.013 (-0.001) | 0.017 (+0.000) | 0.022 (+0.001) | 0.012 (-0.000) | 0.498 (-0.042) |
| priors_x1.3 | mpc | T_cold | 0.016 (-0.001) | 0.080 (-0.008) | 0.137 (-0.017) | 0.169 (-0.029) | 0.149 (-0.027) | 0.445 (+0.079) |
| priors_x1.3 | mpc | T_drive | 0.012 (-0.002) | 0.013 (-0.001) | 0.017 (-0.000) | 0.022 (+0.000) | 0.012 (-0.001) | 0.495 (-0.043) |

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

## Files

- `summary.json`: every aggregate (mean, std, 95 % CI, min, median, max and the per-seed values), provenance, scenario definitions, commands, seeds and start times.
- `runs/<scenario>__<policy>__s<seed>.json`: one episode each (all metrics, the Stage 2 trajectory every 5 min, the 5-min ambient series for offline forecaster scoring).
- `meta.json`: the invocations (command, start, wall time).
