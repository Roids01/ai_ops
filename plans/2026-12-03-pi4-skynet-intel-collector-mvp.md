---
project: pi4-skynet
title: Intelligence Dashboard — First Data Collector MVP (SQLite + Biosurveillance & Economic Feeds)
author: gemini
executor: claude (steps 1-5) / node-local agent (steps 6-9)
status: in-progress   # draft → approved → in-progress → done
created: 2026-12-03
---

## Goal
Build and deploy the first production data-collector pipeline for the planned `skynet` intelligence dashboard in the private repo `Roids01/skynet_intel`: an extensible SQLite backend fed every 6 hours by two zero-key public feeds (biosurveillance alerts + economic time-series), themed around **Cyber Dragon × Momus** to match `skynet`'s Homepage dashboard, running safely on the Pi 4's microSD card without disturbing the 6 existing Docker containers.

## Context
- Hub rules: `AGENTS.md` (§1a, §4, §6, §8), `GEMINI.md`, `STATE.md`.
- Hardware baseline (`pi-setup/pi4-skynet.md`, verified 2026-12-03):
  - **Host:** Raspberry Pi 4, 8 GB RAM (`7.6 GiB` usable, `5.4 GiB` available / `858 MiB` free, `2.0 GiB` swap), Debian 13.8 (trixie, `arm64`), idle temp `30.6 °C`.
  - **Storage:** 117 GB microSD card (`/dev/mmcblk0p2`, `16G` used / `97G` avail, `14%` used). MicroSD endurance is the primary hardware constraint.
  - **Existing stack (6 containers, do not disturb):** Pi-hole (tailnet DNS), Uptime Kuma (`:3001`), Homepage (`:3000`, themed around Momus / Cyber Dragon), Portainer (`:9443`), changedetection (`:5000`), sockpuppetbrowser.
- Target repo: **`Roids01/skynet_intel`** (private, created empty on 2026-12-03, topics: `cyber-dragon`, `momus`, `raspberry-pi`, `sqlite`, `skynet`). Per `AGENTS.md §8`, its `AGENTS.md` links back to `github.com/Roids01/ai_ops/AGENTS.md` and reports status to `ai_ops/STATE.md`.
- Post-MVP roadmap: **Commute (MBTA v3)** is queued as the next collector (on its own faster timer), followed by geopolitical feeds and optional Homepage widget / Telegram bot.

### Architecture & Design Summary

1. **Two complementary MVP feeds (zero API keys, zero headless browser):**
   - **Feed A — Biosurveillance (event stream):** WHO Disease Outbreak News (DON) public JSON API (`https://www.who.int/api/news/diseaseoutbreaknews?$top=20&$orderby=PublicationDate%20desc`). Official structured JSON, clean unique IDs and timestamps. *(Live endpoint shape must be verified early in Step 3 if network allows, or as the first read-only check in Step 6 before deploy.)*
   - **Feed B — Economic (numeric time-series):** FRED public CSV series downloads with a **90-day rolling start date** (`https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES>&cosd=<YYYY-MM-DD>`), plus an optional `--backfill` (`--since YYYY-MM-DD`) flag for a one-time initial load:
     - `DGS10` — 10-Year Treasury Constant Maturity Yield (daily, %)
     - `DFF` — Effective Federal Funds Rate (daily, %)
     - `UNRATE` — U.S. Unemployment Rate (monthly, % — 90-day window guarantees prior-month BLS releases lagged ~35–45 days behind `observed_at` are never missed while avoiding downloading ~16,000 rows back to 1962 on every run)
   - Starting with one event feed and one numeric series feed validates **both** table patterns needed later by geopolitical alerts and MBTA commute collectors, using plain HTTPS (`urllib`/`httpx`) without touching `sockpuppetbrowser`.

2. **Aesthetic & Theme — Cyber Dragon × Momus (zero extra dependencies):**
   - Matches `skynet`'s existing `Homepage` theme: **Cyber Dragon** (chrome/metallic-silver, electric cyan `#00E5FF`, deep obsidian `#0B1020`, warning amber `#FFB300`) paired with **Momus** (Greek god of satire, mockery, and sharp-eyed critique—patron of spotting every hidden flaw in the signal).
   - `README.md`: Cyber Dragon × Momus ASCII/emblem header and concise architecture notes.
   - `skynet-intel status`: Cyber Dragon telemetry table (optional ANSI styling + `--plain` flag for scripts/logs) ending with a one-line **Momus Verdict** that flags any stale feed, missing observation, or error—or reports `"Momus finds no faults — all signals nominal."` when green.
   - `data/latest-summary.json`: includes a compact `"theme": "cyber-dragon-momus"`, `"verdict": "nominal" | "degraded"`, and `"momus_note"` block for future `Homepage` (`:3000`) widget integration.

3. **SQLite schema (`/home/roids01/skynet_intel/data/intel.db`):**
   - `sources(source_id TEXT PRIMARY KEY, domain TEXT NOT NULL, name TEXT NOT NULL, url TEXT NOT NULL, cadence_min INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1)`
   - `events(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, external_id TEXT NOT NULL, domain TEXT NOT NULL, published_at TEXT NOT NULL, fetched_at TEXT NOT NULL, title TEXT NOT NULL, summary TEXT, url TEXT, severity TEXT, payload_json TEXT, UNIQUE(source_id, external_id))`
   - `metrics(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, series_id TEXT NOT NULL, domain TEXT NOT NULL, observed_at TEXT NOT NULL, fetched_at TEXT NOT NULL, value REAL NOT NULL, unit TEXT, UNIQUE(source_id, series_id, observed_at))`
   - `collector_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT NOT NULL, status TEXT NOT NULL, rows_inserted INTEGER NOT NULL, rows_skipped INTEGER NOT NULL, duration_ms INTEGER NOT NULL, error_msg TEXT)`
   - Indexes: `idx_events_domain_pub ON events(domain, published_at DESC)` and `idx_metrics_series_obs ON metrics(series_id, observed_at DESC)`.

4. **Execution model & microSD wear mitigation:**
   - Run via a **`systemd` oneshot service + 6-hour timer** (`OnCalendar=00/6:00:00`, `RandomizedDelaySec=120`) using a local Python `venv` at `/home/roids01/skynet_intel/.venv` (instead of a 7th always-on Docker container). Keeps idle RAM at **0 MiB**, avoids restarting `dockerd` (zero risk to Pi-hole tailnet DNS), and stays easy to containerize later if a web UI/API is added.
   - SQLite connection PRAGMAs on every open:
     - `PRAGMA journal_mode=WAL;`
     - `PRAGMA synchronous=NORMAL;`
     - `PRAGMA busy_timeout=5000;`
     - `PRAGMA temp_store=MEMORY;`
     - `PRAGMA wal_autocheckpoint=1000;` (~4 MB WAL before checkpoint)
   - Single SQLite transaction per source run (`INSERT OR IGNORE`); skip rewriting `latest-summary.json` if `rows_inserted == 0` and no status/verdict change unless the file is missing.
   - Atomic JSON summary (`/home/roids01/skynet_intel/data/latest-summary.json`, `<10 KB`) provides a lock-free snapshot for future Homepage (`:3000`) widget integration.
   - **Uptime Kuma (`:3001`) heartbeat included:** optional `UPTIME_KUMA_PUSH_URL` in gitignored `.env` (never committed); pinged with a 5 s timeout when all enabled sources succeed.

### Resource & MicroSD Wear Model (Math Shown)

- **Assumptions:**
  - Polling cadence: `4 runs/day` (every 6 hours via `OnCalendar=00/6:00:00`).
  - SQLite page size: `4 KiB`; estimated WAL + checkpoint write amplification: `4×` logical payload.
  - Consumer 128 GB microSD conservative endurance: `300 P/E cycles` (`128 GB × 300 ≈ 38.4 TBW`).
- **Write-wear estimate:**
  - Typical 6-hour run inserts `0` new rows (`1` small `collector_runs` row per source ≈ `0.3 KiB` logical → `~16 KiB` with WAL page writes).
  - Worst-case active run (~20 new event/metric rows + 2 run rows ≈ `16 KiB` logical → `4×` amplification ≈ `64 KiB/run`).
  - Conservative upper-bound daily writes: `4 runs/day × 64 KiB/run = 256 KiB/day = 0.25 MiB/day` (`~7.5 MiB/month`, `~91 MiB/year`).
  - Annual fraction of microSD endurance: `0.091 GB / 38,400 GB ≈ 0.00024%/year`.
- **1-year SQLite storage estimate:**
  - Initial 90-day seed load: `~20` WHO events + `~130` FRED rows ≈ `0.05 MiB` (or `~2 MiB` if full historical `--backfill` is run once).
  - Ongoing `events` (WHO DON: ~3–5 alerts/week ≈ `260 rows/year × 1.5 KiB/row`): `~0.39 MiB/year`.
  - Ongoing `metrics` (3 FRED series: ~250 trading days × 2 + 12 monthly ≈ `512 rows/year × 0.12 KiB/row`): `~0.06 MiB/year`.
  - Ongoing `collector_runs` (`2 sources × 4/day × 365 = 2,920 rows/year × 0.15 KiB/row`): `~0.43 MiB/year`.
  - **Total DB size after 1 year:** **< 1.5 MiB** without full backfill (**< 3.5 MiB** with full backfill), out of 97 GB free on `skynet`.
- **RAM & CPU budget:**
  - Peak RSS during a 2–5 second poll: `~35–60 MiB` (`< 1.2%` of `5.4 GiB` available); enforced ceiling via `MemoryMax=256M` and `CPUQuota=50%` in systemd unit.
  - Idle RAM between runs: **0 MiB**.

## Steps

### Part A — Repo, Code & Offline Tests (Executor: Claude)
1. [x] **Initialize private repo `Roids01/skynet_intel`** — files: `AGENTS.md`, `README.md`, `.gitignore`, `.env.example`, `pyproject.toml` — command: Initialize `Roids01/skynet_intel` on branch `claude/intel-collector-mvp`, add `AGENTS.md` referencing `github.com/Roids01/ai_ops/AGENTS.md` and `ai_ops/STATE.md`, add Cyber Dragon × Momus themed `README.md`, and `.env.example` with placeholder `UPTIME_KUMA_PUSH_URL=` and `INTEL_DB_PATH=`.
   - *Acceptance check:* `git status` is clean on branch `claude/intel-collector-mvp`, `.gitignore` excludes `.env`, `.venv/`, `data/*.db*`, and `__pycache__/`, and `AGENTS.md` includes the hub reference required by `AGENTS.md §8`.
2. [x] **Implement SQLite storage & migration layer** — files: `src/skynet_intel/__init__.py`, `src/skynet_intel/db.py`, `src/skynet_intel/models.py` — command: Implement `connect_db(path)` applying WAL/SD-wear PRAGMAs, idempotent `init_schema(conn)`, single-transaction `upsert_events(...)`, `upsert_metrics(...)`, and `record_run(...)`, plus `export_summary(conn)` returning a `<10 KB` Cyber Dragon × Momus summary dict (`theme`, `verdict`, `momus_note`, latest alerts/metrics, last run status).
   - *Acceptance check:* Initializing a fresh DB creates all 4 tables and both indexes; `PRAGMA journal_mode` returns `wal` and `PRAGMA synchronous` returns `1` (`NORMAL`).
3. [x] **Implement Feed A (WHO DON biosurveillance) and Feed B (FRED 90-day rolling CSV) adapters** — files: `src/skynet_intel/collectors/base.py`, `src/skynet_intel/collectors/who_don.py`, `src/skynet_intel/collectors/fred_csv.py` — command: Implement base collector interface and both HTTP adapters using stdlib `urllib.request` (or `httpx`) with explicit `User-Agent`, 15 s socket timeout, max 2 retries with backoff, strict schema validation, and ISO-8601 UTC normalization. For FRED, default to `&cosd=<today - 90 days>` and support `--since YYYY-MM-DD` / `--backfill` for one-time historical loads. If outbound network access is available in this session, test the live WHO DON JSON URL and FRED `&cosd=` URL and capture sanitized fixture samples; otherwise note clearly for Step 6 verification on `skynet`.
   - *Acceptance check:* Both adapters parse offline fixture payloads cleanly, construct `&cosd=` URLs with a 90-day lookback by default, and handle HTTP errors / FRED `"."` missing-observation markers without crashing or leaving partial writes.
4. [x] **Implement CLI runner, Momus status output, and Uptime Kuma push heartbeat** — files: `src/skynet_intel/cli.py`, `deploy/skynet-intel.service`, `deploy/skynet-intel.timer` — command: Support `skynet-intel init-db`, `skynet-intel run [--source who_don|fred_csv] [--dry-run] [--since YYYY-MM-DD | --backfill]`, and `skynet-intel status [--plain]` (Cyber Dragon telemetry formatting + Momus fault-finding verdict line). Write `latest-summary.json` atomically (`os.replace`) only when rows change, verdict changes, or the file is absent; if `UPTIME_KUMA_PUSH_URL` is set and all enabled sources succeed, send a 5 s timeout GET push ping. Include ready-to-install `deploy/skynet-intel.service` and `deploy/skynet-intel.timer` (`OnCalendar=00/6:00:00`, `RandomizedDelaySec=120`, `MemoryMax=256M`, `CPUQuota=50%`).
   - *Acceptance check:* `skynet-intel --help` exits 0; `--dry-run` fetches/parses without modifying SQLite; `skynet-intel status --plain` produces clean non-ANSI output with a Momus verdict line.
5. [x] **Write offline unit tests and push `claude/intel-collector-mvp`** — files: `tests/test_db.py`, `tests/test_who_don.py`, `tests/test_fred_csv.py`, `tests/test_cli.py`, `tests/fixtures/*` — command: `pytest -v`
   - *Acceptance check:* All unit tests pass offline (0 live network calls), explicitly verifying: (a) duplicate suppression (`rows_inserted == 0` on second run with identical fixture), (b) FRED 90-day `cosd` query parameter and `"."` skipping, (c) malformed JSON/HTTP failure logged to `collector_runs` with `status='error'` while the other feed still succeeds and Momus verdict flips to `degraded`, and (d) WAL PRAGMA active.

### Part B — Pi 4 Deployment & Live Verification (Executor: `node`-local agent with Tailscale SSH)
6. [ ] [pi4] **Pre-flight check & live endpoint probe on `skynet`** — files: none (read-only) — command: `ssh roids01@skynet "free -h; df -h /; vcgencmd measure_temp; python3 --version; dpkg -s python3-venv sqlite3 | grep -E 'Package|Status'; sudo docker ps --format 'table {{.Names}}\t{{.Status}}'; curl -fsS -m 15 'https://www.who.int/api/news/diseaseoutbreaknews?\$top=1&\$orderby=PublicationDate%20desc' | head -c 400; echo; curl -fsS -m 15 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10&cosd=2026-09-01' | head -n 5"`
   - *Acceptance check:* Confirm `> 4 GiB` available RAM, `< 20%` disk used, temp `< 45 °C`, Python 3.11+, all 6 Docker containers `Up`/healthy, and live WHO DON JSON + FRED `&cosd=` CSV payloads match the adapter schema (if WHO schema differs, patch `who_don.py` before Step 7).
7. [ ] [pi4] **Deploy `skynet_intel` to `/home/roids01/skynet_intel/` and run live smoke test** — files: `/home/roids01/skynet_intel/` (on `skynet`) — command: Clone `Roids01/skynet_intel` to `/home/roids01/skynet_intel`, create `.venv`, install package (`pip install -e .`), copy `.env.example` to `.env` (and add Alex's Uptime Kuma push URL if created in `:3001`), run `skynet-intel init-db`, run `skynet-intel run` twice back-to-back, and verify with `skynet-intel status` and `sqlite3 data/intel.db "PRAGMA journal_mode;"`.
   - *Acceptance check:* Run 1 inserts `> 0` biosurveillance events and `> 0` economic metrics with `status='ok'`; Run 2 inserts `0` duplicate events and `0` duplicate metrics; `data/latest-summary.json` exists and is `< 10 KB`; peak RSS via `/usr/bin/time -v` is `< 100 MiB` and wall time `< 30 s`; Uptime Kuma push monitor (if configured) turns green.
8. [ ] [pi4] **Install and enable 6-hour `systemd` service + timer on `skynet`** — files: `/etc/systemd/system/skynet-intel.service`, `/etc/systemd/system/skynet-intel.timer` (installed from `deploy/`) — command: Copy/link `deploy/skynet-intel.{service,timer}` into `/etc/systemd/system/`, then `sudo systemctl daemon-reload && sudo systemctl enable --now skynet-intel.timer && sudo systemctl start skynet-intel.service`.
   - *Acceptance check:* `systemctl is-enabled skynet-intel.timer` returns `enabled`, `systemctl is-active skynet-intel.timer` returns `active`, `systemctl list-timers skynet-intel.timer` shows next 6-hour tick, and manual `systemctl start skynet-intel.service` exits `0`.
9. [ ] **Verify stability, log telemetry summary, and close plan** — files: `ai_ops/telemetry/pi4-skynet-intel-mvp.json`, `ai_ops/plans/2026-12-03-pi4-skynet-intel-collector-mvp.md`, `ai_ops/STATE.md` — command: After at least 2 scheduled 6-hour timer ticks (~12 h), inspect `journalctl -u skynet-intel.service -n 50 --no-pager`, `skynet-intel status`, `free -h`, `vcgencmd measure_temp`, and `sudo docker ps`; commit summary metrics (`< 100 KB`) to `ai_ops/telemetry/pi4-skynet-intel-mvp.json`, merge `claude/intel-collector-mvp` in `skynet_intel`, mark plan `done`, and update `STATE.md`.
   - *Acceptance check:* At least 2 unattended 6-hour timer runs succeed (`status='ok'`), DB size `< 2 MB`, all 6 existing Docker containers remain healthy/untouched, and repo-prefixed commit hashes are recorded in `## Results`.

## Acceptance checks
- [ ] Offline unit test suite (`pytest`) passes 100% including duplicate suppression, FRED 90-day `cosd` window, malformed-feed isolation, Momus status verdict, and SQLite WAL verification.
- [ ] Live WHO DON JSON and FRED `&cosd=` CSV endpoints verified against `skynet` before timer activation.
- [ ] Live SQLite database at `/home/roids01/skynet_intel/data/intel.db` runs in `wal` mode with populated `events` (`biosurveillance`) and `metrics` (`economic`) rows and idempotent repeat runs (`0` duplicates).
- [ ] `skynet-intel.timer` is enabled and active on `skynet` (6-hour cadence), with ≥2 consecutive unattended successful runs in `collector_runs` and Uptime Kuma push monitor receiving heartbeats (if configured in `.env`).
- [ ] Single-run peak RSS `< 100 MiB`, wall time `< 30 s`, Pi temp `< 45 °C`, and all 6 existing Docker containers (including Pi-hole tailnet DNS) experience zero restarts or health regressions.
- [ ] Zero secrets, tokens, `.env` files, or tailnet IPs committed to either `skynet_intel` or `ai_ops`.

## Risks / open questions
- **Tailscale SSH reachability for Steps 6–9:** Neither cloud Claude nor cloud Antigravity (`devbox`) has Tailscale access to `skynet`. Steps 6–9 must be executed from a local session on `node` (local Antigravity IDE or local Claude Code CLI).
- **Live WHO DON endpoint drift:** WHO's OData JSON API (`who.int/api/news/diseaseoutbreaknews`) has not yet been live-probed; Step 3 (if network allows) and Step 6 explicitly verify its live payload before deploying the timer.
- **Uptime Kuma Push Monitor setup:** Alex will create one "Push" monitor in Uptime Kuma (`:3001`, heartbeat interval `22800 s` / ~6 h 20 m to account for `RandomizedDelaySec=120`) and paste its URL into `/home/roids01/skynet_intel/.env` on `skynet` during Step 7.
- **Pi-hole DNS dependency:** Outbound HTTPS fetches on `skynet` resolve through the Pi's DNS config; transient DNS or internet blips must fail gracefully and retry cleanly on the next 6-hour tick without corrupting SQLite.

## Results (filled in by executor)
- Commits: `skynet_intel@508fa7b` (branch `claude/intel-collector-mvp`, Part A)
- Metrics: 33/33 offline tests pass (network blocked in tests); local smoke run with fixtures → 2 events + 8 metrics, repeat run 0 inserted, summary 1.7 KB.
- Notes (Part A, Claude, 2026-12-03):
  - WHO DON field names (`value[]`, `DonId`, `Id`, `UrlName`, `Title`/`OverrideTitle`, `PublicationDate`, `Summary`) verified against the live API via web fetch. Claude's shell couldn't reach who.int or FRED (sandbox proxy), so Step 6 must still run the live `curl` probes, including FRED's `&cosd=` CSV.
  - `skynet_intel` has no `main` yet; the only branch is `claude/intel-collector-mvp`. In Step 7 clone with `git clone -b claude/intel-collector-mvp https://github.com/Roids01/skynet_intel /home/roids01/skynet_intel`. Step 9 creates `main` from it once the Pi checks pass.
  - The repo is private: Step 7 needs the node-local agent's git credentials on skynet (e.g. `gh auth login` or a deploy key). Don't commit tokens.
  - `skynet-intel status` exits 0 when nominal and 2 when degraded; `run` exits 1 if any feed errored.
  - `latest-summary.json` is written 0644 so a Homepage container can read it later.
