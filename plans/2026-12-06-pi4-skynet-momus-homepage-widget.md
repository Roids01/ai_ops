---
project: pi4-skynet
title: Momus // Intel Watch Homepage widget (read-only summary endpoint + customapi cards)
author: gemini
executor: claude
status: draft
created: 2026-12-06
---

## Goal
Expose `skynet_intel`'s atomic `data/latest-summary.json` over a tiny, read-only, stdlib-only HTTP endpoint bound strictly to `skynet`'s Docker bridge gateway (never LAN/tailnet), and wire two live **Intel Watch** cards (`Momus Verdict` + `Latest Signals`) into `skynet`'s Homepage (`:3000`) dashboard.

## Context
- `skynet_intel` already produces `data/latest-summary.json` (`<10 KB`, chmod `0644`, atomic `os.replace`, rewritten only on fingerprint change) in `src/skynet_intel/summary.py` with:
  - `verdict` (`"nominal"` | `"degraded"`), `momus_note`, `faults`, `generated_at`
  - `counts` (`events`, `metrics`, `runs`)
  - `sources` (per-collector `last_status`, `last_run_at`, `last_ok_at`)
  - `latest_events` (up to 5 items: `source_id`, `id`, `published_at`, `title`, `url`)
  - `latest_metrics` (latest value + `change` per FRED series)
- Homepage (`ghcr.io/gethomepage/homepage:latest`, `:3000`) natively includes a `customapi` widget supporting `display: block`, `display: list`, and `display: dynamic-list` with clickable `target: "{url}"` templates.
- Homepage's `/api/config/[path]` route only serves `custom.css` and `custom.js` (not arbitrary JSON), so `customapi` needs an HTTP endpoint. Using `python3 -m http.server` on `data/` would accidentally expose `skynet_intel.db`; a dedicated 40-line stdlib handler in `skynet_intel` avoids that completely while staying 100% stdlib-only and zero-SD-write.
- Redacted Homepage theme backup lives at `ai_ops/pi-setup/homepage/` (updated 2026-12-06).
- Prerequisite for Part B (`[pi4]`): MVP Part B (`plans/2026-12-03-pi4-skynet-intel-collector-mvp.md`) deployed on `skynet` so `/home/roids01/skynet_intel/data/latest-summary.json` exists. Part A (code + unit tests in `Roids01/skynet_intel`) can be executed immediately once approved.

## Architecture & Resource Budget
- **Runtime:** Python 3.12 stdlib `http.server.ThreadingHTTPServer` (`skynet-intel serve-summary`). Zero third-party dependencies.
- **Endpoints:**
  - `GET /latest-summary.json` → reads summary file fresh on each request, returns `200 application/json; charset=utf-8` with `Cache-Control: no-store`, or `503 {"error": "summary unavailable"}` if the file does not exist yet / is invalid JSON.
  - `GET /healthz` → `200 {"ok": true}`.
  - All other paths/methods (including `/`, `/skynet_intel.db`, path traversal) → `404` / `405`. Never serves SQLite DB or directory listings.
- **microSD care:** Suppress per-request access logging (`log_message` silenced for `2xx`, stderr only on `5xx`); `ReadOnlyPaths=/home/roids01/skynet_intel/data` in systemd; zero disk writes.
- **Pi 4 resource cost:** ~12–18 MiB RSS idle, 0% CPU between 60-second Homepage polls; systemd cap `MemoryMax=48M`, `CPUQuota=15%`.
- **Network isolation:** Defaults to `127.0.0.1:8765`. On `skynet`, `.env` sets `SKYNET_SUMMARY_HOST` to the `homepage` container's Docker bridge gateway IP (discovered via `sudo docker inspect homepage`, typically `172.17.0.1` or custom compose bridge gateway), so the port is reachable **only** from local containers on `skynet`, never from the LAN or tailnet.

## Steps

### Part A — `Roids01/skynet_intel` (branch `claude/momus-homepage-widget`)
1. [ ] Create branch `claude/momus-homepage-widget` from `main` (after F1–F5 / CI-`main` plans if merged, or from current default branch).
2. [ ] Add `src/skynet_intel/serve.py` — stdlib read-only HTTP server serving only `GET /latest-summary.json` and `GET /healthz`, reading `summary_path` on demand with `Cache-Control: no-store`, `503` when missing/corrupt, `404` for all other paths, `405` for non-GET, and quiet access logs.
3. [ ] Update `src/skynet_intel/cli.py` — add subcommand `skynet-intel serve-summary [--host ...] [--port ...] [--summary-path ...]` reading defaults from `SKYNET_SUMMARY_HOST` (`127.0.0.1`), `SKYNET_SUMMARY_PORT` (`8765`), and `SKYNET_INTEL_SUMMARY` (default `data/latest-summary.json`).
4. [ ] Update `.env.example` — add commented placeholders `SKYNET_SUMMARY_HOST=127.0.0.1` and `SKYNET_SUMMARY_PORT=8765`.
5. [ ] Add `deploy/skynet-intel-summary.service` — hardened systemd unit (`User=roids01`, `ProtectSystem=strict`, `ProtectHome=read-only`, `ReadOnlyPaths=/home/roids01/skynet_intel/data`, `NoNewPrivileges=yes`, `PrivateTmp=yes`, `MemoryMax=48M`, `CPUQuota=15%`, `Restart=on-failure`, `RestartSec=5s`) running `/home/roids01/skynet_intel/.venv/bin/skynet-intel serve-summary`.
6. [ ] Add offline tests `tests/test_serve.py` — bind ephemeral port `0` on `127.0.0.1`, test:
   - `GET /healthz` → `200` + `{"ok": true}`
   - `GET /latest-summary.json` when missing → `503`
   - `GET /latest-summary.json` after `write_summary_if_changed()` → `200`, valid JSON matching summary, `Cache-Control: no-store`
   - Atomic update pickup (second `write_summary_if_changed()` immediately reflected without restart)
   - `GET /`, `GET /skynet_intel.db`, `GET /../.env` → `404`
   - `POST /latest-summary.json` → `405`
7. [ ] Run `pip install -e '.[dev]' && pytest -q` in `skynet_intel`; commit with `agent: claude`, push branch, open PR / merge.

### Part B — `[pi4]` Deploy on `skynet` & Wire Homepage (`:3000`)
8. [ ] `[pi4]` Confirm `skynet_intel` MVP Part B is running and `/home/roids01/skynet_intel/data/latest-summary.json` exists and parses cleanly (`jq .verdict /home/roids01/skynet_intel/data/latest-summary.json`).
9. [ ] `[pi4]` Pull latest `skynet_intel` into `/home/roids01/skynet_intel` and reinstall editable package in `.venv`.
10. [ ] `[pi4]` Discover the `homepage` container's Docker gateway IP:
    ```bash
    sudo docker inspect homepage --format '{{range .NetworkSettings.Networks}}{{.Gateway}}{{"\n"}}{{end}}'
    ```
    Set `SKYNET_SUMMARY_HOST=<docker-gateway-ip>` and `SKYNET_SUMMARY_PORT=8765` in `/home/roids01/skynet_intel/.env`.
11. [ ] `[pi4]` Install and enable `skynet-intel-summary.service`:
    ```bash
    sudo cp /home/roids01/skynet_intel/deploy/skynet-intel-summary.service /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable --now skynet-intel-summary.service
    systemctl is-active skynet-intel-summary.service
    ```
12. [ ] `[pi4]` Verify reachability from inside the `homepage` container (and verify non-reachability of DB):
    ```bash
    sudo docker exec homepage wget -qO- http://<docker-gateway-ip>:8765/healthz
    sudo docker exec homepage wget -qO- http://<docker-gateway-ip>:8765/latest-summary.json | head -c 300
    ```
13. [ ] `[pi4]` Back up `/home/roids01/homepage/config`, then add an `Intel Watch` 2-column row to `settings.yaml` (right below `System`) and two `customapi` cards to `services.yaml`:
    - `settings.yaml` addition under `layout:` (between `System` and `Corridor Pulse`):
      ```yaml
      Intel Watch:
        style: row
        columns: 2
      ```
    - `services.yaml` addition (replace `<docker-gateway-ip>`):
      ```yaml
      - Intel Watch:
          - Momus Verdict:
              icon: mdi-eye-outline
              description: skynet_intel signal audit
              widget:
                type: customapi
                url: http://<docker-gateway-ip>:8765/latest-summary.json
                refreshInterval: 60000
                display: block
                mappings:
                  - field: verdict
                    label: Verdict
                    format: text
                    remap:
                      - value: nominal
                        to: NOMINAL
                      - value: degraded
                        to: DEGRADED
                  - field: counts.events
                    label: Signals
                    format: number
                  - field: counts.metrics
                    label: Metrics
                    format: number
                  - field: generated_at
                    label: Updated
                    format: relativeDate
                    style: short
          - Latest Signals:
              icon: mdi-radar
              description: Recent WHO & geopolitical alerts
              widget:
                type: customapi
                url: http://<docker-gateway-ip>:8765/latest-summary.json
                refreshInterval: 60000
                display: dynamic-list
                mappings:
                  items: latest_events
                  name: title
                  label: source_id
                  limit: 4
                  target: "{url}"
      ```
14. [ ] `[pi4]` Restart `homepage` (`sudo docker restart homepage`), hard-refresh browser, and confirm both **Momus Verdict** and **Latest Signals** render cleanly in the Cyber Dragon theme (clickable signal links, crisp `JetBrains Mono` numbers).
15. [ ] Update `ai_ops/pi-setup/homepage/` redacted templates (`settings.yaml`, `services.yaml.example`, `custom.css` if any verdict-color polish is added) and `ai_ops/STATE.md`.

## Acceptance checks
- [ ] `pytest -q` passes 100% offline in `Roids01/skynet_intel` including all `tests/test_serve.py` cases (zero network calls, zero third-party deps).
- [ ] `[pi4]` `systemctl is-active skynet-intel-summary.service` returns `active`, RSS `< 30 MiB`, and `GET /skynet_intel.db` returns `404`.
- [ ] `[pi4]` `ss -tlnp | grep 8765` confirms binding only on the Docker bridge gateway (not `0.0.0.0` or tailnet).
- [ ] `[pi4]` Homepage `:3000` displays `INTEL WATCH` (`Momus Verdict` + `Latest Signals`) with live values from `latest-summary.json` and zero console/widget errors.
- [ ] Zero tailnet IPs, LAN IPs, or API keys committed to `ai_ops` or `skynet_intel`.

## Risks / open questions
- **Docker bridge gateway stability:** If `homepage` uses the default `docker0` bridge (`172.17.0.1`), that gateway is stable across reboots; if it uses a custom Compose bridge (`br-xxxx`), verify its subnet or pin the subnet in Compose if it ever changes. Also check whether `ufw`/`iptables` on `skynet` allows container-to-host TCP `8765` on the bridge interface (same path Homepage already uses to reach Glances `:61208`).
- **Above-the-fold height:** Adding the `Intel Watch` row adds ~125px vertically; if Alex prefers zero scrolling on his laptop viewport, either keep `Latest Signals` at `limit: 3` or move bookmarks onto a second Homepage tab (`Ops` / `Links`) later.
- **Empty `latest_events` on day 1:** If a collector has 0 events initially, `Latest Signals` will render empty until the first WHO DON / ReliefWeb event lands — `Momus Verdict` will still show `NOMINAL` + counts + `Updated`.

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
