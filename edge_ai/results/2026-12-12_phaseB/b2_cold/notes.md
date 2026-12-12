## B2 verdict: kept (SIMULATED)

Change on top of B1b: `"lam_cold": 0.9995`, the cold-tank RLS forgetting (shipped: 0.995).
Paired with B1b in `compare_vs_b1b_drive_lam.md` and with the Phase A MPC runs in
`compare_vs_baseline.md`.

- **Cold RLS mean |error| over the last 6 h**, in every scenario: eta0 −0.5 to −2.8 points,
  eta_slope −0.4 to −3.3 points, UA_cold_eff −0.6 to −2.6 points.
- Open-loop T_cold error at 1 h is 0.011–0.017 K lower in 6 of 7 scenarios (+0.001 K at
  ambient +5 K).
- Energy and bands are unchanged: within ±0.01 % on average, worst seed +0.09 %.
- Why it helps: at steady state the cold regression sees little excitation. A 0.995 forgetting
  factor (about 3.3 h of memory) lets the covariance grow and the estimate wander along its
  unidentifiable direction. 0.9995 (about 33 h) keeps what it learned. Cost: it follows a real
  change of the cold side 10× more slowly.
