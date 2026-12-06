# STATE.md — Mission Control Status Board

_Last updated: 2026-12-06 by Antigravity (backed up redacted skynet Homepage Cyber Dragon × Momus theme to pi-setup/homepage/ and drafted Momus // Intel Watch widget plan)_

| Project | Current Focus | Last Metric | Next Action | Owner | Updated |
|---|---|---|---|---|---|
| corridor-pulse | **P1 hardening + Dec 31 AIS shutdown:** Reliability/Haiku 5.5/rate-limit/health plan drafted (`plans/2026-12-05-corridor-pulse-reliability-hardening.md`) ahead of AIS migration (`plans/2026-12-05-corridor-pulse-ais-migration.md`); local `ui-layout-pass` (`7f5f286`) not yet pushed | 12 AIS boxes = `61.65 deg²` (within Open Waters `400 deg²` free token) | Alex: push local `ui-layout-pass` from PC, approve hardening PR plan (1st) + AIS plan & get Open Waters token (2nd); Claude: execute | Alex → Claude | 2026-12-05 |
| pi4-skynet | Homepage `:3000` Cyber Dragon × Momus redesign live & backed up (`pi-setup/homepage/`); MVP Part A (`skynet_intel@508fa7b`) & ReliefWeb Part A (`1898e0f`) done; F1–F5 (`plans/2026-12-05-pi4-skynet-reliefweb-fixes.md`), CI/`main` (`plans/2026-12-05-skynet-ci-and-main-branch.md`), and Momus widget (`plans/2026-12-06-pi4-skynet-momus-homepage-widget.md`) plans drafted | 45/45 offline tests pass (0.86 s); Homepage `:3000` redesigned | Alex: approve F1–F5, CI/`main`, Momus widget plan, and (at home) Kuma/MVP Part B/ReliefWeb app name; Claude: execute F1–F5 → CI/`main` → Momus widget | Alex → Claude / node-local agent | 2026-12-06 |
| plasmodium-atlas | Audit & 2-phase plan drafted (`plans/2026-12-05-plasmodium-atlas-audit.md`: Phase 1 correctness F1–F3/F7 + `PA3.` save bump w/ `PA2.` notice; Phase 2 Pi 5 perf F4–F5 deferred) | 12/12 test sections pass (77.4 s); bench 11.3 ms/yr @ yr 2000 (worst step 279 ms) | Alex: approve Phase 1 of `plans/2026-12-05-plasmodium-atlas-audit.md`; Claude: execute Phase 1 on branch + PR | Alex → Claude | 2026-12-05 |
| emperorfall (Small Crown) | Pass 1 PR #1 merged (`emperorfall@15b8e9a`); CI/deploy `ignore`/`AGENTS.md` plan (`plans/2026-12-05-emperorfall-ci-deploy-guardrails.md`) + Pass 2 balance plan (`plans/2026-12-03-emperorfall-balance-pass2.md`) drafted | Pass 1: 77% overall (Easy 92 / Normal 80 / Hard 59); economy unspent gold 263–316g | Alex: approve CI/deploy guardrails plan (saves Netlify credits) and decide Pass 2 based on feel; Claude: execute | Alex → Claude | 2026-12-05 |
| pi5-homelab | **On hold** (BOM + provisioning plan drafted; trying robotics on Pi 5 first) | — | Alex: revisit `plans/2026-11-24-pi5-homelab-bom-and-provisioning.md` after robotics experiments | Alex | 2026-12-05 |

## Notes
- Add a row when a project joins the hub. Keep one line per project; details go in `plans/`.
