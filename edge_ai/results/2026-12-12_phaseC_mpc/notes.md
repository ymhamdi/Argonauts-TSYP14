# MPC terminal value and warm start (SIMULATED)

PlantSim, design rig, 24 h episodes, seeds 1–10 with a random start slot, the bench's 7
scenarios. None of it is rig or field data. The code is commit `b81600b`.

## Why it was tried

Every 3 h plan coasts at its end:

- `terminal_value/tail_analysis_shipped_s1.txt`: shipped settings, baseline, seed 1, 180 decisions.
- The planned T_cold rises from −0.05 K (2 h) to +0.12 K (3 h), and the planned T_top drops
  0.07 K over the last 3 steps (both against the start state, mean over decisions). The executed
  trajectory stays flat (±0.001 K).
- Nothing in the objective values the state at the end of the horizon, so the cheapest plan
  uses up stored heat and cold just before the end.
- This tail is what the 3 h plan-vs-actual error measures:
  - 0.52 K in the baseline with the upgrade profile;
  - 0.39 K on seeds 1–3, which are the pairs in the screen below.

## What was added (opt-in, off by default)

`planner.json` key `"terminal_value": {"enabled": true, "price": "min" | "mean", "weight": 1.0}`,
implemented in `RigMPC._terminal_value`:

- The plan is charged for the stored energy it uses up by the end of the horizon, at what
  buying it back costs:
  - hot layers: C_hot/n per K (resistive heater);
  - cold tank: P_peltier·dt / (its temperature drop per full-power step), which is the model's
    own Peltier term, i.e. the COP at the current lift.
- The term is linear, so the problem stays a MILP.
- `price`:
  - `min` (default): the horizon's cheapest price. Stored energy is never valued above what it
    costs at the cheapest step.
  - `mean`: the horizon's average price, a load-shifting variant.
- Absent key or `enabled: false`: the identical problem as before.
- Tests: `edge_ai/tests/test_terminal_value.py`, 3 passed.
  - Absent and disabled give the same plan.
  - Enabled keeps at least as much stored energy at the end.
  - A bad `price` is refused.

## Results

### B6: the upgrade profile (B5) + `terminal_value` with min price, 70 MPC episodes vs B5, paired

`b6_terminal_value/` (command and seeds in `meta.json`; table in `compare_vs_b5_margin.md`).
The first launch stopped after 30 of 70 episodes with no Python error (see the log). The same
command was re-run and the bench skipped the 30 saved episodes. The log has both runs.

| Scenario (n = 10) | Energy vs B5, mean [range] | Time in band | 3 h plan-vs-actual T_top |
|---|---|---|---|
| baseline | +0.00 % [+0.00, +0.01] | identical | 0.521 K, identical |
| ambient +5 K | +0.00 % [+0.00, +0.00] | identical | 0.483 K, identical |
| ambient −5 K | +0.00 % [+0.00, +0.00] | identical | 0.603 K, identical |
| noise ×2 | −0.00 % [−0.01, +0.00] | identical | 0.521 K, identical |
| fouling −30 % | −0.00 % [−0.02, +0.02] | identical | 0.528 K, identical |
| priors ×0.7 | −0.00 % [−0.01, +0.00] | identical | 0.521 K, identical |
| priors ×1.3 | −0.00 % [−0.02, +0.01] | identical | 0.521 K, identical |

- **59 of 70 episodes are bit-identical to B5.** Heater energy is identical in all 70.
- Peltier energy moves by −1.03 to +0.77 Wh per day, out of about 290 Wh.
- The cost under the placeholder tariff moves by −0.023 % to +0.027 %.
- Max T_top and the KF error are unchanged.

### Screen: the same with mean price, baseline, seeds 1–3

`screen_mean_price/` (command in `meta.json`; table in `compare_vs_b5_margin.md`).

- Energy −0.00 % [−0.01, +0.00]; time in band identical.
- **3 h plan-vs-actual T_top 0.389 → 1.852 K** (+0.79 to +2.79 K).
- The plan's tail now stores heat and cold for after the horizon, which is never executed.
- Single decisions show the same thing (`terminal_value/single_decision_probe.txt`):
  - At 14:00, the plan's 3 h end state against the start: hot tank +6.5 K and cold tank
    −4.0 K with the term; −1.1 K and −0.3 K without it.
  - Yet the duties sent at step 0 are identical (heater 0.502, Peltier 0.853).

### Warm start: measured, not built

`warm_start/`:

- **Per MILP solve on a quiet CPU (30 solves, shipped settings):**
  - 0.143 s median in total;
  - cvxpy compilation 0.105 s;
  - HiGHS 0.036 s (22 %; the slowest 0.064 s).
- **Under bench load** (B5, 20,160 decisions, 10 episodes in parallel on 20 cores): a decision
  (3 pump_1 candidates) takes 1.81 s median and 3.90 s at worst, 1.3 % of the 300 s period.
- A MIP warm start can only shorten the HiGHS part, so it would save at most about 0.04 s per
  solve.
- With cvxpy it would also need a rewrite:
  - cvxpy reuses a previous HiGHS solution only inside the same `Problem` object;
  - the MPC builds a new one every decision, because A, B, the big-M bounds and the
    linearisation change each time.
  - `warm_start=True` would therefore do nothing as the code stands.

## Verdict

- **Terminal value: not kept.**
  - With min price it changes nothing measurable: 70 pairs, ±0.02 % at worst, safety and every
    model metric identical.
  - With mean price it only distorts the part of the plan that is never executed.
  - The first step, the only one sent, does not depend on the plan's last steps over a 3 h
    horizon. The 17 Nov Stage 3 branch had found the same for a 24 h horizon.
  - It stays in the code as an opt-in, off by default, not in the upgrade profile.
- **Warm start: not built.** The solver is 22 % of a 0.14 s solve, and the whole decision is
  ≤ 1.3 % of its period even under heavy load.
- **The 3 h plan-vs-actual error is the finite horizon's tail, not a model error.** Read the 1 h
  figure (0.023 K) for model quality.

## Reproduce

```bash
# B6 (about 40 min at 10 workers): the command in b6_terminal_value/meta.json
# mean-price screen: the command in screen_mean_price/meta.json
python edge_ai/bench/compare.py edge_ai/results/2026-12-12_phaseB/b5_margin edge_ai/results/2026-12-12_phaseC_mpc/b6_terminal_value --out <file>.json
# probes, from the repo root
python edge_ai/results/2026-12-12_phaseC_mpc/terminal_value/single_decision_probe.py
python edge_ai/results/2026-12-12_phaseC_mpc/warm_start/solve_time_probe.py
# tail analysis: needs a recording from edge_ai/bench/screen.py record (see ../2026-12-12_phaseB/screen/README.md)
python edge_ai/results/2026-12-12_phaseC_mpc/terminal_value/tail_analysis.py <dir>/baseline__mpc__s1.pkl
```

## Verification (code at `f6325fe`)

- `verification/harness_diff.txt`: with the shipped defaults the harness reproduces the Phase A
  harness run (`../2026-12-11_baseline/harness_default/`) exactly: 207 of 207 numeric values
  identical.
- `verification/tests.txt`: 452 passed, 26 skipped, 0 failed across the Python suites. Before
  Phase C it was 446 / 29 / 0; the change is the 3 GRU tests (they need torch, now installed)
  and the 3 terminal-value tests.
