---
project: pi4-skynet
title: Intelligence Dashboard — Geopolitical Feed (ReliefWeb disasters & crises)
author: claude
executor: claude (steps 1-4) / node-local agent (steps 5-6)
status: in-progress   # draft → approved → in-progress → done
created: 2026-12-03
---

## Goal
Add the third collector to `skynet_intel`: ReliefWeb's disaster and crisis records (UN OCHA) as `geopolitical` events. It's built and tested offline now, and switched on later once Alex has a ReliefWeb app name. Nothing is deployed to skynet in Part A.

## Context
- Builds on the collector MVP (`plans/2026-12-03-pi4-skynet-intel-collector-mvp.md`, Part A done at `skynet_intel@508fa7b`; Part B not yet run on skynet).
- Approved by Alex in chat on 2026-12-03 ("build something while I'm away", picked the geopolitical feed).
- **ReliefWeb API v2 needs a pre-approved `appname` on every request.** Since 1 Nov 2025, unrequested or generic app names are rejected (403), and v1 is retired. Docs: https://apidoc.reliefweb.int/ · Request form linked from https://reliefweb.int/blogpost/upcoming-changes-reliefweb-api-what-you-need-know
- Disaster `status` values: `alert` (newly declared/expected), `current` (ongoing), `past`.
- Endpoint: `GET https://api.reliefweb.int/v2/disasters?appname=<APPNAME>&limit=20&sort[]=date.created:desc&fields[include][]=…`. Response shape `{totalCount, count, data:[{id, score, href, fields:{…}}]}`.
- Roadmap after this: **MBTA commute feed, Chelsea → Brigham Circle (SL3 + Green Line E)**, picked by Alex 2026-12-03.

## Design
- **Off by default:** the collector reads `RELIEFWEB_APPNAME` from `.env`. When it's empty, `run` prints `skipped` for `reliefweb`, its `sources` row is `enabled=0`, and Momus doesn't count it as a fault. Asking for `--source reliefweb` without an app name exits 1 with a clear message.
- **Rows → `events`:** `source_id=reliefweb`, `domain=geopolitical`, `external_id`=ReliefWeb id, `published_at`=`date.created` (UTC), `title`=`name`, `summary`="Status · type · countries", `url`=`url_alias` or `url`, `severity`=`status`, `payload_json`= glide, ISO3 codes, types, `date.event`.
- **Status changes:** an `alert` that becomes `current` keeps the same id, so `INSERT OR IGNORE` keeps the first status. Tracking status changes is out of scope for this plan (noted as a follow-up).
- **Cadence:** same 6-hour timer; one request of ~20 records per run. No change to the systemd units.
- **Footprint:** ~1 KB per new disaster; ReliefWeb adds roughly 5–15 a week → well under 1 MB/year.

## Steps

### Part A — code & offline tests (Executor: Claude)
1. [x] Branch `claude/reliefweb-feed` off `claude/intel-collector-mvp` in `skynet_intel`.
2. [x] `src/skynet_intel/collectors/reliefweb.py` + registry entry; `Collector.is_configured()` / `enabled` support in `register_sources` and `cmd_run`; `.env.example` gets `RELIEFWEB_APPNAME=`; README and AGENTS layout updated.
   - *Acceptance:* `skynet-intel run --dry-run` without an app name shows `reliefweb skipped`; with one, the URL carries `appname=` and the include fields.
3. [x] Tests + fixture (`tests/fixtures/reliefweb_disasters.json`, `tests/test_reliefweb.py`, CLI cases).
   - *Acceptance:* full suite passes offline: parsing, missing-field rejection, malformed JSON error, skip-when-unconfigured, not flagged by Momus while disabled, flagged if enabled and failing, 403 surfaces as an error.
4. [x] Push branch; record results here; update `STATE.md`.

### Part B — switch on (Executor: node-local agent, after the MVP's Part B)
5. [ ] **Alex:** request a ReliefWeb app name (specific, e.g. `skynet-intel-<something-unique>`), then put it in `/home/roids01/skynet_intel/.env` as `RELIEFWEB_APPNAME=`.
6. [ ] [pi4] Merge `claude/reliefweb-feed` after the MVP is on `main`; on skynet `git pull`, `pip install -e .`, run `skynet-intel run --source reliefweb --dry-run` then a real run; `skynet-intel status --plain` shows 3 sources nominal.
   - *Acceptance:* live response matches the fixture shape (`data[].fields.name/status/date.created`); ≥1 `geopolitical` event stored; second run inserts 0; no change to systemd units or Docker.

## Acceptance checks
- [ ] Offline suite green; no network in tests.
- [ ] With `RELIEFWEB_APPNAME` unset, behavior and Momus verdict are identical to the MVP.
- [ ] No app name, token, or `.env` committed.

## Risks / open questions
- **App-name approval** is manual on ReliefWeb's side and can take time; until then the feed stays off, harmlessly.
- **Response shape not live-verified from Claude's sandbox** (no route to api.reliefweb.int, and requests need an approved app name anyway). The fixture follows the documented v2 shape; Step 6's dry run is the live check.
- **"Geopolitical" scope:** ReliefWeb disasters are mostly natural hazards plus complex emergencies and conflicts flagged by OCHA. Armed-conflict event data (e.g. ACLED/GDELT) would be a separate plan.

## Results (filled in by executor)
- Commits: `skynet_intel@1898e0f` (branch `claude/reliefweb-feed`, based on `claude/intel-collector-mvp`)
- Metrics: 45/45 offline tests pass (12 new). Fixture smoke run: off → `reliefweb skipped`, verdict nominal; on → 3 geopolitical events, repeat run 0 inserted.
- Notes (Part A, Claude, 2026-12-03):
  - Live response not checked: Claude's sandbox can't reach api.reliefweb.int, and every request needs an approved app name anyway. Fixture follows the documented v2 shape; Step 6's dry run is the live check.
  - Review prompt for Antigravity: `prompts/antigravity-02-review-reliefweb.md`.
  - Merge order: MVP branch → `main` first (MVP Step 9), then this branch.
