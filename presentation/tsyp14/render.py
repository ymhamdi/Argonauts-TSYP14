"""Render every slide and every click step of index.html to PNG (1600x900), plus a contact sheet.

    python presentation/tsyp14/render.py OUT_DIR [--slides 1,4]

Needs Playwright with Chromium (the repo .venv has it). PNGs are review material: don't commit them.
"""
from __future__ import annotations

import argparse
import pathlib

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
# interactive states rendered after a slide's last step: (name, JS action, ms to wait)
EXTRAS = {
    "s-prove": [("tampered", "__mkTamper()", 1600)],
    "s-live1": [("replay", "__atkPlay()", 3600)],
    "s-live2": [("wet", "__leak.wetOn()", 3200), ("dry", "__leak.dry()", 900)],
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--slides", help="1-based slide numbers, comma separated (default: all)")
    ap.add_argument("--wait", type=int, default=1400, help="ms to wait after each step")
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    url = (HERE / "index.html").as_uri() + "?render"
    shots: list[tuple[str, str]] = []
    errors: list[str] = []
    with sync_playwright() as p:
        try:                      # the laptop's own Chrome: the browser the pitch runs in
            b = p.chromium.launch(channel="chrome")
        except Exception:         # noqa: BLE001  fall back to Playwright's bundled Chromium
            b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(url)
        pg.wait_for_function("window.deck && document.fonts.status === 'loaded'")
        n = pg.evaluate("deck.count")
        ids = pg.evaluate("deck.ids")
        want = [int(x) for x in a.slides.split(",")] if a.slides else list(range(1, n + 1))
        for i in want:
            lo, hi = pg.evaluate(f"deck.steps({i - 1})")
            for s in range(lo, hi + 1):
                pg.evaluate(f"deck.go({i - 1}, {s})")
                pg.wait_for_timeout(a.wait)
                name = f"{i:02d}_{ids[i - 1]}" + (f"_step{s}" if hi > 0 else "") + ".png"
                pg.screenshot(path=str(out / name))
                shots.append((name, f"{i} · {ids[i - 1]}" + (f" · step {s}/{hi}" if hi > 0 else "")))
            for tag, js, ms in EXTRAS.get(ids[i - 1], []):
                pg.evaluate(js)
                pg.wait_for_timeout(ms)
                name = f"{i:02d}_{ids[i - 1]}_{tag}.png"
                pg.screenshot(path=str(out / name))
                shots.append((name, f"{i} · {ids[i - 1]} · {tag}"))
        cells = "".join(f'<figure><img src="{nm}"><figcaption>{cap}</figcaption></figure>' for nm, cap in shots)
        sheet = out / "contact_sheet.html"
        sheet.write_text("<!doctype html><meta charset=utf-8><style>body{margin:0;padding:24px;background:#111;"
                         "font:16px sans-serif;color:#ddd}div{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}"
                         "img{width:100%;display:block;border:1px solid #333}figure{margin:0}figcaption{padding:6px 0}"
                         f"</style><div>{cells}</div>", encoding="utf-8")
        pg2 = b.new_page(viewport={"width": 1800, "height": 900})
        pg2.goto(sheet.as_uri())
        pg2.wait_for_timeout(500)
        pg2.screenshot(path=str(out / "contact_sheet.png"), full_page=True)
        b.close()
    print(f"{len(shots)} PNGs in {out}")
    for e in errors:
        print("PAGE ERROR:", e)


if __name__ == "__main__":
    main()
