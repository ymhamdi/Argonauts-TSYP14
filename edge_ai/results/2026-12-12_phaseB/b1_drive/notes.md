## B1 verdict: the model is right now, but alone it costs energy (SIMULATED)

Change: `"estimator": {"drive_exchanger_correction": true}`, MPC only, 7 scenarios × 10 seeds.
The per-seed differences against the Phase A MPC runs (same seeds, same starts) are in
`compare_vs_baseline.md` / `.json`, made with
`python edge_ai/bench/compare.py edge_ai/results/2026-12-11_baseline edge_ai/results/2026-12-12_phaseB/b1_drive --out ...`.

- **Model fidelity**, every scenario except fouling:
  - UA_drive error 3.74 % → 0.01–0.02 %;
  - open-loop T_top error at 1 h 0.74 K → 0.01–0.03 K;
  - plan-vs-actual T_top at 1 h 0.158 K → 0.022 K;
  - KF RMSE down 1.2–2.2 mK.
- **Energy +0.5 to +0.65 % in every scenario, on every seed** (baseline +27 Wh, all of it the
  heater). The bands are unchanged (100 / 100 %), and max T_top is up 0.19 K.
  - Why: the shipped model over-predicted T_drive by about 0.16 K at 1 h (plan-vs-actual bias).
    The plant therefore ran about 0.16 K below the plan's drive floor (46.8 °C). That spent
    part of the 0.3 K `drive_floor_margin_K` without anyone choosing to, and the cooler tank
    lost less heat.
  - With the fix, the plant runs where the plan says. The margin is now pure margin.
- **Fouling scenario: worse alone.**
  - UA_drive error 2.91 % → 6.04 %, open-loop T_top at 1 h 0.47 K → 0.97 K.
  - The shipped −3.7 % bias was partly cancelling the RLS's lag behind the 30 %/24 h ramp.
  - Fixed by B1b (`lam_drive`).
- Not kept alone. It is the precondition for B1b and B5.
