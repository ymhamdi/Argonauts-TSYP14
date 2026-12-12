# Offline screen of estimator settings (SIMULATED)

Open-loop replay of recorded closed-loop MPC episodes through candidate `RigEstimator` settings.
It is a cheap filter only. A setting is kept only after a closed-loop bench matrix
(`../b1_*`, `../b2_*`, ...). PlantSim, design rig, 24 h. None of this is rig or field data.

## How it was made

```bash
# 15 recordings: seeds 1,2,3 x {baseline, noise_x2, fouling_UAdrive_-30pct, priors_x0.7, priors_x1.3},
# MPC with the shipped planner.json, random start (bench seed rule), design-v4 rig
.venv/Scripts/python.exe edge_ai/bench/screen.py record --out <dir> --workers 8

# candidates_1.json -> screen_1_kf_cold_drive.json (12 Dec 00:36)
.venv/Scripts/python.exe edge_ai/bench/screen.py eval --out <dir> --candidates candidates_1.json --workers 14
# candidates_2.json -> screen_2_lam_drive.json (12 Dec 00:42)
.venv/Scripts/python.exe edge_ai/bench/screen.py eval --out <dir> --candidates candidates_2.json --workers 10

# candidates_3.json -> screen_3_kf_on_stack.json (12 Dec 00:53): KF R/Q on top of drive + lam_drive 0.95 + lam_cold 0.9995
.venv/Scripts/python.exe edge_ai/bench/screen.py eval --out <dir> --candidates candidates_3.json --workers 6

# the tables
.venv/Scripts/python.exe edge_ai/bench/screen_table.py screen_1_kf_cold_drive.json > screen_1_table.txt
```

The recordings themselves (about 16 MB each) are not committed. They are reproduced
bit for bit by the record command (fixed seeds, deterministic PlantSim). Sanity check: the
`base` candidate (`{}`, the shipped settings) reproduces every recorded estimate exactly
(`replay_identical: True` on all 15).

## What the screen says (n = 3 seeds per scenario)

- **Drive exchanger law** (`drive_exchanger_correction`):
  - Baseline, noise and prior scenarios: UA_drive error goes from 3.7 % to about 0.01 %. The
    open-loop T_top error falls from 0.74 K to 0.01–0.03 K at 1 h, and from 0.78 K to 0.01–0.03 K
    at 3 h.
  - **Fouling scenario: worse alone.** UA_drive error goes from 2.95 % to 6.06 %, and the T_top
    error at 1 h from 0.47 K to 0.96 K. The shipped −3.7 % bias was partly cancelling the RLS's
    lag behind a 30 %/24 h ramp (λ = 0.995 per 60 s window, about 3.3 h of memory).
- **UA_drive forgetting** (`lam_drive`, with the exchanger law):

  | λ | UA_drive error, fouling | T_top error at 1 h, fouling | T_top error at 1 h, baseline |
  |---|---|---|---|
  | 0.98 | 1.58 % | 0.42 K | 0.010 K |
  | 0.95 | 0.65 % | 0.29 K | 0.012 K |
  | 0.90 | 0.34 % | 0.24 K | 0.016 K |

  The 3 h fouling error stays at about 0.8 K for every λ. It is the fouling that happens during
  the horizon, which a constant-parameter model cannot know. λ = 0.95 (about 20 min of memory)
  was taken to the closed loop.

  Caveat: the scenario compresses fouling into 24 h. Real fouling builds over weeks, where the
  shipped λ would not lag.
- **Cold RLS forgetting** (`lam_cold`): every scenario improves.

  | lam_cold | eta0 mean error, last 6 h | eta_slope | UA_cold_eff |
  |---|---|---|---|
  | shipped (0.995) | 2.1 % | 3.7 % | 1.4 % |
  | 0.999 | 1.3 % | 2.7 % | 0.7 % |
  | 0.9995 | 1.3 % | 2.6 % | 0.65 % |
  | 1.0 | 1.25 % | 2.55 % | 0.6 % |

  The T_cold open-loop error at 1 h goes from 0.246 K to 0.21 K. `cold_max_trace` 1.0 changed
  nothing.
- **KF R / Q** (with the exchanger law). It is a trade-off, not a free win:
  - R = 1.8e-4 K² is the true variance of a 5 s window mean in PlantSim ((0.03 K)²/5). With
    q = 1e-5 the filter is calibrated in the baseline: NIS/dof 0.75 and 95 % chi² coverage 95 %.
    Shipped it is 0.075 / 4 %, and 0.05 / 1 % with the exchanger law. RMSE goes from 7.5 to
    6.9 mK.
  - Smaller q lowers the RMSE further but raises the worst error when the priors are wrong
    (priors ×0.7: max |err| goes from 0.21 K to 0.38 K at q = 2e-6) and when the model lags
    (fouling).
  - Under noise ×2, any fixed R that is right for nominal noise is 4× too small.
- **KF R / Q on top of the estimator stack** (`screen_3_table.txt`): once the drive lag is fixed,
  a smaller q no longer hurts the fouling scenario.
  - R = 1.8e-4, q = 1e-5 lowers the RMSE in all 5 scenarios: baseline 7.50 → 6.88 mK, fouling
    7.50 → 6.89 mK, noise ×2 13.57 → 12.19 mK. NIS/dof is 0.75 in the baseline and fouling.
  - The worst error with priors ×0.7 goes from 0.21 to 0.24 K.
  - R = 4e-4 gives a lower RMSE but NIS/dof 0.38, so it was not taken.
  - Taken to the closed loop as B3.
