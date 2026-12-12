# edge_ai bench: Phase A baseline, shipped defaults (SIMULATED)

**Every number below is SIMULATED** on the stack's `PlantSim` (security/tools/sim_nodes.py, unmodified, files identical to `origin/main`: **True**). None of it is rig or field data.

- Commit `4fa21a38cd` on `ai/upgrade-dec12`; planner code/settings uncommitted: **False**. planner.json sha256 `d5ccf418ebd6df6b…`.
- Command: `python edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline --workers 6 --label 'Phase A baseline, shipped defaults'`
- Seeds: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 (10). Seed = PlantSim sensor-noise stream + start time (a random 5-min slot of 2026-11-16, UTC, drawn from the seed).
- Start times (UTC): s1 15:10, s2 16:35, s3 08:35, s4 20:35, s5 22:40, s6 10:05, s7 10:55, s8 06:10, s9 13:35, s10 23:30
- Rig: **design-v4** — contract `edge_ai\results\2026-12-11_baseline\contract.design-v4.json` sha256 `5cda953c69c94ec1…` (source contract/site.example.json sha256 `851868c59d2ee430…`, not modified).
- 24 h per episode, 1 s physics, 5 s windows, a decision every 300 s; the keeper is EMULATED (edge_ai.harness.KeeperEmulation).
- Tariff: **PLACEHOLDER - not a STEG tariff**; flat reference: FLAT reference tariff (1 per kWh) - shows how much of a saving comes only from the tariff's shape.
- Planner overrides: `{}` (none: the shipped defaults)
- Runs: 210. Episodes ran 6 at a time on 20 logical CPUs: solve times below are measured UNDER THAT CONTENTION (the single-run harness is the reference for solve time).
- Statistics: mean ± sample std over seeds, [95 % CI of the mean, Student t]. Paired differences use the same seed (same noise stream, start time and physics) for both policies.

Policies: **mpc** = the planner (Stage 1 KF + Stage 2 RLS + Stage 3 persistence + MILP MPC), **fixed** = rig_model.DEMO_PLAN every 5 min (the harness's baseline), **thermostat** = no planner: one setpoint at the start, then the STM32s time out (60 s) into the firmware's local_fallback thermostat (the design without the AI).

## Findings (written after the runs; every number is in summary.json or the files named)

**What this baseline is.** The planner as shipped on main (`4fa21a3`, tag `demo-freeze-dec12`).
It runs on the design rig of the 16 Nov results. Every number is SIMULATED (PlantSim).

**1. The 16 Nov result reproduces exactly, and so does the harness.**
- `repro_16nov_seed7/` is the 16 Nov setting: design rig, seed 7, 2026-11-16 00:00 UTC. It gives:

  | Policy | Electricity Wh | heater / pump_1 / chiller / pump_2 Wh | Cost, placeholder |
  |---|---|---|---|
  | fixed | 5645 | 5184 / 86 / 288 / 86 | 1.129 |
  | MPC | 4463 | 3999 / 86 / 291 / 86 | 0.883 |

  The 2026-11-16_v4 summary has the same values.
- `crosscheck_vs_harness/crosscheck.json` checks the bench's control loop against the
  harness on the contract as it is (seed 7, 00:00). 41 of 41 fixed-plan values and 45 of 45
  MPC values are identical (`harness_default/`).

**2. The −21 % holds across seeds, and that says little about real-world variability.**
- MPC vs the fixed plan, paired over 10 seeds: **−20.9 ± 0.0 %**, 95 % CI [−21.0, −20.9]. Per seed
  it ranges from −21.0 to −20.8 %.
- The spread is this small because PlantSim is deterministic apart from its sensor noise and
  the start slot the seed draws.
- So this shows the result is not a one-seed accident. It is NOT evidence of robustness to
  weather, load, sensor bias or model mismatch on a real rig.

**3. Against the fair reference the saving is −16.5 %, not −21 %.**
- The fixed plan (rig_model.DEMO_PLAN) is a hand-set demo plan.
- Without the AI, the STM32 firmware runs its own `local_fallback` thermostat (policy
  `thermostat`). The MPC saves **−16.5 ± 0.1 %** against it (paired, 10 seeds), and keeps the
  same 100 % time in band.
- Slides should state both numbers and say which baseline each is against.

**4. Tariff.**
- Under the labelled placeholder tariff the cost saving is −21.9 ± 0.2 %. Under the flat
  reference it is −20.9 %.
- So almost all of the saving is energy, not load shifting.

**5. Robustness scenarios (MPC, 10 seeds each).**

| Scenario | Time in band | MPC vs fixed | MPC vs thermostat |
|---|---|---|---|
| ambient −5 K | 100 % | −8.6 % | −14.8 % |
| ambient +5 K | see note | −31.2 % | −18.4 % |
| noise ×2 | 100 % | −20.9 % | −16.5 % |
| priors ×0.7 | 100 % | −20.9 % | −16.5 % |
| priors ×1.3 | 100 % | −20.9 % | −16.5 % |
| fouling −30 % | 100 % | −27.4 % | −15.5 % |

- At ambient −5 K the fixed plan's tank only reaches 49 °C, so the fixed plan wastes less.
- **The +5 K "violation" (58.66 °C) is inherited, not caused by the planner.**
  - The simulator's warm start settles on the fixed plan, so at +5 K the episode starts at
    T_top 58.84 °C and T_cold 16.71 °C. This was checked by constructing PlantSim directly.
  - The MPC is above 55 °C for 95–130 s and brings the cold tank into band in about 19 min.
  - The fixed plan stays above 55 °C all day, with 0 % time in band.
- **Fouling.** The fixed plan heats the tank to the STM32's 59 °C clamp (hot tank in band
  18.4 %). The MPC follows UA_drive through Stage 2 and stays at 100 %.

**6. Where the AI is weak today. These are the Phase B targets, ranked by evidence.**
- **(a) Stage 1 (KF) is inconsistent.**
  - NIS/dof is 0.075, where 1 is expected, and the 95 % NIS coverage is 4 %, where 95 % is
    expected.
  - R = (0.05 K)² is about 14× the simulated measurement variance (0.03 K per 1 Hz sample,
    averaged over 5).
  - On the bottom layer the filter (RMSE 0.0152 K under MPC) is slightly *worse* than the raw
    window mean (0.0140 K). It trusts a biased model, see (b).
- **(b) The largest model-fidelity error is a Stage 2 modelling bug.**
  - The UA_drive regression is Q = UA·(T_drive − T_amb2). The exchanger law in rig_model,
    which the planner's own model uses, is Q = UA·(T_drive − T_amb2)/(1 + UA/2G).
  - So the RLS converges to the effective UA/(1 + UA/2G) = 6.257 instead of 6.5 (−3.7 % on
    every seed), and the model then divides by (1 + UA/2G) a second time.
  - Result: the open-loop model over-predicts T_top by **+0.157 K at 5 min, +0.40 K at 15 min,
    +0.60 K at 30 min and +0.78 K at 3 h**, with the bias equal to the RMSE (a pure bias).
  - The planned T_top is 0.157 K above the plant at every step.
- **(c) The cold-tank RLS is poorly identifiable in steady state.**
  - With dT_cold/dt ≈ 0, scaling UA_cold_eff, eta0 and eta_slope together leaves the
    regression balanced. With forgetting 0.995 and a covariance bound of 1e3, the three drift
    together, by up to +20–30 % in the middle of a run.
  - The "within 5 % and staying" time is 15–20 h under the MPC.
  - Under the fixed plan (constant Peltier duty), eta_slope never converges from priors ×0.7 or
    ×1.3: −14 to +14 % at 24 h, on all 10 seeds.
- **(d) End of horizon.** The plan-vs-actual error is flat at 0.157 K from 5 min to 2 h, then
  jumps to 0.52 K at the last step (3 h). The MILP has no terminal cost, so the end of each
  plan is not meant to be followed.
- **(e) Stage 3.**
  - Persistence RMSE is 0.06 K at 5 min, 0.27 K at 15 min, 0.56 K at 30 min and 0.85 K at
    1 h and 3 h.
  - It is 0.06 K at 2 h only because PlantSim's ambient is a deterministic 2 h sinusoid.
  - No other forecaster exists on main. The GRU forecasts states, has no checkpoint and is not
    wired in.

**7. Solve time.**
- Under 6 parallel episodes on 20 logical CPUs: median 0.74 s, p95 1.02 s (pooled baseline).
- Uncontended (harness, today's contract): median 0.51 s, p95 0.62 s, max 0.82 s. The
  16 Nov figures were 0.55 / 0.80 / 0.87 s.

**8. Today's contract.**
- Since 18 Nov the contract has prototype sizes: 17 W Peltier, 1 L / 0.33 L tanks.
- With it, the harness default (seed 7) gives fixed 5438 Wh and MPC 4446 Wh, i.e. **−18.2 %**.
  The fixed plan keeps the cold tank in band **0 %** of the time; the MPC 97.7 %.
- Over 10 seeds (`contract_rig/`):

  | Policy | Electricity Wh | Cold tank in band |
  |---|---|---|
  | MPC | 4446 ± 0 | 97.9 % |
  | fixed | 5438 ± 0 | 0 % |
  | thermostat | 5234 ± 1 | 0 % |

  That is **−18.2 %** vs the fixed plan and **−15.0 %** vs the thermostat, on every seed.
- With the 17 W Peltier, neither the fixed plan nor the firmware's thermostat brings the cold
  tank into its band. The MPC does, after the warm start's 7 K excess.
- The MPC was tuned for the design rig. Retuning it for the prototype is open work (the
  comment in tests/conftest.py).

**9. The live `--dry-run` was not possible here.**
- `python -m edge_ai.planner --dry-run --once` stops at "no NATS_PASS_PLANNER in infra/.env":
  this machine has no infra/.env and no NATS.
- Checked instead: `edge_ai/bench/planner_check.py` builds the planner as `planner.main` does,
  feeds it 30 s of PlantSim windows and decides once (0.95 s). The checkpoint round trip is
  identical.

**10. Tests at this commit.**
- Python suites without twin3d: **426 passed, 29 skipped, 0 failed** (Python 3.12, `.venv`).
  - security 160 / 4, gateway 165 / 5, dashboard 36 / 2, firmware 0 / 6, infra 7 / 8, aas 23 / 1,
    scripts 5 / 0, edge_ai 30 / 3.
- edge_ai was 25 / 3 before the bench. The 5 new tests are in `tests/test_bench.py`.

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
| baseline | mpc | 4463 ± 3 [4462, 4465] | 0.882 ± 0.002 | 4.463 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.34 | 0.74 / 1.02 |
| baseline | fixed | 5645 ± 0 [5645, 5645] | 1.129 ± 0.000 | 5.645 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.00 | – |
| baseline | thermostat | 5345 ± 1 [5344, 5345] | 1.068 ± 0.001 | 5.345 ± 0.001 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 53.96 | – |
| ambient_plus5K | mpc | 3862 ± 4 [3859, 3864] | 0.761 ± 0.002 | 3.862 ± 0.004 | 99.9 ± 0.0 | 98.7 ± 0.0 | 3.66 / 4.77 (max over seeds) | 58.66 | 0.75 / 1.02 |
| ambient_plus5K | fixed | 5612 ± 0 [5612, 5613] | 1.123 ± 0.000 | 5.612 ± 0.000 | 0.0 ± 0.0 | 0.0 ± 0.0 | 4.00 / 4.80 (max over seeds) | 59.00 | – |
| ambient_plus5K | thermostat | 4732 ± 1 [4732, 4732] | 0.946 ± 0.002 | 4.732 ± 0.001 | 99.8 ± 0.0 | 95.9 ± 0.2 | 3.66 / 4.78 (max over seeds) | 58.66 | – |
| ambient_minus5K | mpc | 5160 ± 3 [5159, 5162] | 1.022 ± 0.002 | 5.160 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.03 | 0.77 / 1.00 |
| ambient_minus5K | fixed | 5645 ± 0 [5645, 5645] | 1.129 ± 0.000 | 5.645 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 49.00 | – |
| ambient_minus5K | thermostat | 6056 ± 0 [6056, 6057] | 1.212 ± 0.001 | 6.056 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 53.01 | – |
| noise_x2 | mpc | 4463 ± 3 [4461, 4465] | 0.882 ± 0.002 | 4.463 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.34 | 0.74 / 0.82 |
| noise_x2 | fixed | 5645 ± 0 [5645, 5645] | 1.129 ± 0.000 | 5.645 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.00 | – |
| noise_x2 | thermostat | 5345 ± 1 [5344, 5345] | 1.068 ± 0.001 | 5.345 ± 0.001 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 53.96 | – |
| fouling_UAdrive_-30pct | mpc | 3976 ± 4 [3974, 3979] | 0.786 ± 0.026 | 3.976 ± 0.004 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.65 | 0.76 / 1.00 |
| fouling_UAdrive_-30pct | fixed | 5475 ± 2 [5474, 5476] | 1.093 ± 0.020 | 5.475 ± 0.002 | 18.4 ± 0.4 | 100.0 ± 0.0 | 4.00 / 0.00 (max over seeds) | 59.00 | – |
| fouling_UAdrive_-30pct | thermostat | 4708 ± 1 [4707, 4708] | 0.942 ± 0.033 | 4.708 ± 0.001 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 53.96 | – |
| priors_x0.7 | mpc | 4463 ± 3 [4461, 4465] | 0.882 ± 0.003 | 4.463 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.34 | 0.93 / 1.07 |
| priors_x0.7 | fixed | 5645 ± 0 [5645, 5645] | 1.129 ± 0.000 | 5.645 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.00 | – |
| priors_x0.7 | thermostat | 5345 ± 1 [5344, 5345] | 1.068 ± 0.001 | 5.345 ± 0.001 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 53.96 | – |
| priors_x1.3 | mpc | 4465 ± 3 [4463, 4467] | 0.882 ± 0.002 | 4.465 ± 0.003 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.34 | 0.82 / 0.96 |
| priors_x1.3 | fixed | 5645 ± 0 [5645, 5645] | 1.129 ± 0.000 | 5.645 ± 0.000 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 54.00 | – |
| priors_x1.3 | thermostat | 5345 ± 1 [5344, 5345] | 1.068 ± 0.001 | 5.345 ± 0.001 | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.00 / 0.00 (max over seeds) | 53.96 | – |

### MPC vs fixed plan, paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | % per seed (min / median / max) | ΔCost placeholder % | ΔCost flat % | ΔIn band cold (pts) |
|---|---|---|---|---|---|---|
| baseline | -1181 ± 3 [-1183, -1179] | -20.9 ± 0.0 [-21.0, -20.9] | -21.0 / -20.9 / -20.8 | -21.9 ± 0.2 [-22.0, -21.7] | -20.9 ± 0.0 [-21.0, -20.9] | 0.0 ± 0.0 |
| ambient_plus5K | -1751 ± 4 [-1753, -1748] | -31.2 ± 0.1 [-31.2, -31.1] | -31.2 / -31.2 / -31.0 | -32.2 ± 0.2 [-32.3, -32.1] | -31.2 ± 0.1 [-31.2, -31.1] | 98.7 ± 0.0 |
| ambient_minus5K | -484 ± 3 [-486, -483] | -8.6 ± 0.0 [-8.6, -8.5] | -8.6 / -8.6 / -8.5 | -9.5 ± 0.1 [-9.6, -9.4] | -8.6 ± 0.0 [-8.6, -8.5] | 0.0 ± 0.0 |
| noise_x2 | -1181 ± 3 [-1183, -1179] | -20.9 ± 0.1 [-21.0, -20.9] | -21.0 / -20.9 / -20.8 | -21.9 ± 0.2 [-22.0, -21.7] | -20.9 ± 0.1 [-21.0, -20.9] | 0.0 ± 0.0 |
| fouling_UAdrive_-30pct | -1499 ± 4 [-1501, -1496] | -27.4 ± 0.1 [-27.4, -27.3] | -27.4 / -27.4 / -27.2 | -28.1 ± 1.4 [-29.1, -27.1] | -27.4 ± 0.1 [-27.4, -27.3] | 0.0 ± 0.0 |
| priors_x0.7 | -1182 ± 3 [-1184, -1180] | -20.9 ± 0.1 [-21.0, -20.9] | -21.0 / -20.9 / -20.8 | -21.9 ± 0.2 [-22.1, -21.7] | -20.9 ± 0.1 [-21.0, -20.9] | 0.0 ± 0.0 |
| priors_x1.3 | -1180 ± 3 [-1182, -1178] | -20.9 ± 0.0 [-20.9, -20.9] | -20.9 / -20.9 / -20.8 | -21.8 ± 0.2 [-22.0, -21.7] | -20.9 ± 0.0 [-20.9, -20.9] | 0.0 ± 0.0 |

### MPC vs the local_fallback thermostat (no AI), paired per seed

| Scenario | ΔElectricity Wh | ΔElectricity % | ΔIn band hot (pts) | ΔIn band cold (pts) |
|---|---|---|---|---|
| baseline | -881 ± 3 [-883, -879] | -16.5 ± 0.1 [-16.5, -16.4] | 0.0 ± 0.0 | 0.0 ± 0.0 |
| ambient_plus5K | -870 ± 4 [-873, -867] | -18.4 ± 0.1 [-18.4, -18.3] | 0.0 ± 0.0 | 2.8 ± 0.2 |
| ambient_minus5K | -896 ± 2 [-898, -894] | -14.8 ± 0.0 [-14.8, -14.8] | 0.0 ± 0.0 | 0.0 ± 0.0 |
| noise_x2 | -881 ± 3 [-883, -879] | -16.5 ± 0.1 [-16.5, -16.5] | 0.0 ± 0.0 | 0.0 ± 0.0 |
| fouling_UAdrive_-30pct | -731 ± 4 [-734, -729] | -15.5 ± 0.1 [-15.6, -15.5] | 0.0 ± 0.0 | 0.0 ± 0.0 |
| priors_x0.7 | -882 ± 3 [-884, -880] | -16.5 ± 0.1 [-16.5, -16.5] | 0.0 ± 0.0 | 0.0 ± 0.0 |
| priors_x1.3 | -880 ± 3 [-882, -878] | -16.5 ± 0.1 [-16.5, -16.4] | 0.0 ± 0.0 | 0.0 ± 0.0 |

Baseline, MPC vs fixed per seed (%): s1 -20.9, s2 -21.0, s3 -20.9, s4 -20.9, s5 -20.9, s6 -20.8, s7 -20.9, s8 -20.9, s9 -20.9, s10 -20.9

## 2. Stage 1 (Kalman filter): estimate vs PlantSim truth, every 5 s window

RMSE K, mean ± std over seeds (raw = the signed 5 s window mean itself, for reference). NIS/dof should be ≈ 1 and the 95 % coverage ≈ 0.95 for a consistent filter.

| Scenario | Policy | T_top RMSE (raw) | T_upper RMSE (raw) | T_lower RMSE (raw) | T_bot RMSE (raw) | T_cold RMSE (raw) | max abs err K (worst state, worst seed) | NIS/dof | NIS 95 % coverage |
|---|---|---|---|---|---|---|---|---|---|
| baseline | mpc | 0.0079 ± 0.0001 (0.0143) | 0.0074 ± 0.0001 (0.0140) | 0.0078 ± 0.0001 (0.0139) | 0.0152 ± 0.0001 (0.0140) | 0.0074 ± 0.0001 (0.0134) | 0.138 | 0.075 ± 0.000 | 0.041 ± 0.001 |
| baseline | fixed | 0.0065 ± 0.0000 (0.0134) | 0.0063 ± 0.0000 (0.0135) | 0.0070 ± 0.0001 (0.0134) | 0.0181 ± 0.0001 (0.0134) | 0.0074 ± 0.0001 (0.0134) | 0.046 | 0.091 ± 0.000 | 0.086 ± 0.002 |
| baseline | thermostat | 0.0480 ± 0.0001 (0.0642) | 0.0241 ± 0.0001 (0.0287) | 0.0295 ± 0.0000 (0.0320) | 0.0393 ± 0.0004 (0.0399) | 0.0080 ± 0.0001 (0.0138) | 0.119 | 0.172 ± 0.002 | 0.165 ± 0.005 |
| ambient_plus5K | mpc | 0.0081 ± 0.0001 (0.0144) | 0.0076 ± 0.0001 (0.0141) | 0.0078 ± 0.0001 (0.0140) | 0.0131 ± 0.0001 (0.0141) | 0.0075 ± 0.0001 (0.0135) | 0.153 | 0.065 ± 0.000 | 0.023 ± 0.001 |
| ambient_plus5K | fixed | 0.0090 ± 0.0001 (0.0157) | 0.0069 ± 0.0000 (0.0138) | 0.0077 ± 0.0001 (0.0138) | 0.0185 ± 0.0001 (0.0141) | 0.0074 ± 0.0001 (0.0134) | 0.153 | 0.092 ± 0.000 | 0.087 ± 0.002 |
| ambient_plus5K | thermostat | 0.0511 ± 0.0005 (0.0670) | 0.0270 ± 0.0007 (0.0301) | 0.0322 ± 0.0004 (0.0340) | 0.0396 ± 0.0004 (0.0420) | 0.0076 ± 0.0000 (0.0135) | 0.153 | 0.194 ± 0.017 | 0.209 ± 0.055 |
| ambient_minus5K | mpc | 0.0073 ± 0.0001 (0.0139) | 0.0069 ± 0.0000 (0.0138) | 0.0075 ± 0.0001 (0.0137) | 0.0174 ± 0.0001 (0.0138) | 0.0075 ± 0.0001 (0.0135) | 0.097 | 0.086 ± 0.000 | 0.071 ± 0.002 |
| ambient_minus5K | fixed | 0.0065 ± 0.0000 (0.0134) | 0.0063 ± 0.0000 (0.0135) | 0.0070 ± 0.0001 (0.0134) | 0.0181 ± 0.0001 (0.0134) | 0.0074 ± 0.0001 (0.0134) | 0.046 | 0.091 ± 0.000 | 0.086 ± 0.002 |
| ambient_minus5K | thermostat | 0.0418 ± 0.0001 (0.0562) | 0.0209 ± 0.0000 (0.0258) | 0.0253 ± 0.0000 (0.0281) | 0.0365 ± 0.0001 (0.0348) | 0.0080 ± 0.0001 (0.0138) | 0.127 | 0.165 ± 0.001 | 0.188 ± 0.004 |
| noise_x2 | mpc | 0.0135 ± 0.0001 (0.0273) | 0.0132 ± 0.0001 (0.0272) | 0.0133 ± 0.0001 (0.0271) | 0.0187 ± 0.0002 (0.0271) | 0.0147 ± 0.0001 (0.0268) | 0.150 | 0.224 ± 0.001 | 0.592 ± 0.004 |
| noise_x2 | fixed | 0.0128 ± 0.0001 (0.0268) | 0.0126 ± 0.0001 (0.0269) | 0.0129 ± 0.0001 (0.0268) | 0.0212 ± 0.0002 (0.0268) | 0.0147 ± 0.0001 (0.0268) | 0.074 | 0.241 ± 0.001 | 0.633 ± 0.004 |
| noise_x2 | thermostat | 0.0495 ± 0.0001 (0.0683) | 0.0265 ± 0.0001 (0.0369) | 0.0313 ± 0.0001 (0.0395) | 0.0408 ± 0.0004 (0.0461) | 0.0151 ± 0.0001 (0.0270) | 0.142 | 0.321 ± 0.003 | 0.645 ± 0.004 |
| fouling_UAdrive_-30pct | mpc | 0.0078 ± 0.0001 (0.0142) | 0.0073 ± 0.0001 (0.0140) | 0.0074 ± 0.0001 (0.0139) | 0.0098 ± 0.0001 (0.0140) | 0.0074 ± 0.0001 (0.0134) | 0.138 | 0.056 ± 0.000 | 0.011 ± 0.001 |
| fouling_UAdrive_-30pct | fixed | 0.0148 ± 0.0001 (0.0222) | 0.0088 ± 0.0001 (0.0151) | 0.0099 ± 0.0001 (0.0153) | 0.0157 ± 0.0001 (0.0167) | 0.0074 ± 0.0001 (0.0134) | 0.104 | 0.074 ± 0.000 | 0.049 ± 0.001 |
| fouling_UAdrive_-30pct | thermostat | 0.0494 ± 0.0001 (0.0662) | 0.0257 ± 0.0002 (0.0297) | 0.0334 ± 0.0003 (0.0337) | 0.0574 ± 0.0012 (0.0417) | 0.0080 ± 0.0001 (0.0138) | 0.148 | 0.417 ± 0.024 | 0.569 ± 0.019 |
| priors_x0.7 | mpc | 0.0080 ± 0.0001 (0.0144) | 0.0075 ± 0.0000 (0.0140) | 0.0081 ± 0.0001 (0.0140) | 0.0168 ± 0.0001 (0.0141) | 0.0074 ± 0.0001 (0.0134) | 0.220 | 0.079 ± 0.000 | 0.043 ± 0.001 |
| priors_x0.7 | fixed | 0.0065 ± 0.0000 (0.0134) | 0.0063 ± 0.0000 (0.0135) | 0.0071 ± 0.0001 (0.0134) | 0.0191 ± 0.0001 (0.0134) | 0.0074 ± 0.0001 (0.0134) | 0.166 | 0.096 ± 0.000 | 0.090 ± 0.002 |
| priors_x0.7 | thermostat | 0.0480 ± 0.0001 (0.0642) | 0.0241 ± 0.0001 (0.0287) | 0.0295 ± 0.0000 (0.0320) | 0.0406 ± 0.0004 (0.0399) | 0.0081 ± 0.0001 (0.0138) | 0.211 | 0.185 ± 0.002 | 0.177 ± 0.007 |
| priors_x1.3 | mpc | 0.0078 ± 0.0001 (0.0142) | 0.0072 ± 0.0001 (0.0139) | 0.0076 ± 0.0001 (0.0139) | 0.0154 ± 0.0001 (0.0139) | 0.0074 ± 0.0001 (0.0134) | 0.121 | 0.078 ± 0.000 | 0.041 ± 0.001 |
| priors_x1.3 | fixed | 0.0065 ± 0.0000 (0.0134) | 0.0063 ± 0.0000 (0.0135) | 0.0071 ± 0.0000 (0.0134) | 0.0187 ± 0.0001 (0.0134) | 0.0074 ± 0.0001 (0.0134) | 0.160 | 0.094 ± 0.000 | 0.084 ± 0.002 |
| priors_x1.3 | thermostat | 0.0480 ± 0.0001 (0.0642) | 0.0241 ± 0.0001 (0.0287) | 0.0295 ± 0.0000 (0.0320) | 0.0398 ± 0.0003 (0.0399) | 0.0080 ± 0.0001 (0.0138) | 0.187 | 0.178 ± 0.002 | 0.159 ± 0.004 |

## 3. Stage 2 (RLS): estimate vs the rig's true parameters

Final error % (mean ± std over seeds); convergence = first time after which the estimate stays within 5 % of the true value (median h over the converged seeds, [seeds not within 5 % at the end]). UA_cold_eff = UA_cold + K_back (only the sum is identifiable from the cold tank).

| Scenario | Policy | UA_hot | UA_leg | UA_drive | eta0 | eta_slope | UA_cold_eff |
|---|---|---|---|---|---|---|---|
| baseline | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| baseline | fixed | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.5 %, 1.1 h | -0.1 ± 4.1 %, 0.9 h [2] | +0.2 ± 1.8 %, 1.3 h |
| baseline | thermostat | +30.7 ± 9.9 %, – [10] | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | -0.4 ± 0.9 %, 0.7 h | -1.4 ± 2.5 %, 21.5 h | +0.0 ± 0.1 %, 0.3 h |
| ambient_plus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.2 ± 0.4 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.5 ± 0.6 %, 0.2 h | +0.7 ± 0.8 %, 1.9 h | +0.4 ± 0.5 %, 0.4 h |
| ambient_plus5K | fixed | +0.1 ± 0.3 %, 0.0 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.5 %, 1.1 h | -0.1 ± 4.1 %, 0.9 h [2] | +0.2 ± 1.8 %, 1.3 h |
| ambient_plus5K | thermostat | +136.8 ± 24.7 %, – [10] | +0.1 ± 0.7 %, 0.0 h | -3.7 ± 0.1 %, 0.0 h | +0.5 ± 0.5 %, 0.3 h | +1.0 ± 1.0 %, 0.5 h | +0.0 ± 0.1 %, 0.4 h |
| ambient_minus5K | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.6 ± 1.0 %, 18.0 h | +1.7 ± 2.9 %, 20.4 h [1] | +0.4 ± 0.6 %, 0.1 h |
| ambient_minus5K | fixed | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.5 %, 1.1 h | -0.1 ± 4.1 %, 0.9 h [2] | +0.2 ± 1.8 %, 1.3 h |
| ambient_minus5K | thermostat | +8.9 ± 3.3 %, 22.1 h [8] | -0.1 ± 0.3 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | -0.5 ± 0.8 %, 1.7 h | -2.7 ± 4.1 %, 21.1 h [4] | +0.1 ± 0.1 %, 0.0 h |
| noise_x2 | mpc | -0.1 ± 0.4 %, 0.2 h | -0.3 ± 0.6 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +2.2 ± 2.1 %, 20.4 h [1] | +4.1 ± 3.7 %, 23.5 h [3] | +1.3 ± 1.5 %, 19.4 h |
| noise_x2 | fixed | -0.1 ± 0.3 %, 0.1 h | -0.2 ± 0.5 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | +0.2 ± 0.9 %, 1.5 h | -0.8 ± 8.2 %, 1.2 h [5] | +0.7 ± 3.6 %, 21.4 h [2] |
| noise_x2 | thermostat | +30.9 ± 10.0 %, – [10] | -0.2 ± 0.7 %, 0.0 h | -3.7 ± 0.0 %, 0.0 h | -0.7 ± 1.6 %, 11.4 h | -2.0 ± 4.6 %, 23.5 h [4] | +0.0 ± 0.2 %, 0.3 h |
| fouling_UAdrive_-30pct | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.0 h | +3.4 ± 0.0 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| fouling_UAdrive_-30pct | fixed | +2.6 ± 1.8 %, 0.1 h [2] | +0.0 ± 0.2 %, 0.0 h | +5.9 ± 0.1 %, – [10] | +0.1 ± 0.5 %, 1.1 h | -0.1 ± 4.1 %, 0.9 h [2] | +0.2 ± 1.8 %, 1.3 h |
| fouling_UAdrive_-30pct | thermostat | +55.6 ± 17.0 %, – [10] | -0.3 ± 0.6 %, 0.0 h | +24.9 ± 0.8 %, – [10] | -0.4 ± 0.9 %, 0.7 h | -1.4 ± 2.5 %, 21.5 h | +0.0 ± 0.1 %, 0.3 h |
| priors_x0.7 | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 1.0 h | -3.7 ± 0.0 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| priors_x0.7 | fixed | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 1.0 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.5 %, 1.8 h | +13.8 ± 4.1 %, – [10] | -6.5 ± 1.8 %, 13.4 h [8] |
| priors_x0.7 | thermostat | +30.7 ± 9.9 %, – [10] | -0.8 ± 0.3 %, 5.2 h | -3.7 ± 0.0 %, 0.1 h | -0.5 ± 0.9 %, 0.8 h | -1.4 ± 2.5 %, 21.5 h | +0.0 ± 0.1 %, 0.3 h |
| priors_x1.3 | mpc | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.8 h | -3.7 ± 0.0 %, 0.0 h | +0.8 ± 0.8 %, 15.3 h | +1.5 ± 1.4 %, 19.6 h | +0.5 ± 0.6 %, 15.2 h |
| priors_x1.3 | fixed | -0.0 ± 0.2 %, 0.1 h | -0.1 ± 0.3 %, 0.8 h | -3.7 ± 0.0 %, 0.0 h | +0.1 ± 0.5 %, 1.5 h | -14.0 ± 4.1 %, – [10] | +6.9 ± 1.8 %, 23.8 h [9] |
| priors_x1.3 | thermostat | +30.7 ± 9.9 %, – [10] | +0.6 ± 0.3 %, 4.6 h | -3.7 ± 0.0 %, 0.1 h | -0.4 ± 0.9 %, 0.8 h | -1.4 ± 2.5 %, 21.5 h | +0.0 ± 0.1 %, 0.3 h |

## 4. Model fidelity

### Open loop: the planner's model from each decision, fed the TRUE inputs and ambients that followed

RMSE K (bias K), mean over seeds. Isolates model + state/parameter estimation error (no forecast, no replanning).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.157 (+0.157) | 0.403 (+0.403) | 0.601 (+0.601) | 0.737 (+0.737) | 0.773 (+0.773) | 0.775 (+0.775) |
| baseline | mpc | T_cold | 0.014 (-0.001) | 0.075 (-0.008) | 0.145 (-0.020) | 0.227 (-0.036) | 0.232 (-0.034) | 0.315 (-0.039) |
| baseline | mpc | T_drive | 0.157 (+0.157) | 0.402 (+0.402) | 0.600 (+0.600) | 0.735 (+0.735) | 0.772 (+0.771) | 0.773 (+0.773) |
| baseline | fixed | T_top | 0.203 (+0.203) | 0.520 (+0.520) | 0.775 (+0.775) | 0.950 (+0.950) | 0.997 (+0.997) | 0.999 (+0.999) |
| baseline | fixed | T_cold | 0.007 (-0.000) | 0.010 (-0.000) | 0.030 (-0.000) | 0.088 (-0.001) | 0.114 (-0.000) | 0.153 (-0.002) |
| baseline | fixed | T_drive | 0.202 (+0.202) | 0.518 (+0.518) | 0.773 (+0.773) | 0.948 (+0.948) | 0.995 (+0.995) | 0.997 (+0.997) |
| baseline | thermostat | T_top | 0.418 (+0.047) | 0.450 (+0.153) | 0.515 (+0.240) | 0.584 (+0.297) | 0.602 (+0.312) | 0.602 (+0.310) |
| baseline | thermostat | T_cold | 0.009 (-0.004) | 0.049 (-0.025) | 0.088 (-0.020) | 0.157 (-0.037) | 0.228 (-0.014) | 0.283 (-0.037) |
| baseline | thermostat | T_drive | 0.404 (+0.047) | 0.434 (+0.153) | 0.503 (+0.240) | 0.572 (+0.297) | 0.590 (+0.312) | 0.590 (+0.310) |
| ambient_plus5K | mpc | T_top | 0.124 (+0.124) | 0.318 (+0.318) | 0.474 (+0.474) | 0.581 (+0.581) | 0.609 (+0.609) | 0.610 (+0.610) |
| ambient_plus5K | mpc | T_cold | 0.009 (-0.001) | 0.052 (-0.008) | 0.147 (-0.022) | 0.307 (-0.044) | 0.396 (-0.050) | 0.537 (-0.066) |
| ambient_plus5K | mpc | T_drive | 0.124 (+0.124) | 0.317 (+0.317) | 0.473 (+0.473) | 0.579 (+0.579) | 0.608 (+0.608) | 0.609 (+0.609) |
| ambient_plus5K | fixed | T_top | 0.197 (+0.193) | 0.505 (+0.503) | 0.755 (+0.754) | 0.926 (+0.925) | 0.971 (+0.970) | 0.972 (+0.971) |
| ambient_plus5K | fixed | T_cold | 0.007 (-0.000) | 0.010 (-0.000) | 0.030 (-0.000) | 0.088 (-0.001) | 0.114 (-0.000) | 0.153 (-0.002) |
| ambient_plus5K | fixed | T_drive | 0.196 (+0.193) | 0.504 (+0.502) | 0.753 (+0.752) | 0.924 (+0.923) | 0.968 (+0.968) | 0.970 (+0.969) |
| ambient_plus5K | thermostat | T_top | 0.539 (-0.248) | 0.820 (-0.533) | 1.048 (-0.746) | 1.199 (-0.873) | 1.237 (-0.888) | 1.237 (-0.876) |
| ambient_plus5K | thermostat | T_cold | 0.008 (-0.003) | 0.037 (-0.018) | 0.135 (-0.044) | 0.375 (-0.082) | 0.559 (-0.125) | 0.734 (-0.159) |
| ambient_plus5K | thermostat | T_drive | 0.525 (-0.247) | 0.808 (-0.532) | 1.038 (-0.745) | 1.189 (-0.871) | 1.228 (-0.886) | 1.227 (-0.874) |
| ambient_minus5K | mpc | T_top | 0.190 (+0.190) | 0.487 (+0.487) | 0.727 (+0.727) | 0.891 (+0.891) | 0.935 (+0.935) | 0.937 (+0.937) |
| ambient_minus5K | mpc | T_cold | 0.011 (-0.001) | 0.058 (-0.006) | 0.100 (-0.015) | 0.154 (-0.029) | 0.170 (-0.025) | 0.220 (-0.024) |
| ambient_minus5K | mpc | T_drive | 0.190 (+0.190) | 0.486 (+0.486) | 0.725 (+0.725) | 0.889 (+0.889) | 0.933 (+0.932) | 0.935 (+0.934) |
| ambient_minus5K | fixed | T_top | 0.203 (+0.203) | 0.520 (+0.520) | 0.775 (+0.775) | 0.950 (+0.950) | 0.997 (+0.997) | 0.999 (+0.999) |
| ambient_minus5K | fixed | T_cold | 0.007 (-0.000) | 0.010 (-0.000) | 0.030 (-0.000) | 0.088 (-0.001) | 0.114 (-0.000) | 0.153 (-0.002) |
| ambient_minus5K | fixed | T_drive | 0.202 (+0.202) | 0.518 (+0.518) | 0.773 (+0.773) | 0.948 (+0.948) | 0.995 (+0.995) | 0.997 (+0.997) |
| ambient_minus5K | thermostat | T_top | 0.566 (+0.195) | 0.811 (+0.478) | 1.016 (+0.709) | 1.139 (+0.875) | 1.154 (+0.905) | 1.165 (+0.911) |
| ambient_minus5K | thermostat | T_cold | 0.009 (-0.004) | 0.034 (-0.016) | 0.044 (-0.020) | 0.075 (-0.012) | 0.117 (-0.016) | 0.153 (-0.017) |
| ambient_minus5K | thermostat | T_drive | 0.554 (+0.193) | 0.800 (+0.476) | 1.005 (+0.706) | 1.128 (+0.872) | 1.144 (+0.903) | 1.155 (+0.908) |
| noise_x2 | mpc | T_top | 0.158 (+0.157) | 0.403 (+0.403) | 0.601 (+0.601) | 0.737 (+0.737) | 0.773 (+0.773) | 0.775 (+0.775) |
| noise_x2 | mpc | T_cold | 0.021 (-0.002) | 0.086 (-0.009) | 0.153 (-0.022) | 0.234 (-0.037) | 0.233 (-0.033) | 0.318 (-0.038) |
| noise_x2 | mpc | T_drive | 0.157 (+0.157) | 0.402 (+0.402) | 0.600 (+0.600) | 0.736 (+0.735) | 0.772 (+0.771) | 0.773 (+0.773) |
| noise_x2 | fixed | T_top | 0.203 (+0.203) | 0.520 (+0.520) | 0.775 (+0.775) | 0.950 (+0.950) | 0.997 (+0.997) | 0.999 (+0.999) |
| noise_x2 | fixed | T_cold | 0.014 (-0.000) | 0.015 (-0.000) | 0.031 (-0.000) | 0.088 (-0.000) | 0.114 (+0.000) | 0.152 (-0.001) |
| noise_x2 | fixed | T_drive | 0.202 (+0.202) | 0.519 (+0.518) | 0.773 (+0.773) | 0.948 (+0.948) | 0.995 (+0.994) | 0.997 (+0.996) |
| noise_x2 | thermostat | T_top | 0.418 (+0.048) | 0.451 (+0.153) | 0.517 (+0.241) | 0.586 (+0.298) | 0.605 (+0.314) | 0.605 (+0.312) |
| noise_x2 | thermostat | T_cold | 0.016 (-0.005) | 0.052 (-0.025) | 0.091 (-0.020) | 0.162 (-0.036) | 0.235 (-0.012) | 0.293 (-0.036) |
| noise_x2 | thermostat | T_drive | 0.404 (+0.048) | 0.435 (+0.153) | 0.505 (+0.241) | 0.574 (+0.298) | 0.593 (+0.313) | 0.593 (+0.311) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.076 (-0.022) | 0.203 (-0.073) | 0.324 (-0.148) | 0.469 (-0.291) | 0.691 (-0.562) | 0.924 (-0.826) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.014 (-0.001) | 0.075 (-0.008) | 0.145 (-0.020) | 0.227 (-0.036) | 0.232 (-0.034) | 0.315 (-0.039) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.076 (-0.022) | 0.202 (-0.073) | 0.324 (-0.148) | 0.468 (-0.291) | 0.690 (-0.561) | 0.922 (-0.824) |
| fouling_UAdrive_-30pct | fixed | T_top | 0.189 (-0.057) | 0.382 (-0.156) | 0.581 (-0.282) | 0.801 (-0.493) | 1.098 (-0.865) | 1.405 (-1.228) |
| fouling_UAdrive_-30pct | fixed | T_cold | 0.007 (-0.000) | 0.010 (-0.000) | 0.030 (-0.000) | 0.088 (-0.001) | 0.114 (-0.000) | 0.153 (-0.002) |
| fouling_UAdrive_-30pct | fixed | T_drive | 0.186 (-0.057) | 0.380 (-0.155) | 0.579 (-0.281) | 0.799 (-0.492) | 1.095 (-0.864) | 1.401 (-1.225) |
| fouling_UAdrive_-30pct | thermostat | T_top | 0.786 (-0.534) | 1.701 (-1.333) | 2.486 (-1.996) | 3.073 (-2.513) | 3.330 (-2.808) | 3.454 (-2.995) |
| fouling_UAdrive_-30pct | thermostat | T_cold | 0.009 (-0.004) | 0.049 (-0.025) | 0.088 (-0.020) | 0.157 (-0.037) | 0.228 (-0.014) | 0.283 (-0.037) |
| fouling_UAdrive_-30pct | thermostat | T_drive | 0.775 (-0.533) | 1.692 (-1.330) | 2.477 (-1.991) | 3.064 (-2.507) | 3.320 (-2.802) | 3.444 (-2.989) |
| priors_x0.7 | mpc | T_top | 0.159 (+0.159) | 0.407 (+0.407) | 0.607 (+0.607) | 0.745 (+0.744) | 0.782 (+0.781) | 0.784 (+0.783) |
| priors_x0.7 | mpc | T_cold | 0.015 (-0.001) | 0.068 (-0.008) | 0.133 (-0.019) | 0.216 (-0.035) | 0.238 (-0.035) | 0.323 (-0.042) |
| priors_x0.7 | mpc | T_drive | 0.159 (+0.159) | 0.407 (+0.406) | 0.606 (+0.606) | 0.744 (+0.743) | 0.781 (+0.780) | 0.783 (+0.782) |
| priors_x0.7 | fixed | T_top | 0.205 (+0.205) | 0.526 (+0.525) | 0.784 (+0.783) | 0.962 (+0.961) | 1.010 (+1.009) | 1.012 (+1.011) |
| priors_x0.7 | fixed | T_cold | 0.007 (-0.000) | 0.012 (-0.000) | 0.035 (-0.000) | 0.104 (-0.002) | 0.136 (-0.001) | 0.186 (-0.003) |
| priors_x0.7 | fixed | T_drive | 0.205 (+0.205) | 0.525 (+0.524) | 0.783 (+0.782) | 0.960 (+0.959) | 1.008 (+1.007) | 1.011 (+1.010) |
| priors_x0.7 | thermostat | T_top | 0.439 (+0.064) | 0.538 (+0.197) | 0.732 (+0.308) | 0.886 (+0.386) | 0.956 (+0.411) | 0.986 (+0.414) |
| priors_x0.7 | thermostat | T_cold | 0.011 (-0.005) | 0.057 (-0.027) | 0.106 (-0.026) | 0.184 (-0.047) | 0.282 (-0.032) | 0.357 (-0.061) |
| priors_x0.7 | thermostat | T_drive | 0.426 (+0.066) | 0.527 (+0.199) | 0.725 (+0.310) | 0.880 (+0.388) | 0.951 (+0.413) | 0.980 (+0.416) |
| priors_x1.3 | mpc | T_top | 0.156 (+0.156) | 0.399 (+0.399) | 0.595 (+0.594) | 0.729 (+0.729) | 0.764 (+0.764) | 0.766 (+0.765) |
| priors_x1.3 | mpc | T_cold | 0.016 (-0.001) | 0.081 (-0.009) | 0.150 (-0.021) | 0.233 (-0.037) | 0.233 (-0.033) | 0.318 (-0.039) |
| priors_x1.3 | mpc | T_drive | 0.155 (+0.155) | 0.398 (+0.397) | 0.593 (+0.593) | 0.727 (+0.726) | 0.762 (+0.762) | 0.763 (+0.763) |
| priors_x1.3 | fixed | T_top | 0.201 (+0.201) | 0.514 (+0.514) | 0.767 (+0.767) | 0.940 (+0.940) | 0.986 (+0.985) | 0.987 (+0.987) |
| priors_x1.3 | fixed | T_cold | 0.007 (-0.000) | 0.009 (-0.000) | 0.025 (+0.000) | 0.074 (-0.000) | 0.095 (+0.001) | 0.126 (-0.000) |
| priors_x1.3 | fixed | T_drive | 0.200 (+0.200) | 0.513 (+0.512) | 0.765 (+0.764) | 0.937 (+0.937) | 0.983 (+0.982) | 0.985 (+0.984) |
| priors_x1.3 | thermostat | T_top | 0.423 (+0.031) | 0.505 (+0.112) | 0.581 (+0.180) | 0.669 (+0.225) | 0.695 (+0.234) | 0.693 (+0.229) |
| priors_x1.3 | thermostat | T_cold | 0.011 (-0.004) | 0.055 (-0.022) | 0.105 (-0.014) | 0.178 (-0.028) | 0.265 (+0.001) | 0.322 (-0.020) |
| priors_x1.3 | thermostat | T_drive | 0.410 (+0.029) | 0.490 (+0.110) | 0.569 (+0.178) | 0.658 (+0.222) | 0.684 (+0.231) | 0.682 (+0.226) |

### Closed loop: plan vs actual (the MPC's own planned trajectory, persistence ambients) — MPC only

RMSE K (bias K), mean over seeds. T_drive from the plan's pump_1 duty (rig_model.Rig.loop).

| Scenario | Policy | Var | 5 min | 15 min | 30 min | 1 h | 2 h | 3 h |
|---|---|---|---|---|---|---|---|---|
| baseline | mpc | T_top | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.524 (+0.114) |
| baseline | mpc | T_cold | 0.015 (-0.001) | 0.074 (-0.007) | 0.133 (-0.016) | 0.167 (-0.030) | 0.158 (-0.028) | 0.448 (+0.080) |
| baseline | mpc | T_drive | 0.157 (+0.157) | 0.157 (+0.157) | 0.157 (+0.157) | 0.157 (+0.157) | 0.157 (+0.157) | 0.522 (+0.114) |
| ambient_plus5K | mpc | T_top | 0.125 (+0.124) | 0.126 (+0.125) | 0.127 (+0.125) | 0.127 (+0.125) | 0.126 (+0.125) | 0.464 (+0.086) |
| ambient_plus5K | mpc | T_cold | 0.010 (-0.001) | 0.043 (-0.005) | 0.126 (-0.015) | 0.207 (-0.036) | 0.197 (-0.036) | 0.467 (+0.086) |
| ambient_plus5K | mpc | T_drive | 0.124 (+0.124) | 0.126 (+0.125) | 0.126 (+0.125) | 0.127 (+0.125) | 0.126 (+0.125) | 0.462 (+0.086) |
| ambient_minus5K | mpc | T_top | 0.190 (+0.190) | 0.194 (+0.192) | 0.197 (+0.194) | 0.199 (+0.194) | 0.192 (+0.191) | 0.560 (+0.136) |
| ambient_minus5K | mpc | T_cold | 0.011 (-0.001) | 0.049 (+0.002) | 0.060 (+0.002) | 0.076 (+0.002) | 0.176 (+0.013) | 0.678 (+0.153) |
| ambient_minus5K | mpc | T_drive | 0.190 (+0.190) | 0.193 (+0.192) | 0.197 (+0.193) | 0.199 (+0.194) | 0.192 (+0.190) | 0.558 (+0.136) |
| noise_x2 | mpc | T_top | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.524 (+0.114) |
| noise_x2 | mpc | T_cold | 0.021 (-0.002) | 0.086 (-0.008) | 0.142 (-0.018) | 0.174 (-0.031) | 0.163 (-0.029) | 0.439 (+0.077) |
| noise_x2 | mpc | T_drive | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.158 (+0.157) | 0.157 (+0.157) | 0.522 (+0.114) |
| fouling_UAdrive_-30pct | mpc | T_top | 0.076 (-0.022) | 0.085 (-0.024) | 0.092 (-0.027) | 0.092 (-0.031) | 0.089 (-0.038) | 0.502 (-0.085) |
| fouling_UAdrive_-30pct | mpc | T_cold | 0.015 (-0.001) | 0.074 (-0.007) | 0.133 (-0.016) | 0.167 (-0.030) | 0.158 (-0.029) | 0.448 (+0.080) |
| fouling_UAdrive_-30pct | mpc | T_drive | 0.076 (-0.022) | 0.085 (-0.024) | 0.092 (-0.027) | 0.092 (-0.031) | 0.089 (-0.038) | 0.501 (-0.085) |
| priors_x0.7 | mpc | T_top | 0.159 (+0.159) | 0.159 (+0.158) | 0.159 (+0.158) | 0.158 (+0.158) | 0.158 (+0.157) | 0.524 (+0.114) |
| priors_x0.7 | mpc | T_cold | 0.015 (-0.001) | 0.067 (-0.006) | 0.122 (-0.015) | 0.159 (-0.028) | 0.162 (-0.029) | 0.464 (+0.084) |
| priors_x0.7 | mpc | T_drive | 0.159 (+0.159) | 0.159 (+0.158) | 0.159 (+0.158) | 0.158 (+0.158) | 0.158 (+0.157) | 0.522 (+0.114) |
| priors_x1.3 | mpc | T_top | 0.156 (+0.156) | 0.157 (+0.156) | 0.157 (+0.156) | 0.157 (+0.157) | 0.157 (+0.157) | 0.524 (+0.114) |
| priors_x1.3 | mpc | T_cold | 0.016 (-0.001) | 0.080 (-0.008) | 0.137 (-0.017) | 0.169 (-0.029) | 0.149 (-0.027) | 0.445 (+0.079) |
| priors_x1.3 | mpc | T_drive | 0.155 (+0.155) | 0.156 (+0.155) | 0.156 (+0.156) | 0.156 (+0.156) | 0.157 (+0.156) | 0.522 (+0.113) |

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
