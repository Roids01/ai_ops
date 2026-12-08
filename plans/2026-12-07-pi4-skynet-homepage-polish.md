---
project: pi4-skynet
title: Homepage Momus x Cyber Dragon polish, Daily/Skynet tabs, Garden & MBTA departure boards
author: gemini
executor: claude
status: draft
created: 2026-12-07
---

## Goal
Polish the live Homepage dashboard (`http://skynet:3000`, config at `~/skynet-stack/homepage/config` on `skynet`) under the **Momus × Cyber Dragon** theme: organize into `Daily` (default) and `Skynet` tabs for fast phone checks over Tailscale, add live status coloring to all Garden metrics (including `HH:MM` stale detection), and style the three MBTA transit cards (`Chelsea ⇄ Brigham Circle`, `Commuter Rail`, `My Stations` — plus future `Buses`) like a readable departure board.

## Context
- Live dashboard runs in Docker from `~/skynet-stack` on `skynet` (reached via `ssh roids01@skynet` from `node`; `~/skynet-stack/homepage/config` is owned by `roids01`).
- Prior redacted template backup lives in `pi-setup/homepage/` (from the older `Core Services` / `System` / `Projects` layout); the live config on `skynet` now includes:
  - Header row: `SKYNET // ONLINE`, Glances resources bar, search, clock, Chelsea weather.
  - `GARDEN` group: `Air & Light` (`air_f`, `humidity`, `light_vis`) and `Hydro & Peppers` (`water_f`, `soil_pct`, `time`) reading `latest.json`. `AIR` and `RESERVOIR` already have partial green styling — **read existing `custom.css` and `custom.js` first and extend without duplicating rules.**
  - `SKYNET` group: `Pi-hole`, `Uptime Kuma`, `ntfy`, `Portainer`, `Glances`.
  - `COMMUTE` group:
    - `Chelsea ⇄ Brigham Circle` (`SL3 from Chelsea`, `Green E from Brigham`, `Service`, `Updated`).
    - `Commuter Rail` (`To Providence`, `To Worcester`, clock times like `9:40p, 10:45p`).
  - `STATIONS` group:
    - `My Stations` (11 rows, live values like `"Oak Grove 3 · Forest Hills 6"`). Note: `"—"` currently appears due to a separate script-side station ID bug Alex is fixing; design for live values and still dim `"—"` rows.
  - Future cards to stay compatible with: `Buses` (routes `39, 104, 111, 112, 116`) in `COMMUTE`, and `Intel Watch` (`plans/2026-12-06-pi4-skynet-momus-homepage-widget.md`) in `Skynet`.
- Either Claude Code or a local Antigravity session on `node` (with passwordless `ssh roids01@skynet` over Tailscale) can execute this plan once approved.

## Guardrails (must follow on every step)
- **Backup first:** Copy `~/skynet-stack/homepage/config` to `~/skynet-stack/homepage/config.bak-$(date +%Y%m%d-%H%M%S)` before any edit and print the exact rollback command.
- **Allowed files only:** Only edit `custom.css`, `custom.js`, and `settings.yaml`. Do **not** modify `services.yaml`, `docker-compose.yml`, or anything else on `skynet`.
- **Real DOM only:** Inspect the real rendered DOM at `http://skynet:3000` before writing selectors — never guess class names.
- **Dynamic re-application:** Widgets refresh on timers, so `custom.js` must re-apply via `MutationObserver` (idempotent, avoiding infinite observer loops when wrapping spans/chips).
- **No external scripts or trackers:** Web fonts (e.g., Google Fonts) are fine; zero third-party JS.
- **Per-step verification:** After each step, restart Homepage (`docker restart homepage`, or `sudo docker restart homepage` if required), check `docker logs homepage --tail 30` for errors, confirm `http://skynet:3000` loads cleanly, share a screenshot/summary, and remind Alex to hard-refresh (`Ctrl+Shift+R`).
- **No secrets/tailnet IPs in git:** Never commit tailnet IPs, LAN IPs, or API keys when updating `ai_ops/pi-setup/homepage/`.

## Design Specification (Locked Decisions)

### 1. Theme & Color Discipline ("Momus × Cyber Dragon")
- Keep the obsidian dark base (`#050912`) and existing cyan hex-grid background.
- Gunmetal/chrome armor panels with crisp cyan border glow (`#00e5ff`), subtle chrome top highlights, minimal corner ticks, and clean hover states. Reserve satin gold (`#d4af37`) sparingly for subtle Momus accents (e.g., header divider / icon hover).
- Typography: `Orbitron` (brand + group headings), `Rajdhani` (card titles + labels), `JetBrains Mono` with `font-variant-numeric: tabular-nums` (all numbers, clocks, and arrival times).
- **Strict semantic colors (no overloading amber):**
  - **Normal transit digits:** Cyan (`#00e5ff`) — **not** amber.
  - **OK / Good service:** Emerald green (`#34d399`).
  - **Watch / `(late)`:** Amber (`#fbbf24`) — reserved strictly for warning/late states so `(late)` immediately pops against cyan times.
  - **Problem / `Suspended` / `cancelled` / Service alert / Stale `Updated`:** Crimson red (`#f87171`).
  - **Neutral / Scheduled `*` / Empty `—`:** Muted steel (`#8fa6c4`), dimmed (`opacity: 0.45–0.55`) for `*` and `—`.

### 2. Tabs & Layout (`settings.yaml`)
- **`Daily` (default tab):** `Commute` (left column) + `Stations` (right column) at the top for fast phone checks, with `Garden` (2-column row) below.
- **`Skynet` tab:** `Skynet` (5-column row) + space for future `Intel Watch` (2-column row).
- Keep the header command bar cohesive across both tabs; ensure clean vertical stacking and zero horizontal overflow on mobile (`390px`).

### 3. Garden Status Thresholds (`custom.js` + `custom.css`)
Extend existing `Air & Light` / `Hydro & Peppers` rules without duplicating them:
- **Reservoir water (`water_f`):** `65–72 °F` green · `60–65` or `72–76 °F` amber · else red.
- **Air (`air_f`):** `60–85 °F` green · `55–60` or `85–90 °F` amber · else red.
- **Humidity (`humidity`):** `40–70%` green · `30–40` or `70–80%` amber · else red.
- **Pepper soil (`soil_pct`):** Always neutral (`0%` is expected in winter).
- **Light (`light_vis`):** Always neutral.
- **Updated (`time`):** Displays `"HH:MM"` (24-hour, no date). Compare against browser local time with midnight rollover and a 2-minute clock-skew guard; turn **red** if older than `30` minutes:
  ```js
  const m = text.trim().match(/^(\d{1,2}):(\d{2})$/);
  if (m) {
    const now = new Date();
    const nowMin = now.getHours() * 60 + now.getMinutes();
    const updMin = parseInt(m[1], 10) * 60 + parseInt(m[2], 10);
    let ageMin = nowMin - updMin;
    if (ageMin < -2) ageMin += 1440; // later than now (>2m skew) => yesterday
    if (ageMin < 0) ageMin = 0;      // tiny clock skew => fresh
    const isStale = ageMin > 30;
  }
  ```

### 4. MBTA Transit Departure Boards (`custom.js` + `custom.css`)
Use shared departure-board classes across all transit cards so the upcoming **`Buses`** card (`39, 104, 111, 112, 116`, MBTA Bus yellow `#FFC72C` accent) inherits the layout cleanly:

- **`Chelsea ⇄ Brigham Circle`:**
  - Monospace cyan (`#00e5ff`) arrival times; times ending in `*` (schedule-only; appears only on this card, never Commuter Rail) are wrapped and dimmed.
  - Any row containing `"Suspended"` (case-insensitive) renders in red.
  - **`Service` row:** When `"Good service"`, show compact green status styling. When anything else, switch the row out of right-aligned single-line flex into a **full-width, left-aligned wrapping red alert banner** (3px red left bar, soft crimson fill, full wrap, no clipping).
- **`Commuter Rail`:**
  - Subtle MBTA Commuter Rail purple (`#80276C`) accent on the card/rows.
  - Clock times (`9:40p, 10:45p`) in cyan monospace (never contains `*`).
  - Highlight `(late)` in amber (`#fbbf24`) and `cancelled` in red (`#f87171`).
- **`My Stations` (11 rows, live values like `"Oak Grove 3 · Forest Hills 6"`):**
  - **Station-level line dots** next to station name:
    - Orange (`#ED8B00`): `Malden Center`, `Wellington`, `Assembly`, `Chinatown`, `Back Bay`
    - Orange + Green (`#ED8B00` + `#00843D` w/ subtle emerald glow): `North Station`, `Haymarket`
    - Red + Green (`#DA291C` + `#00843D` w/ subtle emerald glow): `Park Street`
    - Green (`#00843D` w/ subtle emerald glow): `Boylston`, `Longwood Medical`, `Brigham Circle`
  - **Hybrid destination chips:** Split live values on `·` into inline chips — each chip gets a **small line-colored dot**, muted chrome headsign text, and **uniform cyan (`#00e5ff`) digits** (MBTA green `#00843D` is too dark for digit text on `#050912`).
  - **Exact headsign → line lookup table (pre-abbreviated by Alex's script):**
    - **Orange (`#ED8B00`):** `"Oak Grove"`, `"Forest Hills"`
    - **Red (`#DA291C`):** `"Alewife"`, `"Ashmont"`, `"Braintree"`
    - **Green (`#00843D` w/ glow):** `"BC"`, `"Clev Cir"`, `"Riverside"`, `"Heath St"`, `"Medford"`, `"Union Sq"`, `"Gov Ctr"`, `"Park St"`, `"North"`, `"Kenmore"`, `"Lechmere"`, plus any unmatched headsign at a Green-only station (`Boylston`, `Longwood Medical`, `Brigham Circle`)
    - **Unknown elsewhere:** neutral steel dot (`#687784`)
  - Dim `"—"` rows (`opacity: 0.45`) cleanly without collapsing height.

## Steps

1. [ ] `[pi4]` **Step 1 — Backup, Audit & Live DOM Inspection (no edits yet):**
   - Back up config on `skynet`:
     ```bash
     ssh roids01@skynet 'BACKUP=~/skynet-stack/homepage/config.bak-$(date +%Y%m%d-%H%M%S) && cp -a ~/skynet-stack/homepage/config "$BACKUP" && echo "Backup: $BACKUP" && echo "Rollback: rm -rf ~/skynet-stack/homepage/config && cp -a $BACKUP ~/skynet-stack/homepage/config && docker restart homepage"'
     ```
   - Read current `~/skynet-stack/homepage/config/{settings.yaml,custom.css,custom.js}` on `skynet`.
   - Inspect the live rendered DOM at `http://skynet:3000` (all groups/cards: header, `GARDEN`, `SKYNET`, `COMMUTE`, `STATIONS`) and report the real selectors to Alex before editing.
2. [ ] `[pi4]` **Step 2 — Tabs, Layout & Base Theme Polish:**
   - Update `settings.yaml` to configure `Daily` (default: `Commute`, `Stations`, `Garden`) and `Skynet` (`Skynet` services) tabs while keeping header widgets intact.
   - Extend `custom.css` for cohesive Momus × Cyber Dragon header glow, group headings, tab bar styling, card borders/hover states, `SKYNET` card padding balance, and `JetBrains Mono` `tabular-nums` typography.
   - Restart `homepage`, check `docker logs homepage --tail 30`, confirm load + screenshot, remind Alex to `Ctrl+Shift+R`.
3. [ ] `[pi4]` **Step 3 — Garden Status Coloring (`custom.js` + `custom.css`):**
   - Extend existing `custom.js` / `custom.css` (without duplicating existing Air/Reservoir rules) to apply green/amber/red states for Reservoir, Air, Humidity, neutral Pepper Soil/Light, and `HH:MM` stale `Updated` (`> 30 min`, midnight rollover + 2-min skew guard) via `MutationObserver`.
   - Verify no observer loops, restart `homepage`, check logs, share screenshot/summary, remind Alex to `Ctrl+Shift+R`.
4. [ ] `[pi4]` **Step 4 — MBTA Commute & Stations Departure Boards (`custom.js` + `custom.css`):**
   - Style `Chelsea ⇄ Brigham Circle` (cyan digits, dimmed `*`, red `Suspended`, full-width wrapping red `Service` alert banner when not `"Good service"`).
   - Style `Commuter Rail` (purple accent, cyan times, amber `(late)`, red `cancelled`).
   - Style `My Stations` (station line dots, `·`-split hybrid destination chips with exact headsign→line map + cyan digits, dimmed `—`, and shared classes ready for future `Buses`).
   - Restart `homepage`, check logs, share screenshot/summary, remind Alex to `Ctrl+Shift+R`.
5. [ ] `[pi4]` **Step 5 — Phone Responsive Polish (`390px` viewport):**
   - Refine `@media (max-width: 640px)` rules in `custom.css`: single-column tab/card flow, crisp wrapping of `My Stations` live rows (`"Oak Grove 3 · Forest Hills 6"`), non-wrapping Garden metric values, tidy header bar, zero horizontal scroll.
   - Restart `homepage`, check logs, capture desktop + `390px` phone screenshots, remind Alex to `Ctrl+Shift+R`.
6. [ ] **Step 6 — Redacted Backup & Closeout (`ai_ops`):**
   - Copy updated redacted `settings.yaml`, `custom.css`, `custom.js` (confirming zero IPs/keys) into `ai_ops/pi-setup/homepage/`.
   - Update `## Results` below, set `status: done`, update `ai_ops/STATE.md`, and push.

## Acceptance checks
- [ ] Backup directory `~/skynet-stack/homepage/config.bak-*` exists on `skynet` and rollback command was reported before any edits.
- [ ] Only `settings.yaml`, `custom.css`, and `custom.js` were modified on `skynet` (`services.yaml` and `docker-compose.yml` untouched).
- [ ] `docker logs homepage --tail 30` shows zero errors after every restart and `http://skynet:3000` loads cleanly.
- [ ] `Daily` tab is default (showing `Commute`, `Stations`, `Garden`); `Skynet` tab shows `Skynet` services cleanly.
- [ ] All 5 Garden rules apply accurately on initial load and after widget refresh (including `HH:MM` midnight rollover with 2-min skew guard).
- [ ] Transit digits render in cyan (`#00e5ff`); `(late)` renders in amber (`#fbbf24`); `Suspended`, `cancelled`, and non-`"Good service"` banners render in red (`#f87171`); `*` (Chelsea card only) and `—` render dimmed.
- [ ] `My Stations` displays station line dots and hybrid destination chips (line-colored dot + cyan digits) using the exact headsign map without breaking on `"—"` or live multi-destination strings.
- [ ] `390px` phone viewport has zero horizontal overflow and readable transit/garden cards.
- [ ] Zero tailnet IPs, LAN IPs, or API keys committed to `ai_ops`.

## Risks / open questions
- **Live station data timing:** `My Stations` currently returns `"—"` until Alex's script-side station ID fix lands; Step 4 should be tested both with `"—"` and against live `"Oak Grove 3 · Forest Hills 6"` values (or DOM-simulated live values if the fix is still in progress).
- **Upcoming `Buses` card (`39, 104, 111, 112, 116`):** Shared departure-board CSS classes should target the `Commute` group or generic customapi list rows so adding `Buses` later needs minimal/zero CSS changes.
- **Observer loop safety:** Wrapping text nodes into destination chips/spans inside a `MutationObserver` can re-trigger the observer if not guarded (store a `data-raw` attribute on the value element and skip re-rendering when the raw text hasn't changed, or disconnect/reconnect around DOM mutations).

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
