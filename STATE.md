# STATE.md — Mission Control Status Board

_Last updated: 2026-12-05 by Antigravity (corridor-pulse added + AIS migration plan drafted; ReliefWeb F1–F5 fix plan & plasmodium-atlas Phase 1/2 split ready)_

| Project | Current Focus | Last Metric | Next Action | Owner | Updated |
|---|---|---|---|---|---|
| corridor-pulse | **URGENT (Dec 31 shutdown):** `aisstream.io` → Open Waters AIS migration plan drafted (`plans/2026-12-05-corridor-pulse-ais-migration.md`); local `ui-layout-pass` branch not yet on GitHub | 12 AIS boxes = `61.65 deg²` (within Open Waters `400 deg²` free token) | Alex: push local `ui-layout-pass` from PC, get Open Waters token & approve `plans/2026-12-05-corridor-pulse-ais-migration.md`; Claude: execute Phase 1 cutover PR | Alex → Claude | 2026-12-05 |
| pi4-skynet | MVP Part A done (`skynet_intel@508fa7b`); ReliefWeb Part A done (`skynet_intel@1898e0f`); audit done & F1–F5 fix plan drafted (`plans/2026-12-05-pi4-skynet-reliefweb-fixes.md`, F6–F8 deferred) | 45/45 offline tests pass (0.86 s) | Alex: approve `plans/2026-12-05-pi4-skynet-reliefweb-fixes.md` + (at home) Kuma monitor, MVP Part B, ReliefWeb app name; Claude: execute F1–F5 on `claude/reliefweb-feed` | Alex → Claude / node-local agent | 2026-12-05 |
| plasmodium-atlas | Audit & 2-phase plan drafted (`plans/2026-12-05-plasmodium-atlas-audit.md`: Phase 1 correctness F1–F3/F7 + `PA3.` save bump w/ `PA2.` notice; Phase 2 Pi 5 perf F4–F5 deferred) | 12/12 test sections pass (77.4 s); bench 11.3 ms/yr @ yr 2000 (worst step 279 ms) | Alex: approve Phase 1 of `plans/2026-12-05-plasmodium-atlas-audit.md`; Claude: execute Phase 1 on branch + PR | Alex → Claude | 2026-12-05 |
| emperorfall (Small Crown) | Pass 1 PR #1 merged (`emperorfall@15b8e9a`); Pass 2 plan drafted (`plans/2026-12-03-emperorfall-balance-pass2.md`: L3 tower trim, catapult/barracks buffs, market cap, Option C gold sinks) | Pass 1: 77% overall (Easy 92 / Normal 80 / Hard 59); economy unspent gold 263–316g | Alex: decide/approve `plans/2026-12-03-emperorfall-balance-pass2.md` based on feel; Claude: execute Pass 2 (n=50/cell) | Alex → Claude | 2026-12-05 |
| pi5-homelab | **On hold** (BOM + provisioning plan drafted; trying robotics on Pi 5 first) | — | Alex: revisit `plans/2026-11-24-pi5-homelab-bom-and-provisioning.md` after robotics experiments | Alex | 2026-12-05 |

## Notes
- Add a row when a project joins the hub. Keep one line per project; details go in `plans/`.
