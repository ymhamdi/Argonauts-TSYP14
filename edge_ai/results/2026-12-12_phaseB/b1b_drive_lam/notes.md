## B1b verdict: kept (SIMULATED)

Change on top of B1: `"lam_drive": 0.95`, the UA_drive RLS forgetting (about 20 min of memory
instead of about 3.3 h). MPC only, 7 scenarios × 10 seeds. Paired with the Phase A MPC runs in
`compare_vs_baseline.md`.

- **Fouling:** the B1 regression is gone.
  - UA_drive error over the last 6 h is 2.28 points lower than shipped (B1 alone: 3.12 points
    higher).
  - Open-loop T_top error at 1 h is 0.18 K lower than shipped.
  - Energy +0.02 % [+0.01, +0.04].
- **Other scenarios:** the same as B1. The model is right (UA_drive error −3.7 points, open-loop
  T_top at 1 h −0.57 to −0.88 K, plan-vs-actual at 1 h −0.10 to −0.15 K), and energy is +0.56 to
  +0.65 % for the reason given in `../b1_drive/notes.md`.
- The screen showed the cost of faster forgetting without fouling to be ≤ 6 mK at 1 h.
