---
project: plasmodium-atlas
title: Full-Repo Audit & First Remediation Plan
author: gemini
executor: claude
status: draft
created: 2026-12-05
---

## Goal
Audit the existing `Roids01/plasmodium-atlas` (v2.0.0, 640×320 WebGL2 + Web Worker simulation) codebase across architecture, correctness/math, performance (including Raspberry Pi 5), testability, and context hygiene, and define an executable first remediation plan for Claude Code.

## Context
- Repo reviewed: `Roids01/plasmodium-atlas` (`main`, zero runtime dependencies, Node 18+/22 ES modules bundled into a single-file `index.html`).
- Baseline verification (read-only on this Linux VM, Node 22):
  - `npm test`: **12/12 sections passed in 77.4 s** (no failures).
  - `index.html` (297,965 bytes) currently matches `scripts/build.mjs` output byte-for-byte.
  - `npm run bench` (`other-seed-42`, 204,800 cells, 2,000 years):
    - World generation: `1434–2239 ms` across all 7 presets (+ `225–298 ms` `bakeSurface`).
    - Simulation step: `2.06 ms/yr` (yrs 0–250, 14 settlements) → `6.14 ms/yr` (yrs 750–1000, 450 settlements) → `11.26 ms/yr` (yrs 1750–2000, 553 settlements).
    - **Worst single-year step:** `279 ms` (yr 1750–2000); warm profiling at yr 1800–2000 measured `rebuildLinks = 75.2 ms`, `liveOverlay = 25.0 ms`, `recomputeOwnership = 22.5 ms`, `updateLanduse = 7.4 ms`, and non-decade spikes of `66–75 ms` from `findSea()` A*.
  - Empirical bug reproduction on `other-seed-42` at yr 2000: `maxCleared = 1.14` (`12,492` land cells with `cleared[c] > 1.0`), and `2 / 6` viruses spawned with `p.dur < 0.125` (`dt`).

---

## Findings (ranked by severity)

### High

#### F1 — Correctness / Math: `cleared[c]` exceeds `1.0` with Steam Power, wrapping `Uint8Array` mod 256 and creating negative habitat
- **Files:** `src/sim/land.js:138,162-163`, `src/worker/paint.js:31`, `src/sim/history.js:19`, `src/core/tables.js:59`
- **What's wrong:** In `updateLanduse()` (`land.js:138`):
  ```js
  const tgt = clamp(dens / 45 * (1 - d / (s.rad + 1.5 * GS)), 0, 0.95) * FARM[biome[c]] * (has(s, 'steam') ? 1.2 : 1);
  ```
  Because `* 1.2` is applied *outside* `clamp(..., 0, 0.95)`, Grassland (`FARM[5] = 1.0`) reaches `tgt = 1.14` and Forest (`FARM[4] = 0.9`) reaches `tgt = 1.026`. On `other-seed-42` at year 2000, **12,492 cells** exceed `1.0` (max `1.14`). This causes two cascading bugs:
  1. Both `paintCells()` (`paint.js:31`: `out[o] = cleared[c] * 255`) and `snapshot()` (`history.js:19`: `lu[k] = cleared[L[k]] * 255`) write into plain `Uint8Array` buffers (not clamped), so `1.14 * 255 = 290.7` **wraps modulo 256 to `34`** — rendering the most intensely farmed industrial land around big cities as dark unfarmed holes in live view and history replay.
  2. `speciesStep()` (`land.js:162-163`) computes `fo += 1 - cleared[c]` and `hab[b] += 1 - cleared[c]`, subtracting negative forest/habitat (`-0.14`) from untouched cells in the same biome and distorting `farmPct` / extinction timing.
- **Concrete fix:**
  - In `src/sim/land.js:138`, clamp the full expression: `const tgt = clamp(dens / 45 * (1 - d / (s.rad + 1.5 * GS)) * FARM[biome[c]] * (has(s, 'steam') ? 1.2 : 1), 0, 0.98);`.
  - In `src/worker/paint.js:31` and `src/sim/history.js:19`, clamp explicitly: `Math.min(255, Math.round(cleared[c] * 255))` (or `clamp(cleared[c], 0, 1) * 255`).
  - In `src/sim/land.js:162-163`, guard with `Math.max(0, 1 - cleared[c])`.
- **Acceptance check:** Run `other-seed-42` to year 2000; assert `cleared[c] >= 0 && cleared[c] <= 1` for all `N` cells, `0 <= sim.forestPct <= 100`, `0 <= sim.farmPct <= 100`, and `paintCells()` R channel monotonically increases with `cleared[c]`.

#### F2 — Correctness / Math: SIR epidemic Euler step violates `dt / p.dur <= 1` for ~20.5% of viruses, fabricating deaths and immunity
- **Files:** `src/sim/disease.js:15,45-49`
- **What's wrong:** Viruses draw infectious duration `p.dur = 0.08 + R() * 0.22` years (`[0.08, 0.30]`), while `epidemicStep()` integrates 8 explicit Euler substeps with fixed `dt = 0.125` years:
  ```js
  const ni = Math.min(sus, beta * st.i * sus * dt), rec = st.i * dt / p.dur, dead = rec * leth;
  st.i = Math.max(0, st.i + ni - rec); st.r = Math.max(0, st.r + rec - dead - st.r * dt / p.imm);
  ```
  Whenever `p.dur < 0.125` (probability `(0.125 - 0.08) / 0.22 = 20.5%`; empirically 2 of 6 viruses on `other-seed-42`), `dt / p.dur` lies in `(1.0, 1.5625]`. Thus `rec > st.i` — up to **156%** of the currently infected fraction "recovers" in a single substep, creating phantom deaths (`dead = rec * leth` inflated up to 1.56×), pushing `st.r` past `1.0` (mass non-conservation), and causing `st.i` to snap abruptly to `0` whenever `beta * sus * dt < dt / p.dur - 1`.
- **Concrete fix:** Replace raw linear Euler rates in `src/sim/disease.js:45-49` with exact per-substep exponential transition probabilities (unconditionally stable and mass-conserving for any `p.dur > 0`):
  ```js
  const pRec = 1 - Math.exp(-dt / p.dur), pWane = 1 - Math.exp(-dt / p.imm);
  // inside substep loop:
  const sus = Math.max(0, 1 - st.i - st.r);
  const ni = sus * (1 - Math.exp(-beta * st.i * dt));
  const rec = st.i * pRec, dead = rec * leth;
  st.i = Math.max(0, st.i + ni - rec);
  st.r = Math.min(1 - st.i, Math.max(0, st.r * (1 - pWane) + rec - dead));
  ```
- **Acceptance check:** Unit test in `test/run.mjs` forces a virus with `p.dur = 0.08, p.r0 = 4.5, p.leth = 0.15` and asserts across 50 simulated years that `0 <= st.i <= 1`, `0 <= st.r <= 1`, `st.i + st.r <= 1 + 1e-9`, and total deaths never exceed `pop_before * leth * (total_infected_fraction)` in any substep.

#### F3 — Correctness / Math: `migrate()` does not cap outflow at `s.pop`, creating negative population & phantom migrants when `RULES.migration > 1.11`
- **Files:** `src/sim/migration.js:8,16`, `src/sim/step.js:90`, `src/ui/main.js:372`
- **What's wrong:** `RULES.migration` ranges from `0` to `3.0` (`main.js:372`). In `migrate(s, frac, why)`, `const amt = s.pop * frac * RULES.migration; ... s.pop -= amt;`. When sea-level rise drowns a coastal city (`step.js:90`: `migrate(s, 0.9, 'flood'); s.dead = true;`) with `RULES.migration = 2.0` (or `3.0`), `amt` is `1.8 × s.pop` (or `2.7 × s.pop`): `s.pop` goes negative (masked only because `s.dead = true` follows immediately) while neighboring settlements receive **1.8×–2.7×** the drowned city's entire population out of thin air.
- **Concrete fix:** In `src/sim/migration.js:8`, cap the fraction and absolute outflow:
  ```js
  const maxOut = why === 'flood' ? s.pop : Math.max(0, s.pop - 1);
  const amt = Math.min(maxOut, s.pop * Math.min(0.95, frac * RULES.migration));
  if (amt < 4) return;
  ```
- **Acceptance check:** Unit test invokes `migrate(s, 0.9, 'flood')` and `migrate(s, 0.5, 'volcano')` with `RULES.migration = 3` and asserts `s.pop >= 0` (and `>= 1` for non-flood), and total population across `s` and destinations is strictly conserved.

---

### Medium

#### F4 — Performance (Pi 5 bottleneck): `rebuildLinks()` (75 ms) and `findSea()` A* (65–75 ms) cause 250 ms step spikes
- **Files:** `src/sim/routes.js:15,28,51,62-78`
- **What's wrong:** Warm profiling on `other-seed-42` (yrs 1800–2000, ~560 settlements, 1,148 links) shows:
  - `rebuildLinks()` takes **75.2 ms** every 20 years because for every settlement it allocates `[Math.sqrt(d2), t]` tuples for all in-range neighbors and runs full `Array.prototype.sort` on both `same` and `over`, even though it only keeps top `k <= 4` land links and the single nearest (`over[0]`) sea link.
  - Non-decade steps spike to **66–75 ms** during `processPathQueue()` (`findSea()` has `SEA_EXP = 26000 * GS * GS = 104,000` expansions, calling `Math.hypot(DX[k] * CL[cy], DY[k])` and `cdist()`/`Math.sqrt` up to 832,000 times per search, and `processPathQueue` runs up to 3 searches per year).
  - Combined `%20` years hit **100–250.8 ms** on this x86 VM (~**400–650 ms** on a Raspberry Pi 5 Cortex-A76), blowing past the worker's 12 ms slice budget (`host.js:66`) by 30–50× and stalling high-speed playback.
- **Concrete fix:**
  1. In `rebuildLinks()`, keep a tiny fixed top-`k` (`k <= 4`) array of `[d2, t]` (comparing squared distances, calling `Math.sqrt` only on the final ≤4 winners) and track only the single minimum `[bestSeaD2, bestSeaT]` for `over` — zero full sorts, ~10× fewer allocations.
  2. In `src/sim/routes.js`, precompute `STEP_LEN = new Float32Array(H * 8)` once at module init (`Math.hypot(DX[k] * CL[y], DY[k])`), removing `Math.hypot` from the A* inner loops (`findPath:28`, `findSea:51`).
  3. In `processPathQueue()`, keep deterministic iteration order (still fixed `n` per year so replay stays 100% deterministic — **do not** use wall-clock budgets inside `step()`, which would break save-code determinism!), and cap `SEA_EXP` / run at most 1 sea pathfind per year (deferring additional queued sea routes to the next year) so spikes drop by ~3× without losing determinism.
- **Acceptance check:** `npm test` (including determinism & replay checks) passes unchanged; `node scripts/bench.mjs other-seed-42 2000` shows `rebuildLinks` < 15 ms and worst step < 110 ms (≥2× reduction) on x86 (projecting < 200 ms on Pi 5).

#### F5 — Performance (Pi 5 bottleneck): `roadSegments()` scans all 204,800 cells every ~220 ms (25 ms/call) despite `traffic.list` tracking active cells
- **Files:** `src/worker/paint.js:40,44,68-75,110`, `src/sim/state.js:18`
- **What's wrong:** `liveOverlay()` takes **25.0 ms** warm at year 1800 and runs every 220 ms (~4.5×/sec, consuming ~11% of a worker core on x86 and ~25% on Pi 5). `roadSegments()` zeroes two 204 KB typed arrays (`segDir`, `onPath`) and scans all `N = 204,800` cells in lines 68–75 to catch faded off-path traffic cells, even though `state.js` already maintains the sparse list `traffic.list[0..traffic.n]`.
- **Concrete fix:** Use incrementing stamp arrays (`Uint32Array` or `Int32Array` stamped per call, or clear only touched indices) and pass `traffic.list, traffic.n` into `roadSegments()` for live overlays so lines 68–75 iterate only over `0..traffic.n` instead of all `N` cells.
- **Acceptance check:** `npm test` passes (including `road segments join across the date line` and worker tests); warm benchmark of `liveOverlay()` drops from ~25 ms to < 8 ms.

#### F6 — Architecture (Source vs. Build): Committed `index.html` (298 KB) has no CI freshness check and repo lacks `AGENTS.md`
- **Files:** `index.html`, `.github/workflows/ci.yml`, `scripts/build.mjs`, (new) `AGENTS.md`
- **What's wrong:** `scripts/build.mjs` writes both committed `index.html` and gitignored `dist/index.html`. `.github/workflows/ci.yml` runs `npm run build` without checking `git diff --exit-code index.html`, so PRs editing `src/` can merge with a stale root `index.html` while `pages.yml` deploys the rebuilt `dist/`. Separately, the repo has no `AGENTS.md` linking to `ai_ops/AGENTS.md` (`AGENTS.md §8`) or documenting the custom bundler's constraints (no `import * as` inside `src/`, unique top-level names, never edit `index.html`).
- **Concrete fix:**
  1. Add `- run: git diff --exit-code index.html` after `npm run build` in `.github/workflows/ci.yml`.
  2. Add `AGENTS.md` at repo root referencing `github.com/Roids01/ai_ops/AGENTS.md`, `ai_ops/STATE.md`, the `src/` → `npm run build` rule (never edit `index.html` by hand), and the bundler rules in `scripts/build.mjs`.
- **Acceptance check:** `npm run build && git diff --exit-code index.html` exits `0`; CI workflow YAML parses cleanly and verifies `index.html` freshness on every push/PR.

#### F7 — Correctness / Scaling & Edge Cases: Unscaled harbor timber check (`GS²`), 65,536 pair-key ceiling, and deluge/warming overlap
- **Files:** `src/sim/land.js:61-62,73`, `src/sim/routes.js:37`, `src/sim/economy.js:8,42`, `src/sim/politics.js:19`, `src/sim/cataclysm.js:29`, `src/sim/step.js:91`
- **What's wrong:**
  1. `land.js:73` checks `s.gd[1] > 2` for harbor timber, but `s.gd[1]` sums over owned cells and scales by `G2 = GS * GS` (`4×` on the 640×320 v2 grid). Unlike `s.fert / G2`, this threshold wasn't scaled by `G2`, making harbors 4× easier to unlock on v2.
  2. `lkey` (`routes.js:37`), `realmPair` (`economy.js:8`), and `sim.adj` (`land.js:61-62`) pack IDs with `min * 65536 + max`. Because `sim.nextId` and `sim.nextRealm` never recycle across ages, very long multi-age runs reaching `65,536` IDs silently collide.
  3. In `cataclysm.js:29`, if warming (`sunk[i] === 2e9`) is active when a Deluge hits, `Math.max(sunk[i], until)` preserves `2e9`; `newAge()` cuts `sim.warm *= 0.3` (`< 0.04`), and 10 years later `step.js:91` drains those `2e9` cells even though the deluge should hold them under water until `until = y + 120..200`.
- **Concrete fix:**
  1. Change `land.js:73` to `s.gd[1] > 2 * G2`.
  2. Replace `65536` with `67108864` (`2^26`, safe up to `2^52 < Number.MAX_SAFE_INTEGER`, supporting 67M IDs without BigInt overhead) via a single shared `pairKey(a, b)` / `unpairKey` helper in `src/core/grid.js` or `src/sim/state.js`.
  3. In `cataclysm.js:29`, set `sunk[i] = sunk[i] === 2e9 ? until : Math.max(sunk[i], until)`.
- **Acceptance check:** Unit test verifies `pairKey(70000, 70001)` round-trips cleanly and a Deluge triggered while `sim.warm = 0.06` keeps coastal cells submerged past `y + 20`.

---

### Low

#### F8 — Architecture / CSP Resilience: Inline worker fallback uses `new Function` (`unsafe-eval`) while `dist/sim-worker.js` is unused
- **Files:** `src/ui/client.js:11,16-24`, `scripts/build.mjs:50`
- **What's wrong:** `scripts/build.mjs` builds `dist/sim-worker.js`, but `client.js` only attempts a `blob:` Worker and then falls straight back to `new Function('self', src)(fake)`, which also fails under strict CSP without `unsafe-eval`.
- **Concrete fix:** Before falling back to `new Function`, try `new Worker('./sim-worker.js')` when `location.protocol === 'http:' || location.protocol === 'https:'`.
- **Acceptance check:** Manual or headless check with `blob:` blocked loads `./sim-worker.js` cleanly on HTTP serving `dist/`.

#### F9 — Performance (World Generation on Pi 5): `generateWorld()` takes 1.4–2.2 s on x86 (~3.5–4.5 s on Pi 5)
- **Files:** `src/world/generate.js:38-60,136-145`
- **What's wrong:** The main terrain loop calls 3D `fbm()` across 7 noise fields for all 204,800 cells, and resource placement (`generate.js:136-145`) recomputes `Math.cos(lat)`, `Math.sin(lat)`, `Math.cos(lon)`, `Math.sin(lon)` up to 8× per land cell inside `rs(i, o, s)` instead of reusing row/column trig lookup tables (`sinLat[y]`, `cosLat[y]`, `sinLon[x]`, `cosLon[x]`).
- **Concrete fix:** Precompute `cosLat`/`sinLat` (length `H`) and `cosLon`/`sinLon` (length `W`) once at the top of `generateWorld()` and reuse them in both the plate/terrain pass (`lines 38-60`) and the resource pass (`lines 136-145`), and compute `(X, Y, Z)` once per land cell in `lines 137-145`. (Preserves bit-for-bit determinism as long as trig values match.)
- **Acceptance check:** `npm test` determinism checks pass and `npm run bench` generation times drop across all 7 presets.

#### F10 — Context Hygiene: Single-file built `index.html` (298 KB) sits at repo root
- **Files:** `index.html` (298 KB)
- **What's wrong:** `index.html` is the only large file in the repo (all `src/` files are 1.5–36 KB; no large JSON or binary assets exist). Agents scanning root files can accidentally read `index.html` whole, wasting context on duplicate compiled JS/HTML.
- **Concrete fix:** Document in `AGENTS.md` (part of **F6**) that `index.html` is generated output — never load or edit directly; inspect `src/` instead. Add a line-1 HTML comment `<!-- GENERATED BY scripts/build.mjs — DO NOT EDIT DIRECTLY -->` in `scripts/build.mjs`.
- **Acceptance check:** `head -n 1 index.html` shows the generated-file banner after `npm run build`.

---

## Testability Assessment

### Current coverage (`test/run.mjs`)
Strong headless foundation (12 sections, 77.4 s): grid wrapping/symmetry, all 7 planet presets, 900-year intervention run + core invariants, deterministic straight & sliced replay, delta-coded road snapshot round-trip, date-line road segments, spatial bucket vs. brute-force check, 1,600-year settlement-cap hierarchy, all 5 cataclysms, save-code versioning, real Node `worker_threads` round-trip, comparison worker, and narrative prose checks.

### Untested gaps
1. **Field & compartment bounds:** `invariants()` does not check `cleared[c] ∈ [0, 1]`, `forestPct/farmPct ∈ [0, 100]`, or SIR compartment conservation (`st.i + st.r <= 1`) — which is why **F1** and **F2** went undetected.
2. **Extreme `RULES` sliders:** `migration = 3`, `growth = 3`, `disease = 3`, `disaster = 3`, `cataclysm = 3` are never exercised — which is why **F3** went undetected.
3. **Renderer / projection / UI helpers / build sync:** `src/render/camera.js` (`proj`/`screenToCell` on map & globe), `src/ui/files.js` (`md2html`), `src/worker/report.js` HTML escaping, and `index.html` vs. `build().html` freshness have zero tests.

### 3 Highest-Value Tests to Add First
1. **Simulation physics & compartment bounds test:** Extend `invariants()` in `test/run.mjs` to assert `0 <= cleared[i] <= 1`, `0 <= forestPct <= 100`, `0 <= farmPct <= 100`, and for every active pathogen `0 <= st.i <= 1`, `0 <= st.r <= 1`, `st.i + st.r <= 1 + 1e-9`; add a dedicated fast-virus (`p.dur = 0.08`) test (**F1**, **F2**).
2. **Extreme-rules & coastal-flood conservation test:** Run 400–500 years under `{ growth: 3, war: 3, disease: 3, disaster: 3, migration: 3, cataclysm: 2 }` plus an explicit sea-rise flood + deluge overlap test (**F3**, **F7**).
3. **Camera round-trip & build-sync test:** Test `screenToCell(proj(x, y))` across the date line and globe front hemisphere in `src/render/camera.js`, and assert `build().html === readFileSync('index.html', 'utf8')` (**F6**).

---

## Steps (Recommended Order of Work — split into Phase 1 Correctness & Phase 2 Pi 5 Perf, Executor: Claude)

### Phase 1 — Correctness, `PA3.` save-code bump & repo hygiene (do first, PR #1)
1. [ ] **Repo hygiene & CI guard (F6, F10):** Add `AGENTS.md` (linking to `ai_ops/AGENTS.md` + bundler/build rules), add generated-file header in `scripts/build.mjs`, and add `git diff --exit-code index.html` to `.github/workflows/ci.yml` — files: `AGENTS.md`, `scripts/build.mjs`, `.github/workflows/ci.yml` — command: `npm run build && git diff --exit-code index.html`.
2. [ ] **Fix math & conservation bugs (F1, F2, F3, F7):** Clamp `cleared[c]` and `Uint8Array` writes (`land.js`, `paint.js`, `history.js`), switch `disease.js` SIR substeps to exponential transition fractions, cap `migrate()` outflow (`migration.js`), scale harbor timber check by `G2`, widen `pairKey` to `2^26`, and fix deluge/warming `sunk` overlap (`cataclysm.js`) — files: `src/sim/land.js`, `src/sim/disease.js`, `src/sim/migration.js`, `src/sim/routes.js`, `src/sim/economy.js`, `src/sim/politics.js`, `src/sim/cataclysm.js`, `src/sim/history.js`, `src/worker/paint.js`.
3. [ ] **Bump save-code prefix to `PA3.` with `PA2.` compatibility notice:** Set `SAVE_PREFIX = 'PA3.'`, `SAVE_V = 4` in `src/worker/host.js:15`; accept `PA3.` in `parseSave()` (`src/ui/files.js:16-23`) and keep `PA2.` loadable with a flag (`warnOld: 2`) that shows a short toast in `src/ui/main.js:240-243` (`"Made before the December fixes; replay may differ."`) — files: `src/worker/host.js`, `src/ui/files.js`, `src/ui/main.js`, `README.md`.
4. [ ] **Add the 3 highest-value tests & rebuild:** Extend `invariants()` for `cleared`/SIR/forest bounds, add extreme-rules + flood/deluge + fast-virus tests, update save-code tests for `PA3.`/`PA2.`/`PA1.`, and add `camera.js` round-trip + `index.html` build-sync tests; run `npm run build && npm test` on branch `claude/correctness-pa3` and open a PR — files: `test/run.mjs`, `index.html`.

### Phase 2 — Pi 5 hot-path performance (separate follow-up PR, after Pi 5 server work resumes)
5. [ ] **Optimize Pi 5 hot paths (F4, F5, F9; F8 optional):** Bounded top-`k` selection in `rebuildLinks()`, precomputed `STEP_LEN` and deterministic per-year sea-search throttling in `routes.js`, sparse `traffic.list` iteration in `roadSegments()` (`paint.js`), and cached trig tables in `generateWorld()` (`generate.js`); run `npm run build && npm test && npm run bench` on a separate branch (`claude/pi5-perf`) — files: `src/sim/routes.js`, `src/worker/paint.js`, `src/world/generate.js`.

## Acceptance checks
- [ ] *(Phase 1)* `npm test` passes 100% (including all 3 new test groups + `PA3.`/`PA2.`/`PA1.` save parsing) with zero invariant failures.
- [ ] *(Phase 1)* `other-seed-42` at year 2000 has `0` cells with `cleared[c] > 1.0`, `0` SIR compartment overflows, and conserved population under `RULES.migration = 3`.
- [ ] *(Phase 1)* `npm run build && git diff --exit-code index.html` exits `0`.
- [ ] *(Phase 2)* `npm run bench` shows worst-step spike cut by ≥50% (from 279 ms to <110 ms on x86) and `liveOverlay()` < 8 ms.

## Risks / open questions
- **Save-code replay compatibility (resolved in Phase 1):** Bumping `SAVE_PREFIX` to `PA3.` clearly separates post-fix worlds while keeping `PA2.` codes loadable with a one-line warning that replay may differ. Note: if Phase 2 changes `processPathQueue()` sea-search pacing (`F4`), keep `F4` determinism-preserving or avoid changing RNG/order in `routes.js` so `PA3.` saves stay compatible across Phase 2 (pure speedups in `rebuildLinks` / `STEP_LEN` / `roadSegments` / `generateWorld` do not alter simulation trajectories!).
- **Pi 5 GPU check:** Real Pi 5 Chromium/VideoCore VII FPS hasn't been measured yet; defer until Pi 5 transitions from robotics experiments to always-on server use.

## Proposed `STATE.md` row
```markdown
| plasmodium-atlas | Full-repo audit & 2-phase plan drafted (`plans/2026-12-05-plasmodium-atlas-audit.md`: Phase 1 correctness F1–F3/F7 + `PA3.` save bump; Phase 2 Pi 5 perf F4–F5 deferred) | 12/12 test sections pass (77.4 s); bench 11.3 ms/yr @ yr 2000 (worst step 279 ms) | Alex: approve Phase 1 of `plans/2026-12-05-plasmodium-atlas-audit.md`; Claude: execute Phase 1 on branch + PR | Alex → Claude | 2026-12-05 |
```

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
