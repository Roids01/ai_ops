---
project: pi4-skynet
title: Audit — ReliefWeb Geopolitical Feed (branch claude/reliefweb-feed)
author: gemini
executor: none
status: draft
created: 2026-12-05
---

## Goal
Read-only code, API-v2 compliance, fixture, and Raspberry Pi 4 (`skynet`) operational audit of Claude's ReliefWeb geopolitical feed implementation on `skynet_intel` branch `claude/reliefweb-feed` (`skynet_intel@1898e0f`, building on `claude/intel-collector-mvp@508fa7b`), per `prompts/antigravity-02-review-reliefweb.md`.

## Context
- Plan reviewed: `plans/2026-12-03-pi4-skynet-reliefweb-geopolitical-feed.md` (status left unchanged at `in-progress`).
- Branch diff reviewed: `claude/intel-collector-mvp..claude/reliefweb-feed` in `Roids01/skynet_intel` (11 files, +307 / −16 lines), plus surrounding `http.py`, `summary.py`, `who_don.py`, and `deploy/skynet-intel.service`.
- Offline test run (`pip install -e '.[dev]' && pytest -q` in an isolated venv): **45 passed in 0.86s** (12 new tests in `tests/test_reliefweb.py`; 0 network calls).
- Overall assessment: clean, idiomatic stdlib-only implementation with strong test coverage of the off-by-default path and Momus fault isolation. No blockers to merging after the MVP branch, though **F1–F5** should be fixed before (or alongside) Step 6 live bring-up on `skynet`.

## Checklist Verdict

### 1. ReliefWeb API v2 request compliance (`https://apidoc.reliefweb.int/`)
- **Endpoint & auth:** `GET https://api.reliefweb.int/v2/disasters` with required `appname=` query parameter matches v2 docs (pre-approved `appname` enforced since 1 Nov 2025; v1 retired end of Q1 2026).
- **Pagination, sort, profile & preset:** `limit=20` (valid, 0–1000), `profile=minimal` (list default; returns `name` only so `fields[include][]` adds just the requested fields without heavy HTML descriptions), default `preset=minimal` (filters `status` to `alert|current|past`, excluding `archive`/`alert-archive`), `sort[]=date.created:desc` (matches ReliefWeb's own `latest` preset for disasters).
- **Quota:** 4 calls/day (6-hour timer) vs. ReliefWeb's 1,000 calls/day limit; 403/400 errors are not retried by `http_get()`.
- **Caveat:** See **F7** (`safe='[]:'` leaks onto `appname` and sends unencoded square brackets in query keys). Live response still unverified until Step 6 with an approved `appname`.

### 2. Fixture accuracy (`tests/fixtures/reliefweb_disasters.json`)
- **Matches v2 `/disasters` shape:** Envelope (`time`, `href`, `totalCount`, `count`, `data[]`), item keys (`id` as string, `score`, `href`, `fields`), and field names/types (`name`, `status`, `glide`, `date.created`, `date.event`, `type[].name`, `country[].{name,iso3}`, `primary_country.{name,iso3}`, lowercase `iso3` normalized to uppercase by `_iso3()`, `url_alias`) all match the documented ReliefWeb OpenAPI/v2 schema.
- **Mismatch:** `fields.url` in the fixture uses `https://reliefweb.int/node/<id>`, which is the Drupal node URL pattern (used for reports/jobs/trainings), not disasters (**F1**).

### 3. "Off until `RELIEFWEB_APPNAME` is set" safety
- **Safe in normal operation:** When `RELIEFWEB_APPNAME` is unset or whitespace-only, `ReliefWebCollector.is_configured()` returns `False`, `cmd_run` skips it with zero network calls and prints `reliefweb  skipped  — set RELIEFWEB_APPNAME in .env ...`, `sources.enabled` is written as `0`, no `collector_runs` row is written, `judge()` skips `enabled=0` rows so Momus stays `nominal`, `status --plain` prints `off`, and `run --source reliefweb` exits `1` with a clear stderr message.
- **Edge cases:** See **F2** (stale `latest-summary.json` when turning ReliefWeb off after a nominal run) and **F5** (running `--source who_don` after setting `RELIEFWEB_APPNAME` prematurely enables `reliefweb` and triggers a Momus `degraded` verdict).

### 4. Raspberry Pi 4 (`skynet`) surprises (microSD, runtime, secrets)
- **Secrets:** `.env` is gitignored, `.env.example` has an empty `RELIEFWEB_APPNAME=`, `appname` is not committed anywhere, and `urllib.error.HTTPError.__str__` (`HTTP Error 403: Forbidden`) does not echo the query string into `collector_runs.error_msg` or `latest-summary.json`. (Keep this guarantee when implementing **F4**.)
- **Runtime & storage:** Single JSON request of 20 minimal records every 6 hours (~5–15 new disasters/week, well under 1 MB/year); 15s timeout, no retries on 4xx.
- **Surprises to watch:** **F4** (discarded JSON error body makes 400/403 debugging blind on bring-up), **F6** (unconditional `sources` upsert writes to SQLite on every run even when unchanged), and `load_dotenv(Path.cwd() / ".env")` only reads `.env` from `cwd` (systemd sets `WorkingDirectory=/home/roids01/skynet_intel` and `EnvironmentFile=`, so scheduled runs work, but manual `skynet-intel run` from `~` will silently treat ReliefWeb as off).

---

## Findings (ranked by severity)

### High

#### F1 — Disaster URL fallback and fixture use `/node/<id>` instead of `/taxonomy/term/<id>`
- **Files:** `src/skynet_intel/collectors/reliefweb.py:118`, `tests/fixtures/reliefweb_disasters.json:13,22`, `tests/test_reliefweb.py:37`
- **What's wrong:** On ReliefWeb (Drupal), reports, jobs, and trainings are content nodes (`/node/<id>`), whereas **disasters are taxonomy terms** whose canonical `fields.url` is `https://reliefweb.int/taxonomy/term/<id>` (and `fields.url_alias` is `https://reliefweb.int/disaster/<slug>`). If a record omits both `url_alias` and `url` (like fixture record `52080`), line 118 falls back to `https://reliefweb.int/node/{ext_id}`, which resolves in a completely different Drupal ID namespace (wrong report or 404). The fixture also mocks `fields.url` as `/node/52123` and `/node/52101`.
- **Concrete fix:**
  - Change `reliefweb.py:118` fallback to `f"https://reliefweb.int/taxonomy/term/{ext_id}"`.
  - Update `tests/fixtures/reliefweb_disasters.json` lines 13 & 22 and `tests/test_reliefweb.py:37` to `https://reliefweb.int/taxonomy/term/52123` / `52101`, and assert `minimal.url == "https://reliefweb.int/taxonomy/term/52080"`.
- **Acceptance check:** `pytest -q tests/test_reliefweb.py` passes and Step 6 live dry-run confirms `fields.url` format.

---

### Medium

#### F2 — `latest-summary.json` fingerprint ignores `sources[].enabled`, leaving stale state on toggle
- **Files:** `src/skynet_intel/summary.py:97-104`
- **What's wrong:** `build_summary()` computes `fingerprint` from `stable = {verdict, faults, latest_events, latest_metrics, counts.{events,metrics}}` and omits whether each source is enabled. If ReliefWeb is enabled, runs cleanly, and is later disabled (removing `RELIEFWEB_APPNAME`) on a cycle where WHO DON and FRED have 0 new rows, `verdict`, `faults`, `latest_events`, `latest_metrics`, and row counts are unchanged — so `write_summary_if_changed()` returns `False` and `latest-summary.json` continues reporting `"source_id": "reliefweb", "enabled": true`.
- **Concrete fix:** Add `"enabled_sources": [s["source_id"] for s in sources if s["enabled"]]` to `stable` in `summary.py:97-103`. (Keep `last_run_at`/`last_ok_at` out of `stable` so unchanged runs still skip disk writes.)
- **Acceptance check:** Add a test in `tests/test_reliefweb.py` that enables ReliefWeb, runs cleanly, unsets `RELIEFWEB_APPNAME`, runs again with unchanged fixtures, and asserts `latest-summary.json` updates to `enabled: false` for `reliefweb`.

#### F3 — `parse()` turns JSON `null` `name` or `id` into the literal string `"None"`
- **Files:** `src/skynet_intel/collectors/reliefweb.py:88-92`
- **What's wrong:**
  ```python
  ext_id = str(item.get("id") or f["id"])
  title = str(f["name"]).strip()
  ```
  If `f["name"]` is JSON `null` (Python `None`), `str(None).strip()` produces `"None"`, which passes `if not title:` and inserts an event titled `"None"`. Similarly, if `item["id"]` is missing/null and `f["id"]` is `None`, `ext_id` becomes `"None"`. (`who_don.py:66` avoids this by checking truthiness before calling `str()`.)
- **Concrete fix:**
  ```python
  raw_id = item.get("id") or f.get("id")
  raw_name = f.get("name")
  if not raw_id or not isinstance(raw_name, str) or not raw_name.strip():
      raise ValueError("missing id or name")
  ext_id = str(raw_id)
  title = raw_name.strip()
  ```
- **Acceptance check:** Add a test case in `tests/test_reliefweb.py` with `{"id": "52099", "fields": {"name": null, "date": {"created": "2026-11-01T00:00:00Z"}}}` and assert it is counted in `result.rejected` rather than stored.

#### F4 — `http_get()` drops the HTTP error body on 400/403, hiding ReliefWeb's rejection reason
- **Files:** `src/skynet_intel/http.py:38-46`
- **What's wrong:** ReliefWeb API v2 returns a JSON error object explaining why a 400 (invalid parameter/field name) or 403 (unapproved `appname`) was returned. `http_get()` catches `urllib.error.HTTPError` and raises `FetchError(f"GET failed after ...: {last}")`, which only prints `HTTP Error 403: Forbidden` and throws away the response body. This makes live bring-up (Step 6) needlessly opaque if ReliefWeb rejects a parameter or app name.
- **Concrete fix:** When `isinstance(last, urllib.error.HTTPError)`, read up to 240 bytes from `last.read()` (inside `try/except`), collapse whitespace, strip any `appname=<token>` substring if ever echoed back, and append `: <snippet>` to the `FetchError` message.
- **Acceptance check:** Unit test in `tests/test_http.py` simulating an `HTTPError(403)` with a JSON body verifies the snippet is surfaced in `FetchError` without retrying and without leaking `appname`.

#### F5 — Targeted `run --source <other>` enables `reliefweb` in DB without running it, triggering a Momus fault
- **Files:** `src/skynet_intel/cli.py:103-114, 125-136`
- **What's wrong:** `cmd_run()` registers *all* collectors (`register_sources(conn, [c.source_row() for c in build_collectors()])`) even when `--source who_don` or `--source fred_csv` is passed. If Alex puts `RELIEFWEB_APPNAME` into `.env` and runs `skynet-intel run --source who_don` before running `reliefweb`, `reliefweb` is flipped to `enabled=1` with zero `collector_runs` rows. `build_summary()` immediately sets `verdict: "degraded"` (`"reliefweb has never run"`), while `all_ok` is still `True` (it only inspects `results` of the single source) and still pings Uptime Kuma as `OK`.
- **Concrete fix:** When `args.source` is provided, only upsert `sources` for `all_cols` (the selected source) rather than all registered collectors, and skip the Uptime Kuma heartbeat on single-source manual runs (`if url and all_ok and not args.source:`).
- **Acceptance check:** Test in `tests/test_reliefweb.py` sets `RELIEFWEB_APPNAME`, runs `main(["run", "--source", "who_don"])`, and verifies existing `reliefweb` row stays untouched and Uptime Kuma isn't falsely pinged for a partial run.

---

### Low

#### F6 — `register_sources()` performs an unconditional SQLite write on every 6-hour run
- **Files:** `src/skynet_intel/db.py:92-99`
- **What's wrong:** `ON CONFLICT(source_id) DO UPDATE SET ...` lacks a `WHERE` clause, so SQLite executes a write transaction updating all 3 rows in `sources` on every `skynet-intel run` even when metadata and `enabled` are identical.
- **Concrete fix:** Append `WHERE domain IS NOT excluded.domain OR name IS NOT excluded.name OR url IS NOT excluded.url OR cadence_min IS NOT excluded.cadence_min OR enabled IS NOT excluded.enabled` to the `ON CONFLICT` clause (supported since SQLite 3.24; Debian/Pi OS ships ≥3.40).
- **Acceptance check:** `conn.total_changes` increases by `0` on a repeat `register_sources()` call with identical rows.

#### F7 — `urlencode(..., safe='[]:')` weakens `appname` encoding and sends raw brackets
- **Files:** `src/skynet_intel/collectors/reliefweb.py:35`
- **What's wrong:** `urlencode(params, quote_via=quote, safe='[]:')` applies `safe='[]:'` to parameter values as well as keys (so `[`, `]`, or `:` inside `appname` would not be percent-encoded) and emits raw `[` and `]` in the query string, which are gen-delims outside RFC 3986 §3.4's unreserved set and can trigger `400` from strict proxies. ReliefWeb's PHP/Drupal parser decodes `%5B`/`%5D` identically to raw brackets.
- **Concrete fix:** Either use standard `urlencode(params, quote_via=quote)` (encoding brackets cleanly and encoding `appname` with `safe=''`) or encode `appname` separately with `quote(appname, safe='')`. Verify both against the live endpoint during Step 6 dry-run.
- **Acceptance check:** `disasters_url("app:name[1]")` percent-encodes `:` and brackets in the `appname` value.

#### F8 — Minor code hygiene & consistency
- **Files:** `src/skynet_intel/collectors/reliefweb.py:21,107-110`, `deploy/skynet-intel.service:2`
- **What's wrong:**
  1. `reliefweb.py:21` imports private helper `_clean` and `to_utc_iso` from `.who_don` (cross-collector coupling to a private symbol).
  2. `reliefweb.py:107-110` stores `event_date` raw (`+00:00`) in `payload_json` while normalizing `published_at` to UTC `Z`.
  3. `deploy/skynet-intel.service:2` `Description=` still mentions only `WHO DON + FRED` (acceptable to defer until Step 6 or leave untouched per plan).
- **Concrete fix:** Move `clean_text` and `to_utc_iso` into `collectors/base.py` (or a small `util.py`), normalize `event_date` via `to_utc_iso` when parseable, and optionally generalize the service description during a future `[pi4]` unit refresh.
- **Acceptance check:** `pytest -q` passes with no private cross-collector imports.

---

## Steps (recommended fixes for Claude on `claude/reliefweb-feed`, optional before Step 6)
1. [ ] Fix **F1** (`/taxonomy/term/{ext_id}` fallback + fixture) and **F3** (`null` `name`/`id` guard) in `reliefweb.py`, `tests/fixtures/reliefweb_disasters.json`, and `tests/test_reliefweb.py`.
2. [ ] Fix **F2** (include enabled sources in `summary.py` fingerprint), **F4** (surface sanitized `HTTPError` body in `http.py`), **F5** (scoped `register_sources` + Kuma guard on `--source` in `cli.py`), and **F6** (`WHERE` guard on `register_sources` in `db.py`).
3. [ ] Apply **F7** (`appname` encoding) and **F8** (move `clean_text`/`to_utc_iso` out of `who_don.py`).
4. [ ] Re-run `pip install -e '.[dev]' && pytest -q` (expect ≥49 passing offline tests).

## Acceptance checks
- [ ] All offline tests pass with zero network access.
- [ ] Live Step 6 `--source reliefweb --dry-run` confirms `fields.url` / `fields.url_alias` / `fields.date.created` match the updated fixture and parser.

## Risks / open questions
- ReliefWeb API v2 live response shape remains unverified until Alex receives an approved `appname` and runs Step 6 (`skynet-intel run --source reliefweb --dry-run`). Fixing **F4** first ensures any live 400/403 diagnostic message is immediately visible.

## Results (filled in by executor)
- Commits: _(read-only audit; `executor: none`)_
- Metrics: 45/45 offline tests pass on `skynet_intel@1898e0f` (`0.86s`).
- Notes: Audit completed by Antigravity (Gemini) on 2026-12-05. Plan `plans/2026-12-03-pi4-skynet-reliefweb-geopolitical-feed.md` status left unchanged.
