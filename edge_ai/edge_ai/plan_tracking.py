"""Online plan-vs-actual. Opt-in: planner.json "plan_tracking": {"enabled": true}. Observer only.

It keeps every decision's predicted trajectory (``Plan.T_pred``, one column per decision period).
When the 5 s window at t_decision + h x period arrives, it compares the prediction for that time
with the estimator's state. The Kalman estimate is the best stand-in for the truth that exists
online; on the bench simulator it is within about 0.01 K of the truth.

It keeps a running RMSE and bias per horizon for T_top and T_cold. With replanning every
period, this is the error of a plan that later plans superseded, which is the same definition
as the bench's offline ``plan_vs_actual``. Nothing it computes feeds back into the plan.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Optional

import numpy as np

DEFAULTS: dict[str, Any] = {"enabled": False, "horizons_steps": [1, 3, 6, 12, 24, 36], "max_lag_s": 30.0}
_STATES = ("T_top", "T_cold")


class PlanTracker:
    def __init__(self, ix_cold: int, period_s: float, cfg: Optional[Mapping[str, Any]] = None):
        c = {**DEFAULTS, **dict(cfg or {})}
        self.hz = sorted({int(h) for h in c["horizons_steps"] if int(h) >= 1})
        self.max_lag_s = float(c["max_lag_s"])
        self.dt = float(period_s)
        self.ic = int(ix_cold)
        self.pending: list[tuple[float, int, float, float]] = []   # (t_target, h, T_top pred, T_cold pred)
        self.acc = {h: {"n": 0, **{f"{k}_{s}": 0.0 for s in _STATES for k in ("sum", "sumsq")}} for h in self.hz}
        self.skipped = 0

    def on_decision(self, t: float, T_pred: Optional[np.ndarray]) -> None:
        if T_pred is None:
            return
        for h in self.hz:
            if h < T_pred.shape[1]:
                self.pending.append((t + h * self.dt, h, float(T_pred[0, h]), float(T_pred[self.ic, h])))
        self.pending.sort(key=lambda r: r[0])

    def on_window(self, t: float, x: Optional[np.ndarray]) -> None:
        if x is None:
            return
        while self.pending and self.pending[0][0] <= t + 1e-6:
            t_target, h, p_top, p_cold = self.pending.pop(0)
            if t - t_target > self.max_lag_s:   # a gap in the data: no window near the target time
                self.skipped += 1
                continue
            a = self.acc[h]
            for s, e in (("T_top", p_top - float(x[0])), ("T_cold", p_cold - float(x[self.ic]))):
                if math.isfinite(e):
                    a[f"sum_{s}"] += e
                    a[f"sumsq_{s}"] += e * e
            a["n"] += 1

    def summary(self) -> dict:
        out: dict[str, Any] = {}
        for h in self.hz:
            a, n = self.acc[h], self.acc[h]["n"]
            row: dict[str, Any] = {"steps": h, "n": n}
            for s in _STATES:
                row[s] = {"rmse": math.sqrt(a[f"sumsq_{s}"] / n) if n else None,
                          "bias": a[f"sum_{s}"] / n if n else None}
            out[f"{h * self.dt / 60:g}min"] = row
        return {"vs": "estimator state (KF)", "horizons": out, "pending": len(self.pending), "skipped": self.skipped}

    def checkpoint(self) -> dict:
        return {"acc": {str(h): dict(a) for h, a in self.acc.items()}, "pending": [list(p) for p in self.pending],
                "skipped": self.skipped}

    def restore(self, ck: Mapping[str, Any]) -> None:
        for h, a in dict(ck.get("acc") or {}).items():
            if int(h) in self.acc:
                self.acc[int(h)].update(a)
        self.pending = sorted((float(p[0]), int(p[1]), float(p[2]), float(p[3])) for p in ck.get("pending") or []
                              if int(p[1]) in self.acc)
        self.skipped = int(ck.get("skipped", 0))
