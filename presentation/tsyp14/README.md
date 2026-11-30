# TSYP14 pitch deck (phase 2, 7:00)

`index.html` is the deck: one self-contained file (fonts and QR inlined), works offline in Chrome.
Only the slide 10 counter needs the internet (it reads the public Hedera mirror node and hides itself when offline).

| File | What |
|---|---|
| `src/deck.html` | the source: edit this, never `index.html` |
| `build.py` | inlines `fonts/*.woff2` (SIL OFL 1.1, @fontsource 5.0.18) and `src/qr-hashscan.svg` → `index.html` |
| `render.py` | every slide, click step and interactive state → PNG + contact sheet (Playwright, the laptop's Chrome) |

```
python presentation/tsyp14/build.py
python presentation/tsyp14/render.py <out dir>        # review PNGs, don't commit them
```

## Keys

| Key | Action |
|---|---|
| → / Space / click | next step or slide (right-click / ← = back) |
| N | notes overlay (speaker, target time, exact line, sources) |
| P | presenter window: notes + timer + next slide, for the laptop screen |
| T | start the 7:00 timer (also resets the slide 10 Hedera counter) |
| O | overview · F fullscreen |
| 1–4 | slide 4: jump to a layer |
| A | slide 7: on-slide replay of the attack, if the live demo fails |
| W / D | slide 8: on-slide replay of the leak (wet / dry) |

Second speaker: `SPEAKERS.S2` at the top of the script in `src/deck.html`.

Every number on a slide has its source in that slide's notes (N).
