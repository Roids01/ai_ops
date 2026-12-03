---
project: pi4-skynet
title: Intelligence Dashboard — First Data Collector MVP (SQLite + Biosurveillance & Economic Feeds)
author: gemini
executor: claude
status: draft   # draft → approved → in-progress → done
created: 2026-12-03
---

## Goal
Build and deploy the first production data-collector pipeline for the planned `skynet` intelligence dashboard: an extensible SQLite backend fed hourly by two zero-key public feeds (biosurveillance alerts + economic time-series), running safely on the Pi 4's microSD card with minimal RAM and flash wear and without disturbing the 6 existing Docker containers.

## Context
- Hub rules: `AGENTS.md` (§1a, §4, §6, §8), `GEMINI.md`, `STATE.md`.
- Hardware baseline (`pi-setup/pi4-skynet.md`, verified 2026-12-03):
  - **Host:** Raspberry Pi 4, 8 GB RAM (`7.6 GiB` usable, `5.4 GiB` available / `858 MiB` free, `2.0 GiB` swap), Debian 13.8 (trixie, `arm64`), idle temp `30.6 °C`.
  - **Storage:** 117 GB microSD card (`/dev/mmcblk0p2`, `16G` used / `97G` avail, `14%` used). MicroSD endurance is the primary hardware constraint.
  - **Existing stack (6 containers, do not disturb):** Pi-hole (tailnet DNS), Uptime Kuma (`:3001`), Homepage (`:3000`), Portainer (`:9443`), changedetection (`:5000`), sockpuppetbrowser.
- Planned intelligence dashboard scope (`pi-setup/pi4-skynet.md`): Telegram bot (on hold), SQLite backend, data collectors for **commute**, **geopolitical**, **biosurveillance**, and **economic** feeds.
- No intelligence dashboard repository exists yet (`Roids01` repos checked on 2026-12-03: `ai_ops`, `corridor-pulse`, `EmperorFall`, `clinical-judgment-shifts`). Per `AGENTS.md §8`, the collector codebase should live in its own repo (`Roids01/skynet-intel`) linked back to `ai_ops`.

### Architecture & Design Summary

1. **Two complementary MVP feeds (zero API keys, zero headless browser):**
   - **Feed A — Biosurveillance (event stream):** WHO Disease Outbreak News (DON) public JSON API (`https://www.who.int/api/news/diseaseoutbreaknews?$top=20&$orderby=PublicationDate%20desc`). Official structured JSON, clean unique IDs and timestamps.
   - **Feed B — Economic (numeric time-series):** FRED public CSV series downloads (`https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES>`) for three macro indicators:
     - `DGS10` — 10-Year Treasury Constant Maturity Yield (daily, %)
     - `DFF` — Effective Federal Funds Rate (daily, %)
     - `UNRATE` — U.S. Unemployment Rate (monthly, %)
   - Starting with one event feed and one numeric series feed validates **both** table patterns needed later by geopolitical alerts and commute travel-time collectors, using plain HTTPS (`urllib`/`httpx`) without touching `sockpuppetbrowser`.

2. **SQLite schema (`/home/roids01/skynet-intel/data/intel.db`):**
   - `sources(source_id TEXT PRIMARY KEY, domain TEXT NOT NULL, name TEXT NOT NULL, url TEXT NOT NULL, cadence_min INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1)`
   - `events(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, external_id TEXT NOT NULL, domain TEXT NOT NULL, published_at TEXT NOT NULL, fetched_at TEXT NOT NULL, title TEXT NOT NULL, summary TEXT, url TEXT, severity TEXT, payload_json TEXT, UNIQUE(source_id, external_id))`
   - `metrics(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, series_id TEXT NOT NULL, domain TEXT NOT NULL, observed_at TEXT NOT NULL, fetched_at TEXT NOT NULL, value REAL NOT NULL, unit TEXT, UNIQUE(source_id, series_id, observed_at))`
   - `collector_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT NOT NULL, status TEXT NOT NULL, rows_inserted INTEGER NOT NULL, rows_skipped INTEGER NOT NULL, duration_ms INTEGER NOT NULL, error_msg TEXT)`
   - Indexes: `idx_events_domain_pub ON events(domain, published_at DESC)` and `idx_metrics_series_obs ON metrics(series_id, observed_at DESC)`.

3. **Execution model & microSD wear mitigation:**
   - Run via a **`systemd` oneshot service + hourly timer** using a local Python `venv` at `/home/roids01/skynet-intel/.venv` (instead of a 7th always-on Docker container). This keeps idle RAM at **0 MiB**, avoids restarting `dockerd` (zero risk to Pi-hole tailnet DNS), and keeps containerization easy later once a web UI/API is added.
   - SQLite connection PRAGMAs on every open:
     - `PRAGMA journal_mode=WAL;`
     - `PRAGMA synchronous=NORMAL;`
     - `PRAGMA busy_timeout=5000;`
     - `PRAGMA temp_store=MEMORY;`
     - `PRAGMA wal_autocheckpoint=1000;` (~4 MB WAL before checkpoint)
   - Single SQLite transaction per source run (`INSERT OR IGNORE`); skip rewriting `latest-summary.json` if `rows_inserted == 0` unless missing.
   - Atomic JSON summary (`/home/roids01/skynet-intel/data/latest-summary.json`, <10 KB) provides a lock-free snapshot for future Homepage (`:3000`) widget integration.
   - Optional Uptime Kuma (`:3001`) push-monitor ping via `UPTIME_KUMA_PUSH_URL` in gitignored `.env` (never committed).

### Resource & MicroSD Wear Model (Math Shown)

- **Assumptions:**
  - Polling cadence: `24 runs/day` (hourly via `systemd` timer, `OnCalendar=hourly`, `RandomizedDelaySec=120`).
  - SQLite page size: `4 KiB`; estimated WAL + checkpoint write amplification: `4×` logical payload.
  - Consumer 128 GB microSD conservative endurance: `300 P/E cycles` (`128 GB × 300 ≈ 38.4 TBW`).
- **Write-wear estimate:**
  - Typical hourly run inserts `0` new rows for both feeds (`1` small `collector_runs` row per source ≈ `0.3 KiB` logical → `~16 KiB` with WAL page writes).
  - Worst-case active run (~20 new event/metric rows + 2 run rows ≈ `16 KiB` logical → `4×` amplification ≈ `64 KiB/run`).
  - Conservative upper-bound daily writes: `24 runs/day × 64 KiB/run = 1,536 KiB/day ≈ 1.50 MiB/day` (`~45 MiB/month`, `~548 MiB/year`).
  - Annual fraction of microSD endurance: `0.55 GB / 38,400 GB ≈ 0.0014%/year`.
- **1-year SQLite storage estimate:**
  - `events` (WHO DON: ~3–5 alerts/week ≈ `260 rows/year × 1.5 KiB/row`): `~0.39 MiB/year`.
  - `metrics` (3 FRED series: ~250 trading days × 2 + 12 monthly ≈ `512 rows/year × 0.12 KiB/row`): `~0.06 MiB/year`.
  - `collector_runs` (`2 sources × 24/day × 365 = 17,520 rows/year × 0.15 KiB/row`): `~2.57 MiB/year` (optional >90-day retention pruning keeps this `< 0.7 MiB`).
  - **Total DB size after 1 year:** **< 5 MiB** (`< 0.006%` of the 97 GB free on `skynet`).
- **RAM & CPU budget:**
  - Peak RSS during a 2–5 second poll: `~35–60 MiB` (`< 1.2%` of `5.4 GiB` available); enforced ceiling via `MemoryMax=256M` and `CPUQuota=50%` in systemd unit.
  - Idle RAM between runs: **0 MiB**.

## Steps
1. [ ] **Create and initialize project repo `Roids01/skynet-intel`** — files: `AGENTS.md`, `README.md`, `.gitignore`, `.env.example`, `pyproject.toml` — command: Create repo `Roids01/skynet-intel`, branch `claude/intel-collector-mvp`, add `AGENTS.md` referencing `github.com/Roids01/ai_ops/AGENTS.md` and `ai_ops/STATE.md`, and `.env.example` with placeholder `UPTIME_KUMA_PUSH_URL=` and `INTEL_DB_PATH=`.
   - *Acceptance check:* `git status` is clean on branch `claude/intel-collector-mvp`, `.gitignore` excludes `.env`, `.venv/`, `data/*.db*`, and `__pycache__/`, and `AGENTS.md` includes the hub reference required by `AGENTS.md §8`.
2. [ ] **Implement SQLite storage & migration layer** — files: `src/skynet_intel/__init__.py`, `src/skynet_intel/db.py`, `src/skynet_intel/models.py` — command: Implement `connect_db(path)` applying WAL/SD-wear PRAGMAs, idempotent `init_schema(conn)`, single-transaction `upsert_events(...)`, `upsert_metrics(...)`, and `record_run(...)`, plus `export_summary(conn)` returning a dict (<10 KB JSON).
   - *Acceptance check:* Initializing a fresh DB creates all 4 tables and both indexes; `PRAGMA journal_mode` returns `wal` and `PRAGMA synchronous` returns `1` (`NORMAL`).
3. [ ] **Implement Feed A (WHO DON biosurveillance) and Feed B (FRED economic CSV) adapters** — files: `src/skynet_intel/collectors/base.py`, `src/skynet_intel/collectors/who_don.py`, `src/skynet_intel/collectors/fred_csv.py` — command: Implement base collector interface and both HTTP adapters using stdlib `urllib.request` (or `httpx`) with explicit `User-Agent`, 15 s socket timeout, max 2 retries with backoff, strict schema validation, and ISO-8601 UTC timestamp normalization.
   - *Acceptance check:* Both adapters parse saved offline fixture payloads cleanly and handle HTTP errors / empty values (e.g., FRED `"."` missing-observation markers) without crashing or leaving partial writes.
4. [ ] **Implement CLI runner and optional Uptime Kuma push heartbeat** — files: `src/skynet_intel/cli.py` — command: Support `skynet-intel init-db`, `skynet-intel run [--source who_don|fred_csv] [--dry-run]`, and `skynet-intel status` (prints table counts + last run status). Write `latest-summary.json` atomically (`os.replace` from temp file in same dir) only when new rows are inserted or the file is absent; if `UPTIME_KUMA_PUSH_URL` is set and all enabled sources succeed, send a 5 s timeout GET push ping.
   - *Acceptance check:* `skynet-intel --help` exits 0; `--dry-run` fetches/parses without modifying SQLite.
5. [ ] **Write offline unit tests and run verification** — files: `tests/test_db.py`, `tests/test_who_don.py`, `tests/test_fred_csv.py`, `tests/fixtures/*` — command: `pytest -v`
   - *Acceptance check:* All unit tests pass offline (0 live network calls), explicitly verifying: (a) duplicate suppression (`rows_inserted == 0` on second run with identical fixture), (b) FRED `"."` skipping, (c) malformed JSON/HTTP failure logged to `collector_runs` with `status='error'` while the other feed still succeeds, and (d) WAL PRAGMA active.
6. [ ] [pi4] **Pre-flight check on `skynet`** — files: none (read-only) — command: `ssh roids01@skynet "free -h; df -h /; vcgencmd measure_temp; python3 --version; dpkg -s python3-venv sqlite3 | grep -E 'Package|Status'; sudo docker ps --format 'table {{.Names}}\t{{.Status}}'"`
   - *Acceptance check:* Confirm `> 4 GiB` available RAM, `< 20%` disk used, temp `< 45 °C`, Python 3.11+, and all 6 Docker containers `Up`/healthy. Note whether `python3-venv` or `sqlite3` CLI needs installing via `apt-get`.
7. [ ] [pi4] **Deploy `skynet-intel` to `/home/roids01/skynet-intel/` and run live smoke test** — files: `/home/roids01/skynet-intel/` (on `skynet`) — command: Clone repo to `/home/roids01/skynet-intel`, create `.venv`, install package (`pip install -e .`), copy `.env.example` to `.env`, run `skynet-intel init-db`, run `skynet-intel run` twice back-to-back, and verify with `skynet-intel status` and `sqlite3 data/intel.db "PRAGMA journal_mode;"`.
   - *Acceptance check:* Run 1 inserts `> 0` biosurveillance events and `> 0` economic metrics with `status='ok'`; Run 2 inserts `0` duplicate events and `0` duplicate metrics; `data/latest-summary.json` exists and is `< 10 KB`; peak RSS measured via `/usr/bin/time -v` is `< 100 MiB` and wall time `< 30 s`.
8. [ ] [pi4] **Install and enable hourly `systemd` service + timer on `skynet`** — files: `deploy/skynet-intel.service`, `deploy/skynet-intel.timer` (versioned in `skynet-intel` repo, symlinked/copied to `/etc/systemd/system/`) — command: Install `skynet-intel.service` (`Type=oneshot`, `User=roids01`, `MemoryMax=256M`, `CPUQuota=50%`, `EnvironmentFile=-/home/roids01/skynet-intel/.env`) and `skynet-intel.timer` (`OnCalendar=hourly`, `RandomizedDelaySec=120`, `Persistent=true`), then `sudo systemctl daemon-reload && sudo systemctl enable --now skynet-intel.timer`.
   - *Acceptance check:* `systemctl is-enabled skynet-intel.timer` returns `enabled`, `systemctl is-active skynet-intel.timer` returns `active`, `systemctl list-timers skynet-intel.timer` shows next trigger within ~1 hour, and `sudo systemctl start skynet-intel.service` completes with exit code `0`.
9. [ ] **Verify stability, log telemetry summary, and close plan** — files: `ai_ops/telemetry/pi4-skynet-intel-mvp.json`, `ai_ops/plans/2026-12-03-pi4-skynet-intel-collector-mvp.md`, `ai_ops/STATE.md` — command: After at least 2 scheduled timer ticks, inspect `journalctl -u skynet-intel.service -n 50 --no-pager`, `skynet-intel status`, `free -h`, `vcgencmd measure_temp`, and `sudo docker ps`; commit summary metrics (`< 100 KB`) to `ai_ops/telemetry/pi4-skynet-intel-mvp.json`, merge `claude/intel-collector-mvp` in `skynet-intel`, mark plan `done`, and update `STATE.md`.
   - *Acceptance check:* At least 2 unattended timer runs succeed (`status='ok'`), DB size `< 2 MB`, all 6 existing Docker containers remain healthy/untouched, and repo-prefixed commit hashes are recorded in `## Results`.

## Acceptance checks
- [ ] Offline unit test suite (`pytest`) passes 100% including duplicate suppression, malformed-feed isolation, and SQLite WAL verification.
- [ ] Live SQLite database at `/home/roids01/skynet-intel/data/intel.db` runs in `wal` mode with populated `events` (`biosurveillance`) and `metrics` (`economic`) rows and idempotent repeat runs (`0` duplicates).
- [ ] `skynet-intel.timer` is enabled and active on `skynet`, with ≥2 consecutive unattended successful runs in `collector_runs`.
- [ ] Single-run peak RSS `< 100 MiB`, wall time `< 30 s`, Pi temp `< 45 °C`, and all 6 existing Docker containers (including Pi-hole tailnet DNS) experience zero restarts or health regressions.
- [ ] Zero secrets, tokens, `.env` files, or tailnet IPs committed to either `skynet-intel` or `ai_ops`.

## Risks / open questions
- **Repo name & visibility (Open Question for Alex):** Confirm new repo `Roids01/skynet-intel` (and whether public or private) per `AGENTS.md §8`, or specify a different name.
- **Runtime choice — `systemd` timer vs. Docker container (Open Question for Alex):** This plan uses a `systemd` timer + Python `venv` to keep idle RAM at `0 MiB` and avoid touching Docker/Pi-hole. Confirm you prefer `systemd` for the collector MVP, or tell us if you want it as a 7th Docker container visible in Portainer instead.
- **First two feeds (Open Question for Alex):** Confirm **WHO Disease Outbreak News** (biosurveillance) + **FRED public CSV (`DGS10`, `DFF`, `UNRATE`)** (economic) on an hourly cadence, or specify if you want to swap in a commute feed (e.g., MBTA v3 API) or geopolitical feed (e.g., ReliefWeb / GDELT) for MVP.
- **Uptime Kuma push monitor (Open Question for Alex):** Should Step 7 wire up a live Uptime Kuma push monitor URL (in `.env` on `skynet`) immediately, or defer alerting until after the first week of collection?
- **Upstream endpoint drift:** WHO's OData JSON endpoint or FRED's direct CSV URL could change shape or throttle. Mitigated by strict per-source error isolation (one broken feed does not block the other), timeout/retry caps, and Uptime Kuma push-monitor alerting.
- **Pi-hole DNS dependency:** Outbound HTTPS fetches on `skynet` resolve through the Pi's DNS config; transient DNS or internet blips must fail gracefully and retry cleanly on the next hourly tick without corrupting SQLite.
- **Executor assignment:** Listed as `executor: claude` per `AGENTS.md §1` lead roles (Pi execution & testing from `node`). Let us know if you'd rather assign `executor: gemini`.

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
