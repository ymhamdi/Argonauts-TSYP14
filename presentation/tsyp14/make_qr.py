"""Make a deck QR code: one inline SVG (crisp at any size), as src/qr-*.svg expect.

    pip install segno
    python presentation/tsyp14/make_qr.py URL presentation/tsyp14/src/qr-dashboard.svg [--png out.png]

Then python presentation/tsyp14/build.py. Only needed if the URL changes (another ngrok account).
"""
from __future__ import annotations

import argparse
import pathlib

import segno


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out")
    ap.add_argument("--png", help="also a PNG (to print or to send)")
    a = ap.parse_args()
    q = segno.make(a.url, error="m", micro=False)
    m = [list(r) for r in q.matrix]
    n = len(m)
    d = []
    for y, row in enumerate(m):                  # one <path> of horizontal runs, 2-module quiet zone
        x = 0
        while x < n:
            if row[x]:
                s = x
                while x < n and row[x]:
                    x += 1
                d.append(f"M{s} {y}h{x - s}v1h-{x - s}z")
            else:
                x += 1
    svg = (f'<svg class="qr" viewBox="-2 -2 {n + 4} {n + 4}" shape-rendering="crispEdges" role="img" '
           f'aria-label="QR code: {a.url}"><rect x="-2" y="-2" width="{n + 4}" height="{n + 4}" fill="#fff"/>'
           f'<path fill="#060A13" d="{"".join(d)}"/></svg>')
    pathlib.Path(a.out).write_text(svg + "\n", encoding="utf-8", newline="\n")
    if a.png:
        q.save(a.png, scale=16, border=4)
    print(f"{a.out}: {a.url} (version {q.version}, {n} modules)")


if __name__ == "__main__":
    main()
