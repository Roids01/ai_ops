---
project: emperorfall
title: Small Crown Balance Pass 2 — Defense Diversity, Market Cap & Repeatable Gold Sinks
author: gemini
executor: claude
status: draft   # draft → approved → in-progress → done
created: 2026-12-03
---

## Goal
Complete Pass 2 of the Small Crown (`Roids01/EmperorFall`) balance rework on top of Pass 1 (PR #1): trim runaway L3 Watchtower dominance while buffing Catapults and Barracks/Archery Ranges, cap Market buy escalation, and add Option C repeatable late-game gold sinks (**Guild Munitions** + **Repeatable Mercenary Levy**) so `economy` closes its gap with `balanced`/`turtle` and unspent end-game gold drops sharply—while keeping overall difficulty roughly win-rate neutral.

## Context
- Builds directly on Pass 1 (`plans/2026-12-03-emperorfall-balance-pass1-revised.md`, `emperorfall@53d5ed9` → PR #1; **prerequisite: Alex merges PR #1 into `main` before Pass 2 branches**).
- Pass 1 baseline (`telemetry/emperorfall-balance-pass1.json`, `n = 30`/cell non-random, `n = 90`/difficulty):
  - **Overall (`n=270`):** `77.0%` (`Easy 92.2%`, `Normal 80.0%`, `Hard 58.9%`; `random 0/15`).
  - **Cells (`n=30`) & median unspent end gold:**
    - Easy: `balanced 97% (185g)` · `turtle 93% (160g)` · `economy 87% (316g)`
    - Normal: `balanced 87% (189g)` · `turtle 90% (191g)` · `economy 63% (278g)`
    - Hard: `balanced 70% (178g)` · `turtle 57% (199g)` · `economy 50% (263g)`
  - **Core remaining problems shown by Pass 1 telemetry + source inspection:**
    1. **Unspent gold mountain:** `economy` ends games with **263–316 unspent gold** (and `balanced`/`turtle` with **160–199g**) while trailing on Normal (`63%` vs `87–90%`) and Hard (`50%` vs `70%` balanced).
    2. **Market buy escalation (`02-rules-economy.js:203, 222`):** `S.price[r] *= 1.12` per buy with a flat clamp of `16` (`80g` per 5 wood/stone = `8×` base wood!) chokes late-game gold-to-materials conversion.
    3. **Defense imbalance (`00-setup-data.js:11-18`, `03-sim-folk-combat.js:325-326`):** L3 Towers deliver `6.67 DPS` (`8.89` with fletching) with `0` gold upkeep and `0` food, whereas Catapults deal `1.25 DPS` single-target with `1g/day` upkeep, and Barracks/Archery Ranges pay a double tax (`1g/day` gold upkeep + `1 food/soldier`).
    4. **Existing mercenary code (`01-regions-trade.js:114-123`):** `hireMercs()` and `spawnMercs()` already exist (Tavern-only, single hire `12g` → 3 sellswords, `S.mercs` saved/loaded in `09-sound-save-ui.js` and cleared at dawn). Extending this avoids duplicate combat/unit code.
    5. **Bot simulation speed:** Pass 1 ran at `~3.6 s/game` on 2 workers, so **`n = 50`/cell** (`450` non-random + `15` random = `465` games) takes only **~14 min**, shrinking 95% Wilson CIs to `±3.9 pp` overall, `±6.4–7.7 pp` on Normal/Hard pooled, and `±11–13 pp` per cell.

### Proposed Formula Changes (Math Shown)

| # | System & Source Location | Current | Pass 2 Value | Mathematical Rationale |
|---|---|---|---|---|
| **1** | **Watchtower fire rate** (`03-sim-folk-combat.js:325`, `weapon`) | `Math.max(.36, .75 - (b.lvl - 1) * .15)` → `1.33 / 3.33 / 6.67 DPS` | **`Math.max(.45, .78 - (b.lvl - 1) * .11)`** → `1.28 / 2.99 / 5.36 DPS` | Counterweight to Pass 2 buffs: trims L2 by `-10%` and L3 by `-20%` so adding gold sinks & Catapult/Barracks buffs keeps Hard win rate near ~55–68% instead of trivializing Hard. |
| **2** | **Catapult stats & upkeep** (`00-setup-data.js:12`, `02-rules-economy.js:167`, `03-sim-folk-combat.js:326`) | `dmg: 3 + (lvl-1)*2`, `rate: 2.4 - (lvl-1)*.5` (`1.25 / 2.63 DPS`), cost `{w:6,s:4,g:4}`, `upkeep: 1` | **`dmg: 4 + (lvl-1)*2` (`4/6`)**, **`rate: 2.0 - (lvl-1)*.4` (`2.0/1.6 s` → `2.00 / 3.75 DPS`)**, cost **`{wood:6, stone:4, gold:6}`**, **`upkeep: 0`** | Removes ongoing gold drag; hitting 3 clustered enemies yields `6.0 DPS` at L1 (`11.25 DPS` at L2), matching L3 towers (`5.36 DPS`) against swarms. |
| **3** | **Barracks & Archery Range upkeep** (`00-setup-data.js:13,18`, `02-rules-economy.js:166,168`, UI strings) | `upkeep: 1` gold/day + `1 food/soldier` | **`upkeep: 0` gold/day** (keep `1 food/soldier` in `armyUpkeep`) | Removes double-tax on soldier/archer frontlines; update build toasts (`03-sim-folk-combat.js:559,576`), inspector tooltips (`13-dawn-hooks-ui.js:187,192,200`), and `src/i18n-es.js`. |
| **4** | **Market buy escalation & clamp** (`02-rules-economy.js:203, 222`) | `S.price[r] *= 1.12`; flat clamp `[0.6, 16]` (wood up to `80g/lot`) | **`S.price[r] *= 1.06`**; per-resource clamp **`[BASEP[r]*0.4, BASEP[r]*2.5]`** | Caps wood at `25g/lot` (`5 × 5`) and stone at `38g/lot` (`7.5 × 5`)—keeps gold-to-materials conversion viable late game without making markets infinitely cheap. |
| **5a** | **Gold Sink A — Guild Munitions** (`02-rules-economy.js`, `03-sim-folk-combat.js:318-327`, `09-sound-save-ui.js`, `13-dawn-hooks-ui.js`, `src/i18n-es.js`) | None | Repeatable Keep action (**5 tiers**, `S.munitions`, cost `25 + 10 * tier` = `25/35/45/55/65g`, **225g total**): **`+10%` defense damage per tier** (up to `+50%`) on Keep, Watchtowers, and Catapults (`dmg * (1 + 0.10 * (S.munitions || 0))`) | `hurt()` (`03-sim-folk-combat.js:637`) uses JS floats (`e.hp -= d`), so `+10%` scales exact damage without truncation; format tooltip with `+w.dmg.toFixed(1)`. Directly lets `economy` convert 150–225 gold into late-game kill power without needing stone/wood. |
| **5b** | **Gold Sink B — Repeatable Mercenary Levy** (`01-regions-trade.js:114-123`, `03-sim-folk-combat.js:406`, `09-sound-save-ui.js`, `13-dawn-hooks-ui.js`, `src/i18n-es.js`) | Tavern-only, once/night: `12g` → `3` sellswords (`S.mercs`) | Available at **Keep** (home, day) AND **Tavern** (with `-4g` discount), repeatable up to **3 levies/night** (`S.mercLevy`, resets at dawn): cost `18 + 6 * levy` at Keep (`18/24/30g` = `72g` max; Tavern `14/20/26g`), **`+2` veteran sellswords per levy** (up to `6` total, `hp = unitMax() + 3`) | Reuses existing `spawnMercs()` / `S.mercs` combat & dawn cleanup; gives players an emergency boss-night blocker without requiring a Tavern tile, while preserving Tavern's discount identity. |

### Sample-Size & Runtime Budget (Math Shown)
- Observed Pass 1 throughput on 2 workers: `~3.6 s/game` wall time.
- **Run 2A (Rules-only control, existing `tools/bot.js`):** `30` games/cell × `9` non-random = `270` games (`~8 min`). Isolates rule changes from bot AI changes.
- **Run 2B (Full Pass 2 with updated `tools/bot.js`):**
  - `50` games/cell × `9` non-random cells = **`450` non-random games** (`~13.5 min`).
  - `5` games/cell × `3` difficulties for `random` = **`15` sanity games** (`~30 s`).
  - **Total Run 2B:** `465` games in **~14 min**.
- **95% Wilson CI half-widths for Run 2B (`n = 50`/cell):**
  - Overall (`n=450`, ~77%): **`±3.9 pp`**
  - Per-difficulty (`n=150`): Easy (~92%) **`±4.4 pp`**, Normal (~80%) **`±6.4 pp`**, Hard (~60%) **`±7.7 pp`**
  - Single cell (`n=50`): ~90% **`±8.5 pp`**, ~75% **`±11.6 pp`**, ~60% **`±13.1 pp`**

## Steps
1. [ ] **Verify Pass 1 is merged to `main` and create branch `claude/smallcrown-pass2`** — files: none — command: `git fetch origin && git checkout -b claude/smallcrown-pass2 origin/main && git log --oneline -3`
   - *Acceptance check:* `origin/main` contains Pass 1 (`53d5ed9` / PR #1 merge commit) and working tree is clean on `claude/smallcrown-pass2`.
2. [ ] **Apply defense & market formula updates (Items 1–4)** — files: `src/game/00-setup-data.js`, `src/game/02-rules-economy.js`, `src/game/03-sim-folk-combat.js`, `src/game/13-dawn-hooks-ui.js`, `src/i18n-es.js` — command: Update Watchtower fire rate, Catapult stats/cost/upkeep, Barracks/Range upkeep + UI strings (EN & ES), and Market `×1.06` / `[0.4×, 2.5×]` clamp; run `npm run build`.
   - *Acceptance check:* `npm run build` exits `0`; `econ()` reports `0` gold upkeep for Catapult, Barracks, and Archery Range; spot-check confirms wood price never exceeds `25g/lot` and stone never exceeds `38g/lot` after 20 consecutive buys.
3. [ ] **Implement Option C Gold Sinks — Guild Munitions & Repeatable Mercenary Levy (Items 5a–5b)** — files: `src/game/01-regions-trade.js`, `src/game/02-rules-economy.js`, `src/game/03-sim-folk-combat.js`, `src/game/09-sound-save-ui.js`, `src/game/13-dawn-hooks-ui.js`, `src/i18n-es.js` — command: Add `munitions: 0` and `mercLevy: 0` to `blank()`, `saveJSON()`, and `load()`; reset `S.mercLevy = 0` alongside `S.mercs = 0` in `dawn()`; add `buyMunitions()` (`25 + 10*tier`, max 5 tiers, `+10%` defense dmg/tier in `weapon()`) and update `hireMercs(fromTavern)` (up to 3 levies/night, `18 + 6*levy` at Keep or `-4g` at Tavern, `+2` sellswords/levy); wire buttons in Keep inspector (and Tavern inspector) plus ES translations; run `npm run build`.
   - *Acceptance check:* `npm run build` exits `0`; headless smoke check verifies: (a) buying 5 tiers of Munitions deducts `25+35+45+55+65 = 225g` and raises tower/catapult/keep `w.dmg` by `1.5×`, (b) hiring 3 levies deducts `18+24+30 = 72g` and spawns `6` mercs at night then resets `S.mercs=0, S.mercLevy=0` at dawn, and (c) `load(saveJSON())` preserves `S.munitions`, `S.mercLevy`, and `S.mercs`.
4. [ ] **Run Stage 2A rules-only control (`n = 30`/cell, unchanged `tools/bot.js`)** — files: `ai_ops/telemetry/emperorfall-balance-pass2-rules-only.json` — command: `npm run balance -- --games 30 --workers 2 --strats balanced,turtle,economy --diffs easy,normal,hard --out /tmp/pass2a.json` and save compact summary (`< 100 KB`) to `ai_ops/telemetry/emperorfall-balance-pass2-rules-only.json`.
   - *Acceptance check:* `0` errors across 270 games; confirms Tower DPS trim produces the expected counterweight before bots start spending gold on new sinks.
5. [ ] **Update `tools/bot.js` to exercise new sinks & defense options, and run Stage 2B (`n = 50`/cell + `15` random)** — files: `tools/bot.js`, `tools/balance.mjs`, `ai_ops/telemetry/emperorfall-balance-pass2.json` — command: Update `tools/bot.js` so: (a) non-random bots buy `Guild Munitions` when gold allows (`gold >= cost + 20`) and hire `Mercenary Levy` on late/boss nights (`d >= 12` when `gold >= cost + 25`, prioritizing `d % 5 === 0` or `gold >= 90`), (b) `economy` and `balanced` build realistic Catapult/Barracks/Range mixes and convert excess gold (`> 100g`) at the capped market, and (c) `BOT_LOG.built` records `munitions`, `mercLevy`, `cata`, `barr`, `range`, `tower`, `towerUp` (surfaced in `avgBuilt` of the summary JSON). Run:
   - `npm run balance -- --games 50 --workers 2 --strats balanced,turtle,economy --diffs easy,normal,hard --out /tmp/pass2b-main.json`
   - `npm run balance -- --games 5 --workers 2 --strats random --diffs easy,normal,hard --out /tmp/pass2b-rand.json`
   - Save compact combined summary (`< 100 KB`) to `ai_ops/telemetry/emperorfall-balance-pass2.json`.
   - *Acceptance check:* `0` runtime/console errors across all 465 games; summary JSON `< 100 KB` contains `overall`, `byDiff`, `cells` (with `goldEndMedian` and `avgBuilt`), `keepShareOnLoss`, and `bossNightLossRate`.
6. [ ] **One optional tuning loop (only if an acceptance check misses), then open PR & close Pass 2** — files: `src/game/02-rules-economy.js` or `03-sim-folk-combat.js` (if needed), `ai_ops/plans/2026-12-03-emperorfall-balance-pass2.md`, `ai_ops/STATE.md` — command: If overall win rate drifts too high (e.g., Hard pooled `> 70%`) or `economy` still lags by `> 20 pp`, make **at most 1 targeted tuning pass** (e.g., Munitions `+8%`/tier or Tower L3 rate) and re-run Stage 2B. Push `claude/smallcrown-pass2`, open PR #2 against `Roids01/EmperorFall` `main`, record commits + before/after tables in `## Results`, and update `STATE.md`.
   - *Acceptance check:* PR #2 opened cleanly against `EmperorFall` `main`, all acceptance checks below pass, and repo-prefixed commit hashes + telemetry summary paths are recorded in `## Results`.

## Acceptance checks
- [ ] `npm run build` exits `0` and all `465` Stage 2B games (`450` non-random + `15` random) complete with `0` uncaught/console errors; save/load preserves `munitions` and `mercLevy`.
- [ ] **Win-rate neutrality & difficulty separation (`n = 150`/difficulty, `n = 450` overall):**
  - Overall non-random pooled: **`70%–84%`** (Pass 1 was `77.0%`)
  - Easy pooled: **`86%–98%`** (Pass 1: `92.2%`)
  - Normal pooled: **`70%–86%`** (Pass 1: `80.0%`)
  - Hard pooled: **`48%–68%`** (Pass 1: `58.9%` — stays tense for human players)
  - Monotonic separation: `Easy > Normal > Hard` by at least **`10 percentage points`** at each step; `random` wins `≤ 1/15`.
- [ ] **Strategy parity (`n = 50`/cell, CI `±11–13 pp`):**
  - On Normal and Hard, `economy` is no longer a clear weak link: Normal `economy ≥ 70%` (up from `63%`), Hard `economy ≥ 45%` (up from `50%` with stronger counterweight), and the max-to-min spread across `balanced` / `turtle` / `economy` within any difficulty is **`≤ 20 percentage points`**.
- [ ] **Gold sink effectiveness:**
  - Median unspent end-of-game gold drops to **`≤ 90g`** for `balanced` and `turtle` (down from `160–199g`) and **`≤ 120g`** for `economy` (down from `263–316g`).
- [ ] **Defense diversity:**
  - `avgBuilt` (`cata + barr + range` combined) rises to **`≥ 3.0`** per game for `balanced` (and `≥ 2.0` for `economy`), with Watchtowers remaining viable without being the sole optimal build.
- [ ] **No Pass 1 regression:** d15+d20 loss rate stays **`≤ 20%`** of non-random games and ram keep-damage share stays **`≤ 16%`**.
- [ ] Both `emperorfall-balance-pass2-rules-only.json` and `emperorfall-balance-pass2.json` are `< 100 KB` with timestamps, commit hashes, and headers.

## Risks / open questions
- **Prerequisite (Merge PR #1 first):** `Roids01/EmperorFall` PR #1 is currently open. Merge PR #1 into `main` before Claude starts Step 1 so Pass 2 branches cleanly from Pass 1.
- **Warlord spawn order (`02-rules-economy.js:71`) — Question for Alex:** Pass 1 diagnostics showed the Keep fell before the Warlord even entered the field in `21/56` boss-night losses because `q.push('warlord')` puts him dead last. **Recommendation:** Keep Warlord spawn order **out of Pass 2** so Pass 2 cleanly isolates economy/defense/gold-sink changes, and test splicing the Warlord in mid-wave (`Math.floor(q.length * 0.4)`) as a quick standalone Pass 3 (or Pass 2b) afterward. Let us know if you'd rather bundle it into Pass 2 instead.
- **Mercenary Levy slot collisions in `spawnMercs()`:** Existing `spawnMercs()` (`01-regions-trade.js:122`) uses `slot: k + 5` (so 3 mercs used slots `5, 6, 7`, while married-crown mercs at `L120` use `slot: k + 9` = `9, 10`). With up to 6 levied mercs, slots `5..10` would overlap `9, 10` — Claude should shift crown mercs to `slot: k + 12` (or `slot: 20 + k` distinct from merchant tier-3 sellswords) during Step 3.
- **Merchant Tier 3 sellswords interaction (`03-sim-folk-combat.js:347`):** Note that Merchant Path Tier 3 already auto-spends `3g` per `30g` treasury (up to 5 sellswords) at `startNight()`. Because Pass 2's Munitions + Mercenary Levy spend gold *during the day* before `startNight()`, check in Stage 2B whether Merchant Tier 3 still triggers naturally when intended or if bots should keep a small gold buffer (`~30g`) on Merchant path.
- **Human vs. bot ceiling:** Bots still ignore hero gear, trade routes, council/court, and wonders, so humans outperform bots by ~15–25%. Keeping Hard pooled bot win rate in `48%–68%` protects Hard's tension for human play.

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
