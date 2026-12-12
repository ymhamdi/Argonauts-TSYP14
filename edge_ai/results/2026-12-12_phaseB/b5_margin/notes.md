## B5 verdict: kept. This is the upgrade profile (SIMULATED)

Change on top of B3: `"drive_floor_margin_K": 0.0` (shipped 0.3). The two observers were also
on: `"descaling": {"enabled": true}` and `"plan_tracking": {"enabled": true}`. They only read
the estimator; the planner check gives the same decision with them on or off. MPC only,
7 scenarios × 10 seeds. Paired comparisons: with B3 in `compare_vs_b3_kf.md`, with the Phase A
MPC runs in `compare_vs_baseline.md`.

### Why the margin could go

The soft floor on T_drive (gate 46.5 °C + margin) binds in steady state. The 16 Nov margins
were set after the true inlet settled about 0.2 K under the plan. That gap was the UA_drive
bias that B1 removes: the shipped plan-vs-actual T_drive bias is +0.16 K at 1 h. With the model
right (plan-vs-actual T_top RMSE about 0.02–0.06 K at 1 h), the plant runs where the plan says,
and the 0.3 K was buying nothing. The plan still keeps the 0.5 K `drive_plan_margin_K` above the
STM32 thresholds (45 / 46 °C). That margin is unchanged.

### Results

- **Margin alone (B5 vs B3):** energy −0.98 to −1.31 % in every scenario, every seed, all of it
  heater. The model metrics are unchanged; the 3 h plan-vs-actual T_top error is +0.02 to
  +0.03 K.
- **Upgrade profile vs the 5 Dec planner (B5 vs Phase A MPC), 70 pairs:**

  | Scenario | Energy (range over seeds) |
  |---|---|
  | baseline | −0.54 % (−0.56 to −0.53) |
  | ambient −5 K | −0.34 % |
  | ambient +5 K | −0.75 % |
  | fouling | −1.10 % |
  | noise ×2 | −0.55 % |
  | priors ×0.7 / ×1.3 | −0.54 / −0.55 % |

  Every seed is lower.
  - Better in every scenario: every estimation metric (KF RMSE, NIS, every RLS parameter), the
    open-loop errors and the 1 h plan-vs-actual.
  - Worse: the 3 h plan-vs-actual T_top error, by 0.02–0.04 K in three scenarios (ambient
    ±5 K, fouling); it is −0.003 K in the other four.
  - Max T_top is +0.19 K (+0.49 K at ambient −5 K), still under the 55 °C hard ceiling. No
    time is spent above it apart from the +5 K warm start, which is identical in both runs.
- **Safety, all 70 episodes, against the same 70 shipped:**
  - Peltier cut by the STM32 (chiller-inhibit windows): 0 against 0;
  - safety rules triggered: 0 against 0;
  - planned drive-floor slack: 0;
  - decision failures: 0;
  - time in band: identical, 100 / 100 % (ambient +5 K: 99.9 / 98.7 % in both, inherited from
    the warm start);
  - time above 55 °C: identical (130 s at +5 K, the warm start, in both).
- **Honest debit:** the emulated Q_cold KPI is 0.4–1.2 % lower. A cooler drive loop moves less
  heat. It is a KPI, not an objective, and the cold tank stays in band as before.

### Observers (Phase C)

- **Descaling monitor:**
  - Fouling (UA_drive −30 % over 24 h): raised on 10/10 runs at 17.5 h. The true drop crossed
    15 % at 12.0 h, so the delay is 5.5 h on every seed. The delay comes from the design: a 3 h
    median level, two persistent 30-min bins, and a baseline learned in hours 1–7, when the
    ramp has already started.
  - False alarms: 0 in the 60 runs without fouling (1,440 simulated hours, including noise ×2
    and ±5 K).
- **Online plan-vs-actual (vs the KF), against the bench's offline value (vs the truth):** they
  agree within 0.004 K at 1 h and 3 h in every scenario.
  - At 5 min the online value reads 0.09 K instead of 0.01 K when the priors are wrong. There,
    the KF's own error in the first hour dominates.
  - Read the online metric as "plan against our best estimate". It is the instrument to check
    on the rig before trusting a smaller margin.

### Not proven

- **On the rig, the margin is only safe if the rig's model is as right as PlantSim's.** PlantSim
  is the planner's own model family, so this test favours a small margin.
- Recommendation: keep the shipped `planner.json` as the default. Run the profile on the rig
  only after the online plan-vs-actual shows a T_top bias well under 0.3 K over a day.
