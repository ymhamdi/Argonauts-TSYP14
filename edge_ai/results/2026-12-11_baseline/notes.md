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
