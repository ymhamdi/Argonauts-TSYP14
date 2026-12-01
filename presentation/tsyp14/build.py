"""Build presentation/tsyp14/index.html: one self-contained file that works offline.

    python presentation/tsyp14/build.py

Edit src/deck.html, never index.html. The build inlines the fonts (fonts/*.woff2, SIL OFL 1.1,
from @fontsource 5.0.18) as base64 and two QR codes: HashScan (src/qr-hashscan.svg, slide 10) and the
public dashboard (src/qr-dashboard.svg, slide 4; scripts/public_dashboard.ps1 -Qr remakes it). Stdlib only.
"""
from __future__ import annotations

import base64
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
FONTS = [  # (family, weight, file)
    ("Space Grotesk", 500, "space-grotesk-latin-500-normal.woff2"),
    ("Space Grotesk", 700, "space-grotesk-latin-700-normal.woff2"),
    ("Inter", 400, "inter-latin-400-normal.woff2"),
    ("Inter", 500, "inter-latin-500-normal.woff2"),
    ("Inter", 600, "inter-latin-600-normal.woff2"),
    ("Inter", 700, "inter-latin-700-normal.woff2"),
    ("Inter", 800, "inter-latin-800-normal.woff2"),
    ("JetBrains Mono", 500, "jetbrains-mono-latin-500-normal.woff2"),
    ("JetBrains Mono", 700, "jetbrains-mono-latin-700-normal.woff2"),
]


def main() -> None:
    src = (HERE / "src" / "deck.html").read_text(encoding="utf-8")
    faces = []
    for fam, w, f in FONTS:
        b64 = base64.b64encode((HERE / "fonts" / f).read_bytes()).decode("ascii")
        faces.append(f'@font-face{{font-family:"{fam}";font-weight:{w};font-style:normal;font-display:block;'
                     f'src:url(data:font/woff2;base64,{b64}) format("woff2")}}')
    qr = (HERE / "src" / "qr-hashscan.svg").read_text(encoding="utf-8").strip()
    qr_dash = (HERE / "src" / "qr-dashboard.svg").read_text(encoding="utf-8").strip()
    for marker in ("/*@FONTS@*/", "<!--@QR@-->", "<!--@QR_DASH@-->"):
        if marker not in src:
            raise SystemExit(f"marker {marker} missing in src/deck.html")
    out = (src.replace("/*@FONTS@*/", "\n".join(faces)).replace("<!--@QR@-->", qr)
           .replace("<!--@QR_DASH@-->", qr_dash))
    (HERE / "index.html").write_text(out, encoding="utf-8", newline="\n")
    print(f"index.html: {len(out.encode('utf-8')) / 1024:.0f} KiB, {len(FONTS)} fonts, "
          f"HashScan QR x{src.count('<!--@QR@-->')}, dashboard QR x{src.count('<!--@QR_DASH@-->')}")


if __name__ == "__main__":
    main()
