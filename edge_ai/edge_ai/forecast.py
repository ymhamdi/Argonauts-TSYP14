"""Stage 3 for the two room temperatures (opt-in; the default stays persistence).

Ported from the unmerged Stage 3 forecaster branch (17 Nov) onto contract v4 / today's planner;
the seasonal-naive baseline and the time-based evaluation follow the earlier GRU branch's method.

Methods, one or more channels on a fixed step dt, forecast k = 1..H steps ahead from data up
to now:

* ``persistence``:      y(t + k dt) = y(t)
* ``seasonal_naive``:   y(t + k dt) = y(t + k dt - P), P = the period (one day for a real room;
  PlantSim's room temperature has a 2 h cycle, rig_model.AMB_PERIOD). On periodic data this,
  not persistence, is the bar any learned model has to clear;
* ``seasonal_damped``:  seasonal naive + today's anomaly, decaying:
  y(t + k dt) = s_k + phi^k (y(t) - s_0), s_k = y(t + k dt - P).

``benchmark`` splits by time (train = the first part, test = the rest, never shuffled) and
reports RMSE / MAE per horizon step, with the skill against persistence (1 - RMSE / RMSE_pers).

``History`` + ``AmbientForecaster`` are what the planner uses when planner.json "forecaster" is
"seasonal_naive" or "seasonal_damped" (period ``forecaster_period_s``): until one period of
history exists it falls back to persistence and says so (``fallback``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

import numpy as np

METHODS = ("persistence", "seasonal_naive", "seasonal_damped")


# ---------------------------------------------------------------------------- methods
def forecast(method: str, X: np.ndarray, i: int, H: int, period: int = 0, phi: float = 0.0) -> np.ndarray:
    """Forecast rows i .. i+H-1 of X (steps x channels) from rows < i. ``period`` in steps."""
    last = X[i - 1]
    if method == "persistence" or period <= 0 or i - period - 1 < 0:
        return np.repeat(last[None, :], H, axis=0)
    k = np.arange(H)
    seas = X[i - period + (k % period)]            # same phase in the last full period (k >= period wraps)
    if method == "seasonal_naive":
        return seas
    if method == "seasonal_damped":
        anomaly = last - X[i - 1 - period]
        return seas + (phi ** (k + 1))[:, None] * anomaly[None, :]
    raise ValueError(f"unknown method {method!r}")


def fit_phi(X: np.ndarray, period: int, H: int, origins: Sequence[int]) -> float:
    """phi of seasonal_damped by grid search on the training origins (RMSE)."""
    best, best_err = 0.0, math.inf
    for phi in (0.0, 0.5, 0.8, 0.9, 0.95, 0.97, 0.98, 0.99, 0.995, 1.0):
        err = np.mean([np.mean((forecast("seasonal_damped", X, i, H, period, phi) - X[i:i + H]) ** 2)
                       for i in origins])
        if err < best_err:
            best, best_err = phi, err
    return best


def benchmark(X: np.ndarray, step_s: float, H: int, period_s: float, train_frac: float = 0.7,
              origin_every: int = 6, channels: Optional[Sequence[str]] = None) -> dict[str, Any]:
    """Time-based split; RMSE / MAE per horizon step for every method, on the test part only."""
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    n, P = len(X), int(round(period_s / step_s))
    split = int(n * train_frac)
    first = max(split, P + 1)
    test = [i for i in range(first, n - H + 1, origin_every)]
    train = [i for i in range(P + 1, split - H + 1, origin_every)]
    if not test or not train:
        raise ValueError("series too short for this horizon / period / split")
    phi = fit_phi(X, P, H, train)
    out: dict[str, Any] = {"step_s": step_s, "horizon_steps": H, "period_s": period_s, "phi": phi,
                           "n_steps": n, "train_steps": split, "test_origins": len(test),
                           "channels": list(channels or [f"ch{c}" for c in range(X.shape[1])])}
    for m in METHODS:
        e = np.stack([forecast(m, X, i, H, P, phi) - X[i:i + H] for i in test])   # origins x H x channels
        out[m] = {"rmse": float(np.sqrt(np.mean(e ** 2))), "mae": float(np.mean(np.abs(e))),
                  "rmse_per_channel": np.sqrt(np.mean(e ** 2, axis=(0, 1))).round(4).tolist(),
                  "rmse_per_step": np.sqrt(np.mean(e ** 2, axis=(0, 2))).round(4).tolist()}
    for m in METHODS[1:]:
        out[m]["skill_vs_persistence"] = round(1.0 - out[m]["rmse"] / out["persistence"]["rmse"], 4)
    out["best"] = min(METHODS, key=lambda m: out[m]["rmse"])
    return out


# ---------------------------------------------------------------------------- the planner's forecaster
class History:
    """Channels sampled on a fixed grid of ``step_s`` (the mean of the observations in each slot)."""

    def __init__(self, n_ch: int, step_s: float, keep_s: float):
        self.n_ch, self.step_s = n_ch, float(step_s)
        self.keep = int(math.ceil(keep_s / step_s)) + 2
        self.slots: dict[int, tuple[np.ndarray, int]] = {}

    def add(self, t: float, values: Sequence[float]) -> None:
        v = np.asarray(values, float)
        if not np.all(np.isfinite(v)):
            return
        k = int(t // self.step_s)
        s, n = self.slots.get(k, (np.zeros(self.n_ch), 0))
        self.slots[k] = (s + v, n + 1)
        for old in [j for j in self.slots if j < k - self.keep]:
            del self.slots[old]

    def array(self, t: float) -> tuple[np.ndarray, int]:
        """Completed slots up to the one containing t, gaps filled with the previous value;
        returns (X, number of slots that are real data)."""
        k_now = int(t // self.step_s)
        ks = sorted(j for j in self.slots if j <= k_now)
        if not ks:
            return np.zeros((0, self.n_ch)), 0
        rows, prev, real = [], None, 0
        for j in range(ks[0], k_now + 1):
            if j in self.slots:
                s, n = self.slots[j]
                prev, real = s / n, real + 1
            rows.append(prev)
        return np.asarray(rows), real

    def checkpoint(self) -> dict:
        return {"step_s": self.step_s, "slots": [[k, s.tolist(), n] for k, (s, n) in self.slots.items()]}

    def restore(self, ck: Mapping[str, Any]) -> None:
        self.slots = {int(k): (np.asarray(s, float), int(n)) for k, s, n in ck.get("slots", [])}


@dataclass
class AmbientForecaster:
    """The two room temperatures (T_amb site1 / site2) over the MPC horizon (``ambients``)."""

    method: str = "persistence"
    step_s: float = 300.0
    period_s: float = 86400.0
    phi: float = 0.98

    def __post_init__(self):
        if self.method not in METHODS:
            raise ValueError(f"unknown forecaster {self.method!r} (one of {METHODS})")
        self.name = self.method
        self.hist = History(2, self.step_s, self.period_s + 3600.0)
        self.fallback = self.method != "persistence"

    def observe(self, t: float, est: Any) -> None:
        self.hist.add(t, (est.last.get("Ta1", math.nan), est.last.get("Ta2", math.nan)))

    def ambients(self, est: Any, H: int, t: Optional[float] = None) -> tuple[np.ndarray, np.ndarray]:
        now = (est.last.get("Ta1", 25.0), est.last.get("Ta2", 25.0))
        P = int(round(self.period_s / self.step_s))
        X, real = self.hist.array(t) if t is not None else (np.zeros((0, 2)), 0)
        self.fallback = self.method != "persistence" and (real < P + 2 or len(X) < P + 2)
        if self.method == "persistence" or self.fallback:
            return np.full(H, now[0]), np.full(H, now[1])
        X = X.copy()
        X[-1] = now                                    # the current window, not the slot's partial mean
        f = forecast(self.method, X, len(X), H, P, self.phi)
        return f[:, 0], f[:, 1]

    def checkpoint(self) -> dict:
        return {"method": self.method, "hist": self.hist.checkpoint()}

    def restore(self, ck: Mapping[str, Any]) -> None:
        if ck.get("method") == self.method and "hist" in ck:
            self.hist.restore(ck["hist"])
