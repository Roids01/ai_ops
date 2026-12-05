---
project: pi4-skynet
title: Fix ReliefWeb Audit Findings F1–F5 before Live Bring-Up
author: gemini
executor: claude
status: draft
created: 2026-12-05
---

## Goal
Resolve the five High/Medium findings (**F1–F5**) from `plans/2026-12-03-pi4-skynet-reliefweb-audit.md` on `skynet_intel` branch `claude/reliefweb-feed` before Alex switches ReliefWeb on (`Part B` / Step 6). Low-priority items (**F6–F8**) are explicitly deferred.

## Context
- Source audit: `plans/2026-12-03-pi4-skynet-reliefweb-audit.md` (`executor: none`).
- Target branch: `claude/reliefweb-feed` in `Roids01/skynet_intel` (currently at `skynet_intel@1898e0f`, 45/45 offline tests passing in 0.86 s).
- Why F1–F5 first: **F1** breaks every fallback disaster URL (`/node/<id>` instead of Drupal taxonomy term `/taxonomy/term/<id>`), **F5** creates false Momus `degraded` alerts on targeted `--source` runs, **F4** hides ReliefWeb's 400/403 rejection messages during live bring-up, **F2** leaves `latest-summary.json` stale when toggling ReliefWeb off, and **F3** turns JSON `null` names/IDs into literal `"None"`.

## Steps
1. [ ] **F1 — Fix disaster URL fallback & fixture:** Change `src/skynet_intel/collectors/reliefweb.py:118` fallback from `https://reliefweb.int/node/{ext_id}` to `https://reliefweb.int/taxonomy/term/{ext_id}`. Update `tests/fixtures/reliefweb_disasters.json:13,22` and `tests/test_reliefweb.py:37` to `/taxonomy/term/<id>`, and assert `minimal.url == "https://reliefweb.int/taxonomy/term/52080"`.
2. [ ] **F3 — Reject JSON `null` `name`/`id`:** In `src/skynet_intel/collectors/reliefweb.py:88-92`, validate `raw_id = item.get("id") or f.get("id")` and `raw_name = f.get("name")` before `str(...)`, rejecting when `not raw_id or not isinstance(raw_name, str) or not raw_name.strip()`. Add a unit test with `"name": null` in `tests/test_reliefweb.py` verifying it increments `result.rejected`.
3. [ ] **F2 — Include enabled sources in summary fingerprint:** In `src/skynet_intel/summary.py:97-103`, add `"enabled_sources": [s["source_id"] for s in sources if s["enabled"]]` to `stable` (leaving `last_run_at`/`last_ok_at` out so unchanged runs still skip microSD writes). Add a test in `tests/test_reliefweb.py` toggling `RELIEFWEB_APPNAME` off after a nominal run with unchanged fixtures and asserting `latest-summary.json` updates `enabled` to `false`.
4. [ ] **F4 — Surface sanitized HTTP error body on 4xx/5xx:** In `src/skynet_intel/http.py:38-46`, when `isinstance(last, urllib.error.HTTPError)`, safely read up to 240 bytes from `last.read()`, collapse whitespace, scrub any `appname=<val>` pattern if echoed, and append the snippet to `FetchError`. Add a unit test in `tests/test_http.py` simulating HTTP 403 with a JSON body (verifying the message appears, 403 is not retried, and `appname` is never leaked).
5. [ ] **F5 — Scope `register_sources` & Kuma ping on targeted `--source` runs:** In `src/skynet_intel/cli.py:114,131`, when `args.source` is set, only register `all_cols` (the requested source) instead of all collectors, and skip the Uptime Kuma heartbeat (`if url and all_ok and not args.source:`). Add a test in `tests/test_reliefweb.py` setting `RELIEFWEB_APPNAME`, running `main(["run", "--source", "who_don"])`, and asserting `reliefweb` is not flipped to `enabled=1` and Kuma is not pinged.
6. [ ] **Verify & push:** Run `pip install -e '.[dev]' && pytest -q` (expect ≥49 passed, 0 network calls), push to `claude/reliefweb-feed`, and update `ai_ops/STATE.md` + `## Results` below.

## Acceptance checks
- [ ] `pip install -e '.[dev]' && pytest -q` passes with ≥49 offline tests and zero network access.
- [ ] No changes to `deploy/` systemd units, no secrets or `.env` committed.
- [ ] `F6–F8` left untouched (deferred).

## Risks / open questions
- ReliefWeb live response shape is still confirmed at Step 6 of `plans/2026-12-03-pi4-skynet-reliefweb-geopolitical-feed.md` once Alex receives an approved `appname`; **F4** ensures any live 400/403 diagnostic message is immediately readable.

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
