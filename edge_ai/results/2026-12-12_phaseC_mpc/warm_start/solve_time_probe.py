"""Where does an MPC solve's time go: cvxpy compile vs HiGHS? (shipped planner.json, 1 thread)."""
import calendar, sys, time, numpy as np, cvxpy as cp
sys.path.insert(0, "edge_ai")
from edge_ai.rig import CONFIG_DIR, RigSpec, RigTheta, load_json, loop_coeffs, affine
from edge_ai import rig_mpc
from edge_ai.tariff import Tariff
T0 = calendar.timegm((2026, 11, 16, 0, 0, 0))
spec = RigSpec.from_contract(); th = RigTheta.from_spec(spec)
stats = []
orig = cp.Problem.solve
def spy(self, *a, **k):
    t = time.perf_counter(); r = orig(self, *a, **k); tot = time.perf_counter() - t
    stats.append((tot, self.compilation_time or 0.0, self.solver_stats.solve_time or 0.0))
    return r
cp.Problem.solve = spy
cfg = dict(load_json(CONFIG_DIR / "planner.json")); cfg["solver_threads"] = 1
mpc = rig_mpc.RigMPC(spec, cfg, Tariff.load())
for hour, (top, bot, cold) in [(2, (50, 48, 11)), (10, (49, 47, 11.5)), (18, (52, 50, 10.5)), (14, (48, 46.5, 12.0)), (6, (47.5, 46, 11.8))]:
    x0 = np.array(list(np.linspace(top, bot, spec.n_layers)) + [cold])
    lc = loop_coeffs(spec, th, spec.flow_max_hot * 0.6)
    for rep in range(2):
        t = time.perf_counter()
        mpc.solve(x0, th, T0 + hour * 3600, 24.0, 23.0, affine(lc.T_drive, top, 24.0, 23.0), False)
        wall = time.perf_counter() - t
s = np.array(stats)
print(f"{len(s)} MILP solves (one per pump_1 candidate), per solve: total {np.median(s[:,0]):.3f} s median, "
      f"cvxpy compile {np.median(s[:,1]):.3f} s, HiGHS {np.median(s[:,2]):.3f} s; "
      f"HiGHS share {100*s[:,2].sum()/s[:,0].sum():.0f} %; max HiGHS {s[:,2].max():.3f} s")
