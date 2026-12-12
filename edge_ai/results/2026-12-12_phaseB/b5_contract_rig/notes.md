## The upgrade profile on today's contract: no energy gain, same safety (SIMULATED)

**Rig.** Today's contract as it is: prototype sizes since 18 Nov (17 W Peltier, 1 L / 0.33 L
tanks). This is the harness's default rig. The profile is the B5 `--cfg` (`planner.upgrade.json`).

**Runs.**
- MPC, 4 scenarios × 10 seeds (`meta.json`).
- Reference: the shipped planner on the same rig, seeds and starts:
  - `../../2026-12-11_baseline/contract_rig/` (baseline scenario);
  - `../contract_rig_shipped/` (the other three).
- Pairs: `compare_vs_shipped.md` / `.json`.

| Scenario | Energy, mean (range over seeds) | Peltier cuts | Time in band hot / cold | max T_top, mean over seeds |
|---|---|---|---|---|
| baseline | **−0.02 %** (−0.02, −0.02) | 0 / 0 | 100 / 97.9 % in both | 54.17 → 54.51 °C |
| ambient −5 K | **+0.21 %** (+0.20, +0.21) | 0 / 0 | 100 / 99.6 % in both | 53.90 → 54.52 °C |
| ambient +5 K | −0.31 % (−0.31, −0.30) | 0 / 0 | 99.9 / 0 % in both: neither planner brings the cold tank into band at +5 K on this rig (not investigated further) | 58.05 in both |
| fouling −30 % | −1.10 % (−1.10, −1.09) | 0 / 0 | 100 / 97.9 % in both | 54.60 → 54.56 °C |

- **The model gains are larger here than on the design rig:**
  - KF RMSE 11.3 → 6.9 mK (baseline) and 12.1 → 6.3 mK (−5 K);
  - NIS/dof 0.12 → 0.77;
  - UA_drive error 3.74 → 0.04 %;
  - plan-vs-actual T_top at 1 h 0.297 → 0.026 K (baseline) and 0.364 → 0.046 K (−5 K).
- **The energy gain is gone.** On this rig the shipped plan-vs-actual bias was about 0.3 K,
  i.e. the whole 0.3 K drive-floor margin. Removing the margin only gives back what fixing the
  model costs:
  - net about 0 in the baseline;
  - +0.21 % at ambient −5 K;
  - a gain only under fouling (−1.10 %, where B1b's tracking matters) and at +5 K (−0.31 %).
- **Safety unchanged:** 0 Peltier cuts, the same time in band. Max T_top stays under 55 °C apart
  from the +5 K start, which is the same in both runs.
- **Health monitor on this rig:** an alert on 10/10 fouling runs at 17.5 h (5.5 h after the true
  15 % drop). False alarms: 0 in 30 runs.
- **Conclusion:** on the prototype the upgrade is a model and observability upgrade, not an
  energy one. Say so on the slides.
