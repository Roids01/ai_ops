---
project: emperorfall
title: Small Crown Balance Pass 1 (Revised) — Keep-Damage Re-Diagnosis & 3-Lever Tuning
author: gemini
executor: claude
status: in-progress   # draft → approved → in-progress → done
created: 2026-12-03
---

## Goal
Revise Pass 1 of the Small Crown (`Roids01/EmperorFall`) balance rework using tracked keep-damage telemetry (`emperorfall@6fcb881`) and source verification: drop the unsupported Warlord HP nerf, apply **3 targeted enemy/wave changes** against the actual keep-killers (raiders, brutes, rams, and late-game speed), add minimal diagnostic telemetry to settle remaining boss-night unknowns, and validate with sample-size-honest acceptance checks before Pass 2 (towers, catapults, barracks, market, gold sinks).

## Context
- Supersedes Pass 1 scope of `plans/2026-11-24-emperorfall-balance-rework.md` (Pass 2 economy/building/gold-sink items remain deferred until Pass 1 lands).
- Repo: `Roids01/EmperorFall` @ `6fcb881`; build: `npm run build` (`node build.mjs` — never edit compiled output directly); runner: `npm run balance -- --games N --workers 2 --strats ... --diffs ... --out ...`.
- **Pooled identical-rules baseline (`ef89bcf` + `6fcb881`, `n = 40`/cell, `n = 120`/difficulty, `n = 360` non-random games):**
  - **Easy (`n=120`):** `81.7%` (95% Wilson CI `73.8%–87.6%`) — `balanced 82.5%`, `turtle 90.0%`, `economy 72.5%`
  - **Normal (`n=120`):** `61.7%` (95% CI `52.7%–69.9%`) — `balanced 55.0%`, `turtle 77.5%`, `economy 52.5%`
  - **Hard (`n=120`):** `37.5%` (95% CI `29.4%–46.4%`) — `balanced 27.5%`, `turtle 62.5%`, `economy 22.5%`
  - **All non-random (`n=360`):** `60.3%` (95% CI `55.1%–65.2%`); `random`: `0/120` (`0%`).
- **Keep damage on the final night of all 71 non-random losses (`telemetry/emperorfall-balance-baseline-tracked.json`, `664` total keep dmg):**
  - `raider`: `191` (`28.8%`, 191 hits × 1 dmg)
  - `brute`: `150` (`22.6%`, 75 hits × 2 dmg; `2.6h` HP)
  - `ram`: `147` (`22.1%`, 49 hits × 3 keep dmg; `4.5h` HP; `bdmg 7` vs. walls/towers)
  - `runner`: `72` (`10.8%`), `sapper`: `64` (`9.6%`, 16 hits × 4 keep dmg; `boom 9` vs. walls), `shaman`: `36` (`5.4%`), `archer`: `4` (`0.6%`)
  - **`warlord`: `0` (`0.0%`)**
- **Loss-day distribution (71 non-random losses in `6fcb881`):**
  - `{10: 5, 13: 1, 14: 5, 15: 19, 16: 1, 17: 1, 18: 3, 19: 2, 20: 34}`
  - Days 15 + 20 = `53/71` (`74.6%` of losses; `53/180 = 29.4%` of all non-random games). Days 10 + 15 + 20 = `58/71` (`81.7%`).

### Re-Diagnosis of the Boss-Night Spike (Source-Verified)
Why do Days 15 & 20 account for `74.6%` of losses while the Warlord deals `0` keep damage? Three verified mechanisms interact:

1. **Forced-`home` exposure bias (`src/game/03-sim-folk-combat.js:428-430, 627`):**
   - After `coast` (Day 5) and `mountain` (Day 9) unlock, non-boss raids (`S.day % 5 !== 0`) split across `home`, `coast`, and `mountain` weighted by faction hostility. Because `if (S.keep <= 0) { if (S.cur === 'home') return lose(); plunder(); }` (`L627`), **only `home` raids can end the game**.
   - Bots never defend `coast` or `mountain`, so `brotherhood`/`clans` hostility rises (`+3/day`, `+6` on plunder) while `nomads` drops (`-8` on clean hold, `-15` on warlord kill). By Days 11–19, only ~25–35% of non-boss nights target `home`.
   - On `S.day % 5 === 0` (Nights 5, 10, 15, 20), `L429` forces `S.raid = 'home'` **100% of the time** (explicitly skipping `coast`/`mountain`). Even at identical wave lethality, forced `home` targeting produces ~3× more losses on Day 15 vs. Day 14 (observed: `19` vs. `5` = `3.8×`).
2. **Swarm + Ram/Sapper step-function overload + speed compression (`02-rules-economy.js:61-71`, `03-sim-folk-combat.js:331, 602`):**
   - **Raiders (29%) + Brutes (23%) + Rams (22%) = 74% of all keep damage.**
   - On Day 15 (`n=30` Normal), sappers step `1 → 2` (`1 + floor((d-10)/5)`) alongside 2 rams (`59 HP` each) at speed `s = 1.55` and spawn interval `0.50 s`.
   - On Day 20 (`n=38` Normal, `46` Hard), rams step `3 → 4` (`1 + floor((d-8)/4)`, **`77 HP` Normal / `89 HP` Hard** each — almost as tanky as the Warlord, four times over!), sappers step `2 → 3`, spawn interval hits its floor `0.35 s`, and speed hits `1.70`. Rams tear through walls/L1 towers at `bdmg 7` (`L718`) while soaking tower fire, letting raiders/brutes/runners flood the 10-HP keep.
3. **Why the Warlord dealt 0 keep damage (and whether `rallyT` matters):**
   - `if (d % 5 === 0) q.push('warlord')` (`02-rules-economy.js:71`) appends the Warlord **dead last** in the spawn queue (~17–19 s after the first raider on d15/d20).
   - Fixed speed `0.62` (`03-sim-folk-combat.js:335`) is slower than raiders (`1.55–1.70`), brutes (`1.05–1.16`), and even rams (`0.65–0.71`), and `thinkCaptain` (`08-captains-coop.js:12-35`) diverts him to `breach` outer buildings (bias `1.15`), `flank`, or `retreat` at `<33% HP`. Because `fire()` (`03-sim-folk-combat.js:731`) targets lowest `S.dist` (closest to the keep), he neither tanks ahead of the swarm nor reaches the keep before the escort finishes it.
   - **Unsettled mechanism — extra measurement needed (Step 1):** Because he spawns last at `0.62` speed, `desRally` (`capNear(e, 2.2) >= 3`, `08-captains-coop.js:23`) may rarely fire—or may only buff trailing rams/brutes stuck on outer walls. Logging `homeRaidsByDay`, `rallyProcs` / `keepDmgRallied`, and `warlordStateAtLoss` in Step 1 will cleanly separate (a) forced-`home` exposure (`P(lose | raid==='home', day=d)`), (b) wave/ram/speed lethality, and (c) Warlord rally impact without guessing.

## What the New Data & Source Check Contradict in the Original Plan
1. **Warlord HP cut (`5.2h → 4.0h`) and Warlord keep-damage fallback (`dmg 3 → 2`) — DROPPED:** The original plan blamed boss HP for the d15/d20 cliff. Tracked telemetry shows `warlord` dealt **`0 / 664` keep damage (`0%`)** across all 71 non-random losses, and source shows `q.push('warlord')` spawns him last at `0.62` speed where towers don't even focus him ahead of closer enemies.
2. **"Boss-night cliff is purely a wave-difficulty spike" assumption:** Source (`03-sim-folk-combat.js:428-430, 627`) reveals that non-boss raids divert ~65–75% of nights to `coast`/`mountain` (non-lethal `plunder()`), whereas `d % 5 === 0` forces 100% of raids to `home` (lethal `lose()`). Consequently, the original acceptance check *"d15+d20 share of losses ≤ 55%"* is confounded by exposure bias—even a major drop in d15/d20 lethality leaves them as a large share of *remaining* losses. Pass 1 therefore gates on **d15+d20 loss rate per game** and records `P(lose | raid==='home', day=d)`.
3. **Speed cap assumed to slow the Warlord:** Source (`03-sim-folk-combat.js:335`) confirms Warlord speed is fixed `0.62`, independent of `s(d)`. However, `s(d)` *does* govern 100% of the enemy types that actually damaged the keep (raiders, brutes, rams, runners, sappers, shamans, archers), so tightening `s(d)` remains justified—just for the escort, not the Warlord.
4. **Ram keep-damage mechanism (`bdmg 7` vs. `dmg 3`):** Execution notes stated rams deal `bdmg 7` to the keep. Source (`03-sim-folk-combat.js:714` vs. `718`) shows keep hits execute `L714` using `e.dmg` (**`3` dmg**, confirmed by every `lossKeepBy.ram` value being an exact multiple of 3; `147 = 49 × 3`), while `bdmg 7` applies at `L718` to walls/towers/barracks—meaning rams hurt both directly (`3 dmg` keep hits with `4.5h` HP) and indirectly by smashing defensive tiles in 1–2 hits.
5. **Overly narrow per-cell acceptance bands at `n = 20`:** Two identical-rules runs swung `easy/economy` `85% → 60%` and `hard/economy` `15% → 30%`, consistent with `n = 20` binomial sampling noise (`±20.1 pp` 95% Wilson CI at `50%`). Requiring every single cell to sit inside a 25 pp window or within 20 pp of another strategy at `n = 20` cannot distinguish real effects from noise.
6. **Pass 1 vs. Pass 2 boundary (`economy` Hard win rate & unspent gold):** Tracked `avgBuilt` confirms `economy` still builds only `4.6–5.1` towers while sitting on `193–287` unspent gold. Pass 1 (enemy/wave tuning only) cannot and should not be gated on gold-sink or building-diversity targets deferred to Pass 2.

## Revised Pass 1 Changes (3 Levers Maximum)

| # | Lever & Location | Current | Revised Pass 1 | Evidence & Math |
|---|---|---|---|---|
| **1** | **Boss-night escort scaling** (`src/game/02-rules-economy.js:61`, `planWave`) | `1.00 × n(d)` on all nights | Multiply `n` by **`(d >= 10 && d % 5 === 0 ? 0.85 : 1)`** | Directly trims the `raider (29%) + brute (23%) + runner (11%)` swarm on forced-`home` Nights 10, 15, 20 (`Normal`: d10 `21→18`, d15 `30→26`, d20 `38→32`; `Hard`: d20 `46→39`). Leaves Day 5 and non-boss nights untouched. |
| **2** | **Battering Ram HP** (`src/game/03-sim-folk-combat.js:337`, `enemyStats` `'ram'`) | `Math.ceil(h * 4.5 * DIFF[S.diff].hp)` | `Math.ceil(h * 3.0 * DIFF[S.diff].hp)` | Cuts ram HP by **33%** (`Normal`: d15 `59→39`, d20 `77→51`; `Hard`: d20 `89→59`)—placing rams cleanly between Brutes (`2.6h`) and Warlords (`5.2h`). Directly reduces the #3 keep-killer (`22%` of keep dmg) and frees tower fire earlier for raiders/brutes while keeping `bdmg 7` / `dmg 3` threat intact. |
| **3** | **Late-game enemy speed curve** (`src/game/03-sim-folk-combat.js:331`, `enemyStats`) | `Math.min(1.7, 0.95 + S.day * 0.04)` | `Math.min(1.5, 0.95 + S.day * 0.03)` | Slows 100% of actual keep-damaging enemy types late game (`d15: 1.55→1.40` [`+10.7%` time-in-range]; `d20: 1.70→1.50` [`+13.3%` time-in-range]). Directly blunts fast sappers/runners/raiders across Easy, Normal, and Hard without over-nerfing early nights (`d5: 1.15→1.10`). |

*Explicitly untouched in Pass 1:* Warlord HP (`5.2h`), Warlord speed (`0.62`), `DIFF` multipliers (keep Hard's `turtle` baseline grounded until Pass 2), and all Tower/Catapult/Barracks/Market/Gold-Sink rules (Pass 2).

### Sample-Size & Runtime Budget (Math Shown)
- Previous run: `240` games (`20/cell × 4 strats × 3 diffs`) took `~20 min` on 2 cores (`~9.6 s/game` non-random, `~6.0 s/game` random). Spending 60 games on `random` (always `0%`) burns ~15% of runtime for minimal information.
- **Pass 1 verification run:**
  - `30` games/cell × `9` non-random cells (`balanced`, `turtle`, `economy` × `easy`, `normal`, `hard`) = **`270` non-random games** (`270 × 9.6 s / 2 workers ≈ 21.6 min`).
  - `5` games/cell × `3` difficulties for `random` = **`15` sanity games** (`~45 s`).
  - **Total:** `285` games in **~22.5 min** on 2 cores (comparable to the 20-min budget).
- **Statistical precision (95% Wilson CI at `p = 0.50`, and MDE vs. pooled `n=40`/cell baseline at `α=0.05` one-sided, `80%` power):**
  - Single cell (`n=30`): CI `±16.8 pp` (MDE `~+28 pp`) → use only wide regression guardrails.
  - Per-difficulty pooled (`n=90`): CI `±10.1 pp` (MDE `~+16–18 pp`) → primary difficulty separation checks.
  - All non-random pooled (`n=270`): CI `±5.9 pp` (MDE `~+10 pp`) → primary overall lift check.

## Approval
- **Approved by Alex in chat (2026-12-03)** with one addition: Step 1b, a diagnostic baseline run on unchanged rules before the 3 levers. Executor: Claude, branch `claude/smallcrown-pass1` in `Roids01/EmperorFall`.

## Execution notes (Claude, 2026-11-24 — carried forward from original plan)
- **Approved by Alex in chat** (2026-11-24): run in two passes; gold sink = **Option C (both)**, deferred to pass 2.
- **Pass 1 scope:** keep-damage tracking (who destroys the keep, per night) → tracked baseline → enemy/boss-night changes only → rerun balance suite. Tower / catapult / barracks / market / gold sink wait for pass 2 so each change's effect can be measured.
- **Tracked baseline (`telemetry/emperorfall-balance-baseline-tracked.json`, `emperorfall@6fcb881`):** Warlord dealt **0** keep damage in all 71 non-random losses (raider 29%, brute 23%, ram 22%, runner 11%, sapper 10%, shaman 5%). Boss nights held 75% of losses. Run-to-run noise at `n=20`/cell was large (`easy/economy` 85%→60%, `hard/economy` 15%→30% on identical rules).

## Steps
1. [x] **Add read-only diagnostic counters for boss-night attribution (no gameplay change)** — files: `src/game/03-sim-folk-combat.js`, `src/game/08-captains-coop.js`, `tools/bot.js`, `tools/balance.mjs` — command: On branch `claude/smallcrown-pass1`, track three lightweight counters reset each night (following the existing `KEEP_BY` pattern): (a) `S.raid === 'home'` per day (`homeRaidsByDay`), (b) `RALLY_PROCS` (enemies buffed in `setPlan(..., 'rally')`) and `KEEP_BY_RALLIED` (keep damage from enemies with `e.rallyT > 0`), and (c) `warlordStateAtLoss` (`'in_queue' | 'alive' | 'dead' | 'none'`) when `lose()` triggers. Summarize them in `tools/balance.mjs` JSON output (`< 100 KB`).
   - *Acceptance check:* `npm run build` exits `0`; a quick 1-game smoke run (`npm run balance -- --games 1 --workers 1 --strats balanced --diffs normal`) completes with `0` errors and prints `homeRaidsByDay`, `rallyProcs`, `keepDmgRallied`, and `warlordStateAtLoss`.
1b. [x] **Diagnostic baseline on unchanged rules (added by Alex's approval, 2026-12-03)** — files: `ai_ops/telemetry/emperorfall-balance-pass1-diag-baseline.json` — command: with Step 1's counters in place and **no balance changes**, run `npm run balance -- --games 10 --workers 2 --strats balanced,turtle,economy --diffs easy,normal,hard --out /tmp/pass1-diag-baseline.json` (90 games, ~7 min) and save the summary (no per-game rows) to telemetry.
   - *Why:* `P(lose | home raid, day)`, `rallyProcs`, `keepDmgRallied` and `warlordStateAtLoss` must be measured on the same rules that produced the 71 baseline losses; otherwise the forced-`home` diagnosis is only measured after the 3 levers change the waves.
   - *Acceptance check:* 90 games, 0 errors; diagnostics populated; file `< 100 KB`.
2. [x] **Apply the 3 Pass 1 balance changes** — files: `src/game/02-rules-economy.js`, `src/game/03-sim-folk-combat.js` — command:
   - `02-rules-economy.js:61` (`planWave`): apply `*(d>=10&&d%5===0?.85:1)` inside `n`.
   - `03-sim-folk-combat.js:337` (`enemyStats` `'ram'`): change `h*4.5` to `h*3.0`.
   - `03-sim-folk-combat.js:331` (`enemyStats`): change `Math.min(1.7,.95+S.day*.04)` to `Math.min(1.5,.95+S.day*.03)`.
   - Run `npm run build`.
   - *Acceptance check:* `git diff src/` touches only those 3 balance lines plus Step 1's read-only telemetry hooks; `npm run build` exits `0`; spot-check printed wave sizes/stats for d5/d10/d15/d20 match the table above.
3. [x] **Run the Pass 1 balance suite (`270` non-random + `15` random sanity games)** — files: `ai_ops/telemetry/emperorfall-balance-pass1.json` — command:
   - `npm run balance -- --games 30 --workers 2 --strats balanced,turtle,economy --diffs easy,normal,hard --out /tmp/pass1-main.json`
   - `npm run balance -- --games 5 --workers 2 --strats random --diffs easy,normal,hard --out /tmp/pass1-rand.json`
   - Combine summaries (without per-game `rows` bloat) into `ai_ops/telemetry/emperorfall-balance-pass1.json` (`< 100 KB`) with commit hash, timestamp, pooled difficulty totals, `lossKeepBy`, `homeRaidsByDay`, `P(lose | home raid)` by day, `rallyProcs`, `keepDmgRallied`, and `warlordStateAtLoss`.
   - *Acceptance check:* Zero runtime/console errors across all 285 games; `emperorfall-balance-pass1.json` is `< 100 KB` and passes every quantitative check below.
4. [ ] **Close Pass 1 or flag one targeted adjustment** — files: `ai_ops/plans/2026-12-03-emperorfall-balance-pass1-revised.md`, `ai_ops/STATE.md` — command: If all acceptance checks pass, merge `claude/smallcrown-pass1` into `Roids01/EmperorFall` `main`, push `EmperorFall` first, then record commits + before/after metrics + diagnostic findings in `## Results`, mark this plan `done`, and update `STATE.md` to hand off Pass 2 design to Gemini. If a check misses, stop and report exact deltas before touching a 4th lever.
   - *Acceptance check:* `EmperorFall` commit pushed first; `ai_ops` `## Results` lists repo-prefixed hashes (`emperorfall@...`, `ai_ops@...`) and diagnostic answers on `P(lose | home raid)` and `rallyProcs`.

## Acceptance checks
- [x] `npm run build` succeeds cleanly and all `285` bot games (`270` non-random + `15` random) finish with `0` uncaught/console errors.
- [x] **Overall non-random pooled win rate (`n = 270`, 95% CI `±5.9 pp`):** rises from pooled baseline **`60.3%`** (`217/360`) into **`68%–82%`**.
- [x] **Per-difficulty pooled win rates (`n = 90`/difficulty, 95% CI `±9–10 pp`):**
  - Easy pooled: **`82%–98%`** (baseline `81.7%`)
  - Normal pooled: **`65%–85%`** (baseline `61.7%`)
  - Hard pooled: **`42%–68%`** (baseline `37.5%`)
  - Monotonic separation: `Easy pooled > Normal pooled > Hard pooled` by at least **`10 percentage points`** at each step.
- [x] **Per-cell guardrails (`n = 30`/cell, wide bands matching `±17 pp` CI):**
  - No non-random Easy cell `< 70%`; no Normal cell `< 50%`; Hard `balanced` and `economy` both `≥ 25%`; Hard `turtle` `≤ 85%` (Hard remains a real challenge ahead of Pass 2).
  - `random` sanity check (`n = 15`, 5/difficulty): `≤ 1` win total (`≤ 7%`).
- [x] **Mechanism checks (direct telemetry):**
  - **Ram keep-damage share** drops from **`22.1%`** (`147/664`) to **`≤ 15%`** of final-night keep damage on non-random losses.
  - **Boss-night (d15 + d20) loss rate per non-random game** drops from **`29.4%`** (`53/180` in `6fcb881`) to **`≤ 20%`** (`≤ 54/270`).
  - **Diagnostic settlement:** `homeRaidsByDay` (`P(lose | raid==='home', day=d)`), `rallyProcs`, `keepDmgRallied`, and `warlordStateAtLoss` are populated in `ai_ops/telemetry/emperorfall-balance-pass1.json` (`< 100 KB`).

## Risks / open questions
- **If `P(lose | home raid)` turns out flat across d14–d20:** Then the apparent d15/d20 cliff was mostly `L429`'s forced-`home` selection bias rather than a wave-strength cliff, and Pass 2 should look at whether `coast`/`mountain` raids matter enough (or whether bots ignoring outer regions exaggerates the effect vs. human play).
- **If `keepDmgRallied` is high or `warlordStateAtLoss` is often `'in_queue'`:** Follow-up can tune Warlord spawn position (e.g., mid-wave instead of `q.push('warlord')` last) or `rallyT` (`+1 dmg`, `×1.25 spd`) in Pass 2 using real measurements instead of guesswork.
- **Hard `turtle` ceiling:** At `62.5%` baseline, lifting Hard pooled by ~10–15 pp could push `turtle` near `75–80%`. That's acceptable for Pass 1 because Pass 2 specifically trims L3 Tower dominance (`6.67 → 5.36 DPS`) while buffing Catapults/Barracks and adding the late-game gold sinks for `economy`/`balanced`.
- **Two-pass discipline:** Do not adjust `DIFF`, Warlord HP, towers, catapults, barracks, market, or gold sinks in Pass 1 so the Pass 1 telemetry isolates these 3 enemy/wave levers cleanly.

## Results (filled in by executor)
- Commits: `emperorfall@1b0b198` (diagnostics), `emperorfall@53d5ed9` (3 levers) on branch `claude/smallcrown-pass1` → **PR #1** (https://github.com/Roids01/EmperorFall/pull/1), waiting for Alex to merge. Claude's session isn't allowed to push to EmperorFall `main` (it deploys the live game).
- Telemetry: `telemetry/emperorfall-balance-pass1-diag-baseline.json` (unchanged rules, 180 games), `telemetry/emperorfall-balance-pass1.json` (after, 270 + 15 random).
- Metrics, every acceptance check passed:

| Check | Baseline (pooled n=360 / diag n=180) | Pass 1 (n=270) | Target |
|---|---|---|---|
| Overall non-random | 60.3% / 56.7% | **77.0%** (CI 71.7–81.7) | 68–82% |
| Easy | 81.7% / 80.0% | **92.2%** | 82–98% |
| Normal | 61.7% / 63.3% | **80.0%** | 65–85% |
| Hard | 37.5% / 26.7% | **58.9%** | 42–68% |
| Separation E−N / N−H | — | **12.2 / 21.1 pp** | ≥ 10 pp |
| d15+d20 losses per game | 29.4% / 28.9% | **15.9%** (43/270) | ≤ 20% |
| Ram share of keep dmg on loss | 22.1% / 26.0% | **13.6%** | ≤ 15% |
| Random wins | 0% | **0/15** | ≤ 1 |
| Errors | — | **0 / 285** | 0 |

  Cells (n=30): Easy bal 97 / turtle 93 / econ 87; Normal 87 / 90 / 63; Hard 70 / 57 / 50.
- Diagnostic answers (baseline, unchanged rules):
  - **P(lose | home raid) is not higher on boss nights:** d15 20/166 (12%), d20 32/134 (24%) vs d14 5/21 (24%), d18 6/12 (50%), d19 4/18 (22%). The d15/d20 spike is mainly forced-`home` exposure, as Gemini's re-diagnosis suspected.
  - **Rally is irrelevant:** 20 procs in 660 boss nights; rallied enemies dealt 0 of 750 keep damage on loss nights.
  - **Warlord at loss:** in_queue 21, alive 32, dead 3 (none 22 = non-boss nights). The keep often falls before he spawns.
- Notes for Pass 2:
  - Strategy order flipped on Hard: turtle (57%) now trails balanced (70%); economy is weakest on Normal/Hard (63% / 50%) — consistent with the unspent-gold finding.
  - Bots run at ~3.6 s/game with 2 workers (not 9.6 s), so 50+/cell is affordable next time.
  - Plan's d15 Normal escort figure was 30→26; actual is 25 (rounding happens after the ×0.85).
