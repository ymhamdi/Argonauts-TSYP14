## B3 verdict: kept, with a trade-off (SIMULATED)

Change on top of B2: Kalman filter `"r_temp": 1.8e-4` (shipped 2.5e-3) and `"q_temp": 1e-5`
(shipped 2e-4). R is the true variance of PlantSim's 5 s window mean, (0.03 K)²/5. Q was picked
on the screen (`../screen/screen_3_table.txt`) as the value whose NIS is close to its expected
value. Paired with B2 in `compare_vs_b2_cold.md` and with the Phase A MPC runs in
`compare_vs_baseline.md`.

- **KF RMSE** is lower in all 7 scenarios, by 0.4–1.4 mK. The filter is consistent:
  NIS/dof 0.75–0.82, against 0.05 before. It is 2.98 under noise ×2, where a fixed R that is
  right for nominal noise is 4× too small (the shipped R was 14× too large there).
- **Cost:** the cold RLS gives back 0.2–0.5 points of B2's gain in 4 scenarios.
- Energy and bands are unchanged (±0.03 % per seed).
- **Rig caveat:** R must come from the rig's own sensors, not from PlantSim's 0.03 K. The
  window variance is measurable online. Without that, this setting is a simulator result.

B3 against the Phase A baseline (the whole estimator stack): every estimation and model metric
is better in every scenario, and energy is +0.6 % (+0.02 % under fouling). The energy is
recovered by B5.
