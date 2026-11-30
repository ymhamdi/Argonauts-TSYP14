# ARGONAUTS: handoff context (29 Nov 2026)

Context for continuing in the new repo. Written for Claude Code and for the team. It contains no secrets.

## Project

**Smart provable trigeneration** for the TSYP 14 IAS Challenge:
- STM32 nodes (portable C) run the thermal loop. An ESP32 signs telemetry with Ed25519 and sends it over NATS/MQTT TLS.
- A gateway verifies the telemetry and anchors Merkle roots on Hedera (topic `0.0.11444106`). There are also settlements between sites.
- An MPC planner (`edge_ai`), a digital twin (site3 + CUSUM, `twin3d`), a dashboard, and AAS + OPC UA complete the system.
- `contract/site.json` **v4** is the live contract. Since PR #3 (prototype rig values) its hash is `3c7cc47f…`, anchored at gateway start (Hedera seq 5654-5657). v3 is frozen in `contract/legacy/site.v3.json`.

Team, by git author:
- **M** Mayssam Hergli (this laptop): trust layer, gateway, dashboard, demo, infra, contract, STM32 platform
- **Y** Youssef El Mhamdi: portable firmware, ESP32, planner, twin3d, README, deck
- **O** Ons Sassi: AAS origin, `ons2` prototype rig, deck, energy/KPI
- **H** Mohamed Amin Haffouz: original edge_ai and forecasting

Deadlines:
- **1 Dec 20:00:** report
- **5 Dec:** pitch, 7:00
- **12 Dec:** final

## Update 30 Nov (new repo)

| PR | What | State |
|---|---|---|
| #1 | outbox fix cherry-pick | closed 30 Nov: redundant (main has `4042e69` via #3) |
| #2 | fuzz under zig, stale lines, board bring-up | merged `ece1574` |
| #3 | SAFE in one place (`force_off`) + ons2 merged | merged `9bc06c2` |
| #4 | jury reset waits for the probe < T_safe_trip | merged `8cef73f` |
| #5 | this file | merged `fe42f4b` |

- SAFE (decision 1) is settled: leak = `force_off` while wet (auto-clears), overheat > 55 °C latched until reset; heartbeat `{"mode":"safe","trip":...}`; one alert `safety_trip`.
- Demo TTL: contract keeps 60 s; `--ttl-s 30` is dev only.
- Still open: phases 4-6 (HIL, ESP32 TLS CN + real ESP32, hash-only settlements), reflash STM32s/ESP32s with #3.

## Repo

- **New repo (work here):** github.com/ymhamdi/Argonauts-TSYP14 (private, created 29 Nov).
  - It is a full mirror of the old repo: all 20 branches have the same SHAs.
  - PR numbers under "History (old repo)" refer to the old repo. New-repo PRs: see "Update 30 Nov".
- **`main` = `fe42f4b`** (30 Nov): old PR #14 + #15 (`6a0be81`, merged by Y 29 Nov) + new PRs #2-#5.
- Old repo: github.com/ymhamdi/smart-provable-trigeneration_IASCHALLENGE_TSYP14. It is frozen; use it for reading only.

## History (old repo)

- Before 29 Nov, `main` was `8268c29` (19 Nov).
- **PR #14** `mayssam/next-steps`: `docs/NEXT_STEPS.md` + `.pdf`. This is the audit checked against the repo, plus the full plan. **Read it first.**
- **PR #15** `mayssam/stm32-platform`: 3 commits on `8268c29`. This is the work that used to exist only on M's laptop.
  - `648197c` firmware as built: status LEDs PA6/PB0/PA4, Peltier relay window, leak on PA1 → SAFE (`force_off`), heater not fitted, board configs, `HARDWARE.md`, `firmware/.gitignore`
  - `327caa8` `firmware/stm32/pio/`: PlatformIO + STM32duino, NUCLEO-F401RE, envs `node1`, `node1_pump_off`, `node2`
  - `c92b210` `demo.py hil` (real node 1 on the ST-Link COM port) + `demo.py scenario` (8 steps), dashboard journal, `sound/yalatif.mp3`
- Unmerged branches with real work:
  - `ons2`: prototype rig, jury demo, outbox fix `4042e69`, DEMO_RUNBOOK. Its SAFE **conflicts** with PR #15.
  - `presentation`: the deck, not on main.
  - `mhamdi/edge-ai`: descaling alert.
  - `haffouz/edge-ai`: GRU, contract v3. Cite it; don't merge it.
  - `youssef/firmware`: 3 doc commits.
- **If the new repo is created by copying files only, all of these branches are lost.** Use `git push --mirror` (or push every branch) to keep them.

## Not in git (back up by hand, never commit)

- In M's checkout (`presentation` @ `775ec27`): 29 uncommitted entries. They are now duplicated byte-for-byte on PR #15 and safe to drop after a check.
- Not in git: `docs/audit/AUDIT.pdf`, which is Youssef's audit and shouldn't be committed.
- Ignored, local only:
  - `gateway/data/argonauts.db` (126 MB proof DB)
  - `gateway/data/demo/*.jsonl|log` (HIL run evidence from 19–20 Nov)
  - `security/keys/`, `infra/nats/certs/`, `infra/nats/auth.conf`, `infra/.env`
- On Youssef's laptop only: `argonauts-audit/` (`measure_cusum.json`) and the twin3d renders.

## Running tests on Windows (this laptop)

- **C host tests:** `PYTHONPATH="$PWD/gateway;$PWD/security;$PWD/security/tools" CC="python -m ziglang cc" PY="$PWD/.venv/Scripts/python.exe" sh firmware/tests/host/build.sh`. `PY` must be the `.venv` Python: the system Python has no `jsonschema` and the Python checks fail. Fuzz builds under zig since PR #2.
- **STM32 firmware:** `cd firmware/stm32/pio && python -m platformio run -e <env>` (PlatformIO is in the system Python). 7 envs: node1, node2, node1_pump_off, node{1,2}_f411re, node{1,2}_f446re.
- **pytest:** set `PYTHONPATH` to the package folders, because the `.venv` editable installs point at the old path. `twin3d` tests take about 28 min.
- **Baseline (main `fe42f4b`, 30 Nov):**
  - pytest: 436 passed / 29 skipped / 0 failed (gateway 165/5, security 160/4, dashboard 37/8, aas 23/1, edge_ai 25/3, infra 7/8, scripts 5, twin3d 14 in 4 min)
  - C host: all PASS (uart 72, window 55+6, control 110, stm32_app 103, esp32_app 56, board_config 35, platform_logic 116, fuzz 300k, check_window 600 windows)
  - PlatformIO: all 7 envs build
- **Demo laptop traps** (local state in `gateway/data/demo/`, survives `demo.py stop`):
  - `real.sites`: written by `demo.py hil` / `start --real`. While it says `site1,site2`, `sim`/`all` simulate only site3. Reset: `demo.py start --real ""`.
  - `control.json` `leak` `{"id","secs"}` from `demo.py scenario` held the simulated node 1 in SAFE (fixed in `sim_nodes.py`: only `true` counts).
  - Real esp32-01 left seq 1,031,828 in `argonauts.db`; the simulator's `security/keys/esp32-01.seq` is ~310k, so simulated site1 is rejected as replay on that DB. For a sim dry run use a fresh DB: `GATEWAY_DB=gateway/data/dryrun.db python scripts/demo.py all`. Don't bump the sim seq: it would push the DB past the real board's NVS counter.

## Facts the audit missed or got wrong

- The STM32 board code exists (PR #15). It ran node 1 at the Makeathon on 19–20 Nov.
- ESP32 TLS: `firmware/esp32/node/main/main.c:178-185` sets only the CA. Adding `.broker.verification.common_name = "nats"` (the SAN already has `DNS:nats`) removes the cert regeneration at each venue. It is a one-line change plus a reflash.
- The −21 % is heater energy only (5184→3999 Wh). Purchased electricity for cold went *up* (288→291 Wh), and the tariff is a placeholder. The deck slider applies the cut to cold electricity, which is wrong.
- Settlements carry kWh in clear on Hedera (seq 5648), so "the ledger holds only the fingerprint" is false today.
- The Hedera topic was idle from 20 Nov 10:56 UTC (5,653 messages) to 29 Nov; active again from msg #5654.
- ~~`platformio.ini` points to `docs/BOARD_BRINGUP.md`~~: fixed by PR #2.
- Demo TTL: decided 30 Nov. The contract keeps 60 s; `--ttl-s 30` is dev only.
- The fraud switch is software only (scenario step 4, overclaim +30 %).
- "Régie" was found nowhere.

## Open decisions (NEXT_STEPS §4)

1. **Rig:** present the prototype and keep the design rig as the simulated reference. SAFE lives in one place: PR #15 `force_off` (decided 30 Nov, merged in #3).
2. **What drove the prototype:** "our own STM32 firmware, the portable C compiled under PlatformIO".
3. **Owners:** the README team table must match git.
4. **Ledger:** hash-only + salted settlements by 3 Dec; no price before 5 Dec.
5. **−21 % wording:** "In a 24 h simulation, the MPC kept both tanks in band 100 % of the time with 23 % less heat input than a fixed plan. Purchased electricity was unchanged. The tariff is a placeholder."

## Next actions

- **1 Dec** (done: PR #15 merged, stale lines + fuzz (#2), outbox fix (via ons2 in #3)):
  1. Y pushes the audit results.
  2. Reword the −21 %, "signed at the board" and the ledger wording.
  3. Source the deck numbers.
  4. Do the STEG tariff run.
  5. Commit a scrubbed excerpt of the HIL logs.
- **5 Dec** (done: SAFE settled and ons2 merged, #3; reflash the STM32s/ESP32s with it):
  1. TLS CN fix.
  2. Real ESP32 in the chain.
  3. Hash-only settlements.
  4. Cut the deck to 7:00 and do 3 rehearsals with `demo.py scenario`.
  5. Time-sync check (213k `clock_skew` rejects on 18–19 Nov, cause unknown).
  6. QR code to the topic.
- **12 Dec:**
  1. Node 2 on its own STM32.
  2. A bill both factories sign.
  3. Carbon footprint AAS.
  4. Key protection on a spare ESP32.

## Working rules (from M)

- English, short, tables. Every claim gets a source (file:line, commit, log).
- Never push to `main`. Work on `mayssam/<topic>` branches and open PRs.
- No secrets, keys, certs, `.env` or DB in git.
- Don't touch a dirty checkout. Use a separate worktree for branch work.
