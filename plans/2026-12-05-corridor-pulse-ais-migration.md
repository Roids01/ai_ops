---
project: corridor-pulse
title: Migrate Live AIS Ship Collector off aisstream.io before Dec 31, 2026 Shutdown
author: gemini
executor: claude
status: draft
created: 2026-12-05
---

## Goal
Replace `aisstream.io` (permanently shutting down **December 31, 2026 UTC**; new sign-ups already closed) in Corridor Pulse's Netlify sampler (`netlify/functions/ais-collect.mjs`) and Raspberry Pi continuous streamer (`pi/ais-stream.mjs`) with **Open Waters AIS** (`ais.openwaters.io`), preserving all 11 global chokepoint boxes + Boston Harbor / Chelsea Creek with proper `User-Agent`, attribution, and license compliance.

## Context
- **Deadline:** `aisstream.io` shuts down **2026-12-31 23:59 UTC** (confirmed by maintainers on 2026-12-03 in `aisstream/issues`; `wss://stream.aisstream.io/v0/stream` will stop connecting).
- **What depends on AIS in `corridor-pulse`:**
  - `netlify/lib/shipping.mjs:274-322` (`AIS_URL`, `BOXES`, `foldAis`, `summarizeAis`, `sampleAis`)
  - `netlify/functions/ais-collect.mjs` (30-min Netlify scheduled sampler, 18 s listen window → `ais`, `ais-types`, `ais-history`, `ais-status`, `ais-info`, `updateHarbor`)
  - `pi/ais-stream.mjs`, `pi/.env.example`, `pi/corridor-ais.service`, `pi/README.md` (optional 24/7 Pi streamer posting to `/api/ingest`)
  - UI & docs referencing `aisstream.io`: `shipping.html:227`, `shipping.js:507`, `meta.js:24,38`, `status.html:89`, `README.md:191,208,210,321,327`
  - **Unaffected:** `shipping-collect.mjs` (IMF PortWatch daily chokepoint transits, FRED oil/fuel prices, ASAM, NHC/EONET storms, Gatun Lake) does **not** use `aisstream.io`.
  - **Export license check:** `netlify/lib/export.mjs` does **not** export raw AIS ship positions (only countries, risk, changes, meetings, mentions, votes) — good for AISHub's 2027 no-raw-redistribution terms.

### Alternatives evaluated (checked 2026-12-05)

| Provider | Free tier? | Protocol | Coverage | Limits / Redistribution | Verdict |
|---|---|---|---|---|---|
| **Open Waters AIS** (`ais.openwaters.io`) | Yes — anonymous or free personal token (one-click, no email, never expires) | WebSocket `/v0/stream` (**aisstream-compatible**), `/v1/stream` (native + `snapshot: true`), REST tracks | Nordic live (Kystverket/Digitraffic) + volunteer receivers + worldwide terrestrial via AISHub (~1 min lag) + `aisstream` until Dec 31 | Personal token: 2 streams, 50 msg/s, **400 deg²** subscribed area. Per-source attribution required; AISHub allows credited displays/stats, bars raw redistribution (effective Jan 1, 2027). | **Recommended (Phase 1 + Phase 2)** |
| **AISHub** (`aishub.net`) | Only if contributing an active AIS receiver (≥10 vessels 7-day avg, 90% uptime) | REST polling (≤1/min) | Worldwide terrestrial (~1 min lag) | Credited displays & derived stats OK; no raw redistribution. | **Optional Phase 3** if Alex adds a ~$30 RTL-SDR in Chelsea |
| **Open gov feeds** (Digitraffic, Kystverket, BarentsWatch) | Yes | MQTT / TCP / Kafka | Nordic / EU inland only | Open (CC BY 4.0 / NLOD 2.0) | Insufficient (no Hormuz, Malacca, Suez, Panama, Boston) |
| **Marinesia / VesselFinder / Datalastic / Kpler** | No (€14/qtr to €199–€679+/mo) | REST / credit-based | Global | Most ban public display on web apps | Reject unless free coverage proves unusable |

### Bounding-box area math vs. Open Waters AIS personal token limit (`400 deg²`)
Corridor Pulse's 12 boxes in `netlify/lib/shipping.mjs:9-44`:
- `hormuz` (1.6×2.4 = 3.84) + `malacca` (3.5×5.7 = 19.95) + `bab` (1.8×1.6 = 2.88) + `suez` (1.6×0.5 = 0.80) + `cape` (3.0×4.0 = 12.00) + `panama` (1.0×0.9 = 0.90) + `taiwan` (3.3×3.2 = 10.56) + `turkish` (1.4×3.3 = 4.62) + `danish` (1.5×2.6 = 3.90) + `gibraltar` (0.7×1.5 = 1.05) + `dover` (0.8×1.4 = 1.12) + `boston` (0.14×0.20 = 0.028)
- **Sum of all 12 boxes = `61.65 deg²`**, well inside the **400 deg²** personal-token cap (15.4% of limit).
- **Mandatory header:** Open Waters AIS requires a valid `User-Agent` header naming app, version, and URL/email (e.g. `corridor-pulse/1.0 (+https://github.com/Roids01/corridor-pulse)`) on all connections. Neither `shipping.mjs` nor `pi/ais-stream.mjs` currently sets one.

---

## Steps

### Phase 1 — Drop-in cutover to Open Waters AIS `/v0/stream` (before Dec 31, 2026)
1. [ ] **Alex (1 min):** Generate a free personal token at `https://openwaters.io/ais/token/` (no account/email needed; save it safely — it's browser-generated) and add it to Netlify Site Configuration → Environment Variables as `OPENWATERS_TOKEN` (keep `AISSTREAM_API_KEY` untouched until verified, then delete after cutover).
2. [ ] **Live coverage pre-check (before coding cutover):** Run a quick local 30 s test against `wss://ais.openwaters.io/v0/stream` (and/or `/v1/stream` inspecting each event's `source` field) to verify:
   - Open Waters accepts all 12 `BoundingBoxes` in one subscription (sum `61.65 deg²` vs. per-box count limit).
   - Non-`aisstream` sources (`aishub` / volunteers / Nordic) actually report vessels in **Boston Harbor** and key chokepoints (so coverage won't go dark on Jan 1 when Open Waters itself drops `aisstream` as an upstream).
3. [ ] **Update `netlify/lib/shipping.mjs`:**
   - Change `AIS_URL` default to `"wss://ais.openwaters.io/v0/stream"` (allow override via `AIS_WS_URL` env var or parameter for easy future switches).
   - Add `AIS_USER_AGENT = "corridor-pulse/1.0 (+https://github.com/Roids01/corridor-pulse)"` and pass `{ headers: { "User-Agent": AIS_USER_AGENT } }` to `new WS(url, opts)` in `sampleAis()` (keeping compatibility with `FakeWS` in tests).
   - Handle Open Waters error/close reasons clearly (`ws.onclose` code/reason captured when `ships.size === 0` so quota/area/UA rejections surface in `ais-status` instead of silent empty runs).
4. [ ] **Update `netlify/functions/ais-collect.mjs` and `pi/ais-stream.mjs`:**
   - Read `process.env.OPENWATERS_TOKEN || process.env.AISSTREAM_API_KEY` (preferring `OPENWATERS_TOKEN`, warning if missing).
   - Pass `{ headers: { "User-Agent": AIS_USER_AGENT } }` in `pi/ais-stream.mjs:23` and log close code/reason cleanly.
   - Update error prefix from `"aisstream: "` to `"ais: "` (and `status.html:89` label from `aisstream.io` to `Open Waters AIS`).
   - Update `pi/.env.example`, `pi/corridor-ais.service`, `pi/README.md`.
5. [ ] **Update attribution & UI copy (required by Open Waters / AISHub terms):**
   - Update `shipping.html:227`, `shipping.js:507`, `meta.js:24,38`, `status.html:89`, and `README.md` to credit **Open Waters AIS** (ODbL 1.0 volunteer data, AISHub contributors, Kystverket NLOD 2.0, Fintraffic Digitraffic CC BY 4.0) instead of `aisstream.io`.
   - Keep raw ship positions excluded from `/api/export` (`netlify/lib/export.mjs`).
6. [ ] **Update tests & verify:**
   - Update `netlify/lib/shipping.test.mjs` to assert `User-Agent` header is passed to `WS`, close reason surfaces when no ships arrive, and custom `AIS_URL` override works.
   - Run `npm test` and `node tools/smoke.mjs` on branch `claude/ais-openwaters-migration`; open PR (never push directly to `main`, per `corridor-pulse/AGENTS.md`).

### Phase 2 — Native `/v1/stream` + `snapshot: true` upgrade (optional follow-up, Jan 2027)
7. [ ] Migrate `sampleAis()` and `pi/ais-stream.mjs` from `/v0/stream` to Open Waters' native `/v1/stream` with `snapshot: true` so the 30-minute Netlify sampler immediately receives cached vessel positions (including moored/slow tankers in Chelsea Creek & Mystic River that broadcast only every 3 minutes) and finishes in ~3–5 s instead of waiting 18 s — cutting Netlify function runtime by ~75% and recording per-vessel `source` for accurate attribution and outage diagnostics.

### Phase 3 — Local Boston Harbor RTL-SDR receiver on `skynet` (optional long-term resilience)
8. [ ] *(Optional hardware: ~$30 RTL-SDR v4 + tuned VHF antenna on Pi 4 `skynet` in Chelsea, MA)* Run `AIS-catcher` with MQTT output to Open Waters AIS (and optionally AISHub). Benefits: (a) zero-dependency live local coverage of Boston Harbor, Chelsea Creek fuel terminals, and Everett LNG terminal; (b) delivering ≥1,000 unique messages/24 h automatically upgrades the same Open Waters token to **Contributor tier** (5 streams, 200 msg/s, **unlimited area**, raw NMEA, commercial-eligible).

## Acceptance checks
- [ ] `npm test` and `node tools/smoke.mjs` pass 100% on the migration branch.
- [ ] Live 30 s smoke test against `wss://ais.openwaters.io/v0/stream` with `OPENWATERS_TOKEN` returns ships in Boston Harbor + chokepoints with `User-Agent` accepted and zero protocol/area-limit errors.
- [ ] Zero remaining runtime connections to `stream.aisstream.io`.
- [ ] `shipping.html`, `meta.js`, and `status.html` carry Open Waters AIS + AISHub attribution; `/api/export` does not redistribute raw AIS positions.
- [ ] PR opened against `Roids01/corridor-pulse` (batched before merging to `main` to conserve Netlify deploy credits).

## Risks / open questions
- **Post-Dec 31 coverage drop in Middle East / Red Sea / Boston:** Open Waters AIS currently includes `aisstream.io` as one upstream until Dec 31. Step 2's pre-check *must* inspect `source` on `/v1/stream` (or `/v1/stations`) to verify AISHub/volunteer coverage in Hormuz, Bab el-Mandeb, Suez, and Boston Harbor independent of `aisstream`. Note that daily chokepoint transit counts come from **IMF PortWatch** (satellite AIS, unaffected by `aisstream.io`), so chokepoint volume metrics remain intact regardless.
- **AISHub terms (effective Jan 1, 2027):** Credited map display and derived harbor events/counts are permitted; raw position redistribution is prohibited. Verify `/api/shipping` is intended strictly for Corridor Pulse's own UI (not promoted as an open raw-AIS redistribution endpoint).
- **Open Waters bounding-box validation:** Verify in Step 2 whether `400 deg²` checks the sum of the 12 boxes (`61.65 deg²`) or the enclosing hull. If enclosing hull, fall back to splitting across 2 streams or prioritizing Boston + top chokepoints (or Phase 3 contributor tier for unlimited area).

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
