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
| #1 | outbox fix cherry-pick | redundant (main has `4042e69` via #3): close |
| #2 | fuzz under zig, stale lines, board bring-up | to merge |
| #3 | SAFE in one place (`force_off`) + ons2 merged | merged `9bc06c2` |
| #4 | jury reset waits for the probe < T_safe_trip | to merge (missed #3) |
| #5 | this file | to merge |

- SAFE (decision 1) is settled: leak = `force_off` while wet (auto-clears), overheat > 55 °C latched until reset; heartbeat `{"mode":"safe","trip":...}`; one alert `safety_trip`.
- Demo TTL: contract keeps 60 s; `--ttl-s 30` is dev only.
- Still open: phases 4-6 (HIL, ESP32 TLS CN + real ESP32, hash-only settlements), reflash STM32s/ESP32s with #3.

## Repo

- **New repo (work here):** github.com/ymhamdi/Argonauts-TSYP14 (private, created 29 Nov).
  - It is a full mirror of the old repo: all 20 branches have the same SHAs.
  - PR numbers under "History (old repo)" refer to the old repo. New-repo PRs: see "Update 30 Nov".
- **New `main` = `6a0be81`.** It includes PR #14 and PR #15, both merged by Y on 29 Nov 16:05 UTC.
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

- **C host tests:** `CC="python -m ziglang cc" PY=python sh firmware/tests/host/build.sh`. `fuzz_setpoint.c` builds under zig once PR #2 is merged (before: 3 errors, so runs used a copy of `build.sh` without fuzz).
- **pytest:** set `PYTHONPATH` to the package folders, because the `.venv` editable installs point at the old path. `twin3d` tests take about 28 min.
- **Baseline:**
  - main: Python 408 passed / 30 skipped / 0 failed
  - PR #15 C tests: stm32_app 103, board_config 35, platform_logic 70
  - PR #15 pytest: dashboard 34/9, gateway 157/5, security 153/4

## Facts the audit missed or got wrong

- The STM32 board code exists (PR #15). It ran node 1 at the Makeathon on 19–20 Nov.
- ESP32 TLS: `firmware/esp32/node/main/main.c:178-185` sets only the CA. Adding `.broker.verification.common_name = "nats"` (the SAN already has `DNS:nats`) removes the cert regeneration at each venue. It is a one-line change plus a reflash.
- The −21 % is heater energy only (5184→3999 Wh). Purchased electricity for cold went *up* (288→291 Wh), and the tariff is a placeholder. The deck slider applies the cut to cold electricity, which is wrong.
- Settlements carry kWh in clear on Hedera (seq 5648), so "the ledger holds only the fingerprint" is false today.
- The Hedera topic was idle from 20 Nov 10:56 UTC (5,653 messages) to 29 Nov; active again from msg #5654.
- `platformio.ini` points to `docs/BOARD_BRINGUP.md`, which doesn't exist.
- Demo TTL: `ons2` uses 30 s, not 20 s. Nobody has decided which.
- The fraud switch is software only (scenario step 4, overclaim +30 %).
- "Régie" was found nowhere.

## Open decisions (NEXT_STEPS §4)

1. **Rig:** present the prototype and keep the design rig as the simulated reference. SAFE must live in **one** place (ons2 mode code 3 vs PR #15 `force_off`).
2. **What drove the prototype:** "our own STM32 firmware, the portable C compiled under PlatformIO".
3. **Owners:** the README team table must match git.
4. **Ledger:** hash-only + salted settlements by 3 Dec; no price before 5 Dec.
5. **−21 % wording:** "In a 24 h simulation, the MPC kept both tanks in band 100 % of the time with 23 % less heat input than a fixed plan. Purchased electricity was unchanged. The tariff is a placeholder."

## Next actions

- **1 Dec** (item 1 is done: PR #15 is merged into the new main):
  1. Merge or review PR #15.
  2. Y pushes the audit results.
  3. Reword the −21 %, "signed at the board" and the ledger wording.
  4. Source the deck numbers.
  5. Fix the stale lines.
  6. Fix fuzz.
  7. Do the STEG tariff run.
  8. Commit a scrubbed excerpt of the HIL logs.
  9. Cherry-pick the outbox fix.
- **5 Dec:**
  1. Settle SAFE and merge what's needed from ons2.
  2. TLS CN fix.
  3. Real ESP32 in the chain.
  4. Hash-only settlements.
  5. Cut the deck to 7:00 and do 3 rehearsals with `demo.py scenario`.
  6. Time-sync check (213k `clock_skew` rejects on 18–19 Nov, cause unknown).
  7. QR code to the topic.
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
