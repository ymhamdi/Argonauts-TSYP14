"""Checks that two harness ``summary.json`` files hold the same numbers (SIMULATED runs).

It compares every numeric value except timing (solve and wall time) and provenance (command,
commit, output path). Use it to check that the shipped defaults still reproduce a reference
harness run exactly after a change.

    python edge_ai/bench/harness_diff.py <new summary.json> <reference summary.json>

Exit code 0 when there is no difference, 1 otherwise.
"""

from __future__ import annotations

import json
import sys

SKIP = ("solve", "wall", "time_s", "command", "commit", "head", "generated", "out", "branch", "elapsed", "run_s",
        "started")


def diff(a, b) -> tuple[int, list]:
    diffs: list = []
    n = 0

    def walk(x, y, path):
        nonlocal n
        if any(s in path.lower() for s in SKIP):
            return
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                if k not in x or k not in y:
                    diffs.append((f"{path}/{k}", "missing on one side"))
                else:
                    walk(x[k], y[k], f"{path}/{k}")
        elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            for i, (u, v) in enumerate(zip(x, y)):
                walk(u, v, f"{path}[{i}]")
        elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
            n += 1
            if x != y:
                diffs.append((path, x, y))
        elif x != y and not isinstance(x, str):
            diffs.append((path, str(x)[:60], str(y)[:60]))

    walk(a, b, "")
    return n, diffs


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    a, b = (json.load(open(p, encoding="utf-8")) for p in argv[:2])
    n, d = diff(a, b)
    print(f"numeric values compared: {n}, differences: {len(d)}" + (" -> IDENTICAL" if not d else ""))
    for x in d[:20]:
        print(" ", x)
    return 0 if not d else 1


if __name__ == "__main__":
    sys.exit(main())
