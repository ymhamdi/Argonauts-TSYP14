# Since the 5 Dec pitch

What changed in the AI part (`edge_ai/`) between the 5 Dec pitch and 12 Dec, and what it is
worth.

**Every number below is SIMULATED.**
- The simulator is PlantSim (`security/tools/sim_nodes.py`, unmodified) on the design rig, the
  rig of the 16 Nov results. Each run is 24 h; seeds 1–10.
- None of it is rig or field data.
- Costs use the labelled placeholder tariff and the flat reference. There is no sourced STEG
  tariff.
- Every number comes from a run whose command, seeds and start times are saved next to it:
  - `results/2026-12-11_baseline/`: Phase A, the planner as pitched;
  - `results/2026-12-12_phaseB/`: every change, one at a time;
  - `results/2026-12-11_upgrade/`: before / after, with figures;
  - `results/2026-12-12_phaseC_mpc/`: the MPC terminal value and warm start (tried, not kept);
  - `results/2026-12-12_phaseC_gru/`: the GRU, trained on the GPU on the rig model's simulator
    data (not PlantSim).

## Defaults: unchanged

- `settings/planner.json` is untouched. The demo runs from the tag `demo-freeze-dec12`.
- Everything below is opt-in:
  - the profile `python -m edge_ai.planner --settings edge_ai/settings/planner.upgrade.json`;
  - or the individual keys.
- With the defaults, the harness reproduces the Phase A run exactly: 207 of 207 numeric values
  identical (`bench/harness_diff.py`). This was re-checked after Phase C, at `f6325fe`, and
  was again identical (`results/2026-12-12_phaseC_mpc/verification/`).
- All Python tests pass: 452 passed, 26 skipped, 0 failed.
- Why the defaults were not switched: see "What the numbers do not show".

## 1. Measured first (Phase A)

`bench/` is new. One command runs every planner metric: 7 scenarios × 10 seeds × 3 policies,
210 episodes. A seed sets PlantSim's sensor noise and a random 5-min start slot.

- **The −21 % of the pitch holds across seeds.**
  - MPC vs the fixed plan, paired: −20.9 % (per seed −21.0 to −20.8). The 16 Nov run
    reproduces to the watt-hour.
  - The spread is this small because PlantSim is deterministic apart from its noise. So this
    shows the result is not a one-seed accident. It does not show robustness on a real rig.
- **Against the fair reference the saving is −16.5 %.** That reference is the firmware's own
  thermostat, the design without the AI. The fixed plan is a hand-set demo plan.
- **Scenarios, MPC vs fixed:** −8.6 % (ambient −5 K) to −31.2 % (+5 K), and −27.4 % under
  fouling. The hot and cold tanks stay in band 100 % of the time (the +5 K start is inherited
  from the warm start).
- **Today's contract** (prototype sizes since 18 Nov): −18.2 % vs fixed and −15.0 % vs the
  thermostat. Only the MPC keeps the cold tank in band (97.9 %); the other two policies, 0 %.
- **Five weak spots, ranked:**
  1. The KF is inconsistent: NIS/dof 0.075 (1 expected), chi² coverage 4 % (95 % expected).
     Its R is 14× the simulated noise. On the bottom layer it is worse than the raw sensor.
  2. **A modelling bug in Stage 2.** The UA_drive regression ignores the exchanger law that the
     planner's own model uses, so it settles 3.7 % low on every seed. The model then
     over-predicts T_top by 0.16 K at 5 min and 0.78 K at 3 h; the plan is 0.16 K above the
     plant at every step.
  3. The cold-tank RLS drifts in steady state. Its three parameters scale together; drifts of
     +20–30 % occur mid-run.
  4. The end of every plan is not followed: the 3 h plan-vs-actual error is 0.52 K.
  5. Stage 3 is persistence only.

## 2. Changed, one at a time (Phase B)

Each change: an offline screen on 15 recorded episodes, then a closed-loop run of 70 MPC
episodes, paired with the previous step (same seed, same start, same noise). A change stays
only when every scenario agrees.

| Step | Opt-in setting | What it does | Energy vs the previous step | Verdict |
|---|---|---|---|---|
| B1 | `estimator.drive_exchanger_correction: true` | UA_drive regressed with the exchanger law: φ = T_drive − T_amb2 − Q/2G | +0.48 to +0.65 % | the model is right; kept for B1b and B5 |
| B1b | `estimator.lam_drive: 0.95` | UA_drive forgets in about 20 min instead of 3.3 h, so it follows fouling | 0.00 to −0.01 % (fouling −0.46 %) | kept |
| B2 | `estimator.lam_cold: 0.9995` | the cold RLS keeps what it learned (about 33 h of memory) | +0.00 to +0.01 % | kept |
| B3 | `estimator.r_temp: 1.8e-4`, `q_temp: 1e-5` | KF R = PlantSim's true 5 s window-mean noise; Q chosen for a consistent NIS | ±0.00 % | kept, with a trade-off |
| B5 | `drive_floor_margin_K: 0.0` (was 0.3) | the drive-floor headroom that only existed to absorb the B1 bias | −0.98 to −1.31 % | kept |

**What B1 taught.**
- Fixing the model alone costs 0.6 % energy, on every seed.
- The old bias made the plant run about 0.16 K below the plan's drive floor. That quietly spent
  half of the 0.3 K drive-floor margin.
- The 16 Nov margins were set after "the true inlet settled about 0.2 K under the plan". That
  was this bias.
- With the model right, the margin buys nothing, so B5 removes it. The 0.5 K margin above the
  STM32's 45 / 46 °C thresholds stays.

**The upgrade profile against the 5 Dec planner** (all 70 pairs; `results/2026-12-11_upgrade/summary.md`):

| Baseline scenario, 10 seeds | 5 Dec | Upgrade |
|---|---|---|
| Electricity (MPC) | 4463 Wh | **4439 Wh: −0.54 % on every seed** (−0.56 to −0.53) |
| MPC vs fixed plan / vs thermostat | −20.9 % / −16.5 % | −21.4 % / −16.9 % |
| Cost, placeholder / flat tariff | – | −0.60 % / −0.54 % |
| Time in band hot / cold; Peltier cut by the STM32 | 100 / 100 %; 0 | 100 / 100 %; 0 |
| KF RMSE (mean of 5 states) | 9.1 mK | **6.9 mK** |
| KF NIS/dof / chi² coverage | 0.07 / 4 % | **0.75 / 95 %** |
| UA_drive error (last 6 h) | 3.74 % | **0.04 %** |
| Cold RLS error (eta0 / eta_slope / UA_cold_eff) | 5.0 / 6.0 / 4.5 % | **3.2 / 3.9 / 2.8 %** |
| Model T_top error, open loop at 1 h / 3 h | 0.737 / 0.775 K | **0.011 / 0.011 K** |
| Plan vs actual T_top at 1 h | 0.158 K | **0.023 K** |

- **Energy in every scenario, on every seed:** −0.34 % (ambient −5 K) to −1.10 % (fouling).
- **Safety in every scenario:**
  - Peltier cut by the STM32: 0 before, 0 after;
  - safety rules triggered: 0 / 0;
  - decision failures: 0 / 0;
  - time in band: identical;
  - max T_top +0.19 K (+0.49 K at ambient −5 K), still under the 55 °C ceiling.
- **Debits:**
  - The emulated Q_cold KPI is 0.4–1.2 % lower, because a cooler drive loop moves less heat. The
    cold tank stays in band.
  - The 3 h plan-vs-actual error is 0.02–0.04 K worse in 3 scenarios.
  - In B3 the cold RLS gives back 0.2–0.6 points of B2's gain.

**On today's contract (prototype sizes): no energy gain.** 40 pairs in
`results/2026-12-12_phaseB/b5_contract_rig/`.

| Scenario | Energy, profile vs shipped |
|---|---|
| baseline | −0.02 % |
| ambient −5 K | +0.21 %, on every seed |
| ambient +5 K | −0.31 % |
| fouling | −1.10 % |

- On that rig the shipped bias was about 0.3 K, the whole margin. Removing the margin only pays
  back what the fix costs.
- The model gains are larger there: plan-vs-actual T_top at 1 h 0.297 → 0.026 K, KF RMSE 11.3 →
  6.9 mK.
- Safety is unchanged: 0 Peltier cuts and the same time in band.
- **On the prototype, the upgrade improves the model and what we can observe, not energy.**

## 3. Added (Phase C)

- **Online plan-vs-actual** (`plan_tracking.py`, opt-in `"plan_tracking": {"enabled": true}`).
  - It keeps each plan's predicted trajectory and scores it per horizon against the KF estimate.
    The service logs it hourly. An observer only: the decision is the same with it on or off.
  - On the bench it agrees with the offline, truth-based value within 0.004 K at 1 h and 3 h.
    It is the instrument that says whether the rig's model is good enough for the smaller
    margin.
- **Descaling monitor evaluated** (`health.py`, ported from the unmerged Stage 3 branch, opt-in
  `"descaling": {"enabled": true}`, off by default).
  - On a 30 %/24 h fouling ramp it raised the alert on 10 of 10 runs, 5.5 h after the true drop
    passed 15 %.
  - It raised 0 false alarms in the 60 runs without fouling, including noise ×2 and ±5 K
    (1,440 simulated hours).
- **Seasonal ambient forecasters** (`forecast.py`, ported, opt-in `--forecaster seasonal_naive`).
  - Offline on the bench they beat persistence at every horizon except 2 h: 0.002 K against
    0.11–0.85 K.
  - That is an upper bound. PlantSim's room is a noise-free 2 h sinusoid.
  - Closed loop (B4, 70 pairs on top of B3, `results/2026-12-12_phaseB/b4_forecast/`):
    - neutral: energy ±0.01 %, worst seed −0.07 %;
    - plan-vs-actual T_cold at 1 h 0.01 K better;
    - safety identical.
  - It meets the bar (skill > 0, closed loop not worse), so it stays wired in as an opt-in.
  - It is not in the profile: its 2 h period is the simulator's, and a real room's daily cycle is
    unmeasured.
- **Tooling.**
  - `planner --settings <file>`.
  - Bench tools: `screen.py`, `compare.py`, `before_after.py`, `plots.py`, `harness_diff.py`,
    `planner_check.py`.
  - The figures (a)–(e) for the slides.

## 4. Tried and not kept, or not done

- **Not kept:**
  - `cold_max_trace` (RLS covariance bound): no effect on any metric.
  - KF R = 4e-4: lower RMSE than the chosen setting but inconsistent (NIS/dof 0.38).
  - KF q ≤ 5e-6: lower RMSE, but the worst error with priors ×0.7 rose from 0.21 K to
    0.30–0.56 K.
- **MPC terminal value: tried, not kept** (`results/2026-12-12_phaseC_mpc/`, opt-in
  `"terminal_value": {"enabled": true}`, off by default).
  - Why it was tried: the 3 h error is the plan's own tail. With nothing valuing the end state,
    the last steps use up stored heat and cold, but they are never executed: the plan is redone
    every 5 min.
  - What it does: charges the plan for the stored energy it uses up by the horizon end, at the
    horizon's lowest price.
  - B6, 70 pairs on top of the profile:
    - energy ±0.00 % in every scenario (worst seed ±0.02 %);
    - 59 of 70 episodes bit-identical;
    - safety and every model metric identical, including the 3 h error.
  - Pricing at the mean instead: energy unchanged (3 seeds). The 3 h error rises from 0.39 to
    1.85 K, because the tail now stores energy for after the horizon.
  - So the step that is sent does not depend on the tail. The 17 Nov Stage 3 branch found the
    same with a 24 h horizon.
- **MPC warm start: measured, not built.**
  - HiGHS is 0.036 s of a 0.143 s solve; the rest is cvxpy compilation.
  - A whole decision takes at most 3.9 s, or 1.3 % of its period, even with 10 episodes running
    in parallel.
  - cvxpy reuses a solution only within the same problem object, and the MPC rebuilds its
    problem every decision.
- **Stage 3 GRU: trained on the GPU, not wired in** (`results/2026-12-12_phaseC_gru/`).
  **Trained on simulator data**: the rig model under on/off thermostats, 24 days, 15-min steps.
  - The setup: torch 2.14.1 + CUDA 13.0 on the laptop GPU; 40 epochs in 1.8–2.0 s; 3 seeds;
    each scored on 3 held-out days from another seed.
  - It forecasts the tank states. Its RMSE is 0.10–0.19 K up to 2 h ahead, about a fifth of
    persistence's (0.38–0.97 K; ratio 0.17–0.23).
  - Persistence is a weak baseline against a cycling thermostat.
  - The validation loss was still falling at epoch 40.
  - The planner does not use it, for two reasons:
    - it predicts the tanks with its own physical model, so it only forecasts the ambients;
    - on PlantSim's 2 h sinusoid a seasonal-naive forecast already scores 0.002 K there.
  - `make_forecaster("gru")` still refuses. The GRU needs recorded rig telemetry to mean
    anything.

## What the numbers do not show

- **The simulator is the planner's own model family.** A model fix looks perfect here
  (0.011 K); the rig will not be that kind. This is the main reason the margin (B5) is not the
  default: run the profile on the rig only after the online plan-vs-actual shows a T_top bias
  well under 0.3 K over a day.
- **R in B3 is PlantSim's noise.** On the rig, take it from the measured window variance.
- **The fouling scenario compresses months into 24 h.** That is why `lam_drive` matters here;
  at a real fouling rate the shipped forgetting would not lag.
- **Seeds vary noise and start time only.** They do not vary weather, load or sensor bias, so
  the narrow spreads (±0.0x %) say "not an accident", not "robust".
- **The energy gain since the pitch is small and depends on the rig.**
  - Design rig: −0.3 % to −1.1 %, on every seed.
  - Today's prototype contract: about 0 (+0.21 % at ambient −5 K); it gains only under fouling
    (−1.1 %).
  - The gain is large in model quality on both rigs, and that is what makes the energy numbers
    trustworthy.

## Reproduce

```bash
# before: Phase A (210 episodes, about 1 h on 20 cores)
.venv/Scripts/python.exe edge_ai/bench/run.py --out edge_ai/results/2026-12-11_baseline --workers 6
# after: the profile (MPC, 70 episodes). The exact command is in
# edge_ai/results/2026-12-12_phaseB/b5_margin/meta.json; its --cfg is the profile's new keys
.venv/Scripts/python.exe edge_ai/bench/run.py --out <dir> --policies mpc --cfg '{"estimator": {"drive_exchanger_correction": true, "lam_drive": 0.95, "lam_cold": 0.9995, "r_temp": 0.00018, "q_temp": 1e-05}, "drive_floor_margin_K": 0.0, "descaling": {"enabled": true}, "plan_tracking": {"enabled": true}}'
# paired comparison, summary, figures
.venv/Scripts/python.exe edge_ai/bench/compare.py edge_ai/results/2026-12-11_baseline <dir>
.venv/Scripts/python.exe edge_ai/bench/before_after.py --after <dir> --out <out>
.venv/Scripts/python.exe edge_ai/bench/plots.py --before edge_ai/results/2026-12-11_baseline --after <dir> \
    --forecast edge_ai/results/2026-12-12_phaseB/forecast_offline_baseline.json --out <out>/figures
```
