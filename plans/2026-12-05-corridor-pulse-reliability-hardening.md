---
project: corridor-pulse
title: Corridor Pulse Reliability, Haiku 5.5, Rate Limits & Health Hardening
author: gemini
executor: claude
status: draft
created: 2026-12-05
---

## Goal
Ship one batched PR (one Netlify deploy) fixing four verified production/reliability issues in `corridor-pulse`: disabling `claude-haiku-5-5` adaptive thinking and handling `stop_reason` across all Anthropic callers (**P1-1**), closing public endpoint rate-limit and slot-burn bugs (**P1-2**), eliminating silent failures in daily/weekly/monthly/summarizer scheduled functions (**P1-3**), and adding the `ai_ops` hub pointer to `AGENTS.md` (**P2-7**).

## Context
- Reviewed jointly by Antigravity and Claude against `corridor-pulse@1329492` (`main`) and the official Claude Haiku 5.5 API docs.
- **P1-1:** On `claude-haiku-5-5`, adaptive thinking is enabled by default, counts toward `max_tokens`, and the Haiku 5.5 tokenizer produces ~30% more tokens than Haiku 4.5. `ask.mjs` (`500`), `briefRequest` (`500`), `writeDigest` (`650`), and `summarizeDoc` (`900` for agendas) risk returning empty text or truncated JSON, and none of the callers check `stop_reason`.
- **P1-2:** `ask.mjs:17` persists the rate-limit slot before `!blocks.length` (line 23) and before Anthropic responds (502s burn a visitor's slot); `class.mjs:23-26` allows unlimited `{ start: true }` blob creation and never prunes expired classes; `push.mjs:19-25` has no rate limit on `{ test }`; `ingest.mjs:11` lacks a body byte cap.
- **P1-3:** `health.mjs` (`EXPECT`) monitors 8 high-frequency collectors (`latest`, `ais-status`, `local`, `home`, `world`, `shipping`, `civic`, `countries`), while `brief-write`, `digest-write`, `civic-summarize`, and `council-monthly` do not call `recordHealth`. Moreover, `addRun()` only alerts after `3` failures + `2h` (or `12h`), so daily/weekly/monthly jobs (`brief-write`, `digest-write`, `council-monthly`, `money-collect`, `neighborhood-collect`) will not alert on a single broken run unless immediate first-failure alerting is supported.
- **Deferred (not in this PR):** Overnight cron trimming (`home-collect` carries snow emergencies; `local-collect` carries harbor flood tides & river gauges; Netlify bills GB-hours, not raw invocations). AIS migration stays in its own PR (`plans/2026-12-05-corridor-pulse-ais-migration.md`).

## Steps
1. [ ] **Branch:** From up-to-date `main`, create `claude/reliability-hardening` (never push directly to `main`; per `corridor-pulse/AGENTS.md`, batch everything into one PR so it costs one Netlify deploy).
2. [ ] **P1-1 — Model-safe thinking helper (`thinkingFor`), `max_tokens`, and `stop_reason` checks:**
   - Add one shared helper `thinkingFor(model)` in `netlify/lib/brief.mjs` (or a small `netlify/lib/claude.mjs` imported by `ask.mjs`, `brief.mjs`, and `civic.mjs`): returns `{ thinking: { type: "disabled" } }` only when `/^claude-haiku-/i.test(model || "")`, and `{ output_config: { effort: "low" } }` for all other models (Opus 5.5 returns HTTP 400 if `thinking: { type: "disabled" }` is passed, so gating prevents `BRIEF_MODEL` overrides from breaking all 4 callers).
   - `netlify/functions/ask.mjs`: spread `...thinkingFor(model)` into the request body (line 24). Inspect `out.stop_reason`: if `"refusal"`, `"max_tokens"`, or empty `text`, log `stop_reason` and fall back cleanly (do not return partial/empty text as a normal answer).
   - `netlify/lib/brief.mjs`: spread `...thinkingFor(model)` in `briefRequest()` (line 51, also inherited by `writeDigest()` at line 97). In `parseBriefResponse(j)` / `writeBrief()` / `writeDigest()`, inspect `j.stop_reason` — treat `"refusal"` or `"max_tokens"` as an error (`"refusal"` / `"truncated"`), logging it and falling back the same way an empty reply does today (`computedDigest` for weekly digest; error record for morning brief).
   - `netlify/lib/civic.mjs`: in `summarizeDoc()` (line 192), spread `...thinkingFor(body.model)` and raise `max_tokens` for the ~30% Haiku 5.5 tokenizer increase (`agenda`: `900 → 1600`, `budget`: `2500 → 3500`, `minutes`: `4000 → 5500`). Check `j.stop_reason` before `JSON.parse`: if `"max_tokens"` or `"refusal"`, throw a descriptive error instead of calling `JSON.parse` on truncated JSON.
   - Update/add unit tests in `netlify/lib/brief.test.mjs` and `netlify/lib/civic.test.mjs` covering **both branches** of `thinkingFor(model)` (`claude-haiku-5-5` → `thinking.type === "disabled"`, `claude-opus-5-5` → `output_config.effort === "low"`), raised `max_tokens`, and `stop_reason: "max_tokens"` / `"refusal"` handling.
3. [ ] **P1-2 — Public endpoint rate limits, `ask.mjs` slot timing, and `ingest.mjs` body cap:**
   - `netlify/functions/ask.mjs` & `netlify/lib/ask.mjs`: read `ask-limit` and check `!lim.ok` **before** calling Anthropic (so capped visitors still get 429 immediately), skip persisting on `!blocks.length`, network errors, or non-2xx upstream errors, and **do** persist `store.setJSON("ask-limit", lim.doc)` on **any HTTP 200 response from Anthropic** (including `stop_reason: "refusal"` and `"max_tokens"`, since those still hit the API and cost tokens).
   - `netlify/functions/class.mjs` & `netlify/lib/classroom.mjs`: add a daily IP-hashed rate limit on `{ start: true }` (e.g., 10 classes/IP/day, 200/day total, reusing the same `allow()` pattern as `ask.mjs`). Opportunistically prune expired class blobs (`expired(d)`) on `GET`/`POST` hit (delete expired key on access) and/or sweep a bounded batch (e.g., up to 20 keys) on `start`.
   - `netlify/functions/push.mjs`: add a daily IP-hashed rate limit on `{ test: endpoint }` (e.g., 5 test pushes/IP/day, 100/day total) to prevent outbound Web Push spam.
   - `netlify/functions/ingest.mjs`: cap raw request text length before `JSON.parse` (e.g., 256 KB, returning HTTP 413 if exceeded) for consistency with `ask.mjs`, `class.mjs`, `push.mjs`, and `hit.mjs`.
   - Add unit tests in `netlify/lib/ask.test.mjs` and `netlify/lib/classroom.test.mjs` for rate-limit helpers and expiry behavior.
4. [ ] **P1-3 — Watchdog & immediate-alert health for low-frequency jobs:**
   - `netlify/lib/health.mjs`: add an optional `{ immediate = false }` parameter to `addRun(doc, t, errors, now, opts)` and `recordHealth(store, key, t, errors, fetchFn, opts)`. When `immediate: true`, fire an alert on the **first** non-empty `errors` run (still deduplicated via `d.alerted` until the next clean run clears `D.down[n]` and emits the recovery notice). Add `"civic-summarize": 60` to `EXPECT`.
   - `netlify/functions/civic-summarize.mjs`: call `recordHealth(store, "civic-summarize", t, [])` **before** the `if (!todo) return;` early return (and `if (!process.env.ANTHROPIC_API_KEY) return;` stays unmonitored only if key is unset — or record clean tick so quiet weeks with no new PDFs never trigger false "Collector stopped" watchdog alerts); on summary error, record `recordHealth(store, "civic-summarize", t, ["summarize: " + e.message])`.
   - `netlify/functions/brief-write.mjs`: call `recordHealth(store, "brief", t, r.error ? ["brief: " + r.error] : [], fetch, { immediate: true })` on both error and success paths.
   - `netlify/functions/digest-write.mjs`: call `recordHealth(store, "digest", t, r.error ? ["digest: " + r.error] : [], fetch, { immediate: true })` (flags when Claude failed and fell back to `computedDigest`).
   - `netlify/functions/money-collect.mjs` & `netlify/functions/neighborhood-collect.mjs`: pass `{ immediate: true }` to their existing `recordHealth(...)` calls (since both run daily/weekly, 3 consecutive failures would otherwise take days/weeks).
   - `netlify/functions/council-monthly.mjs`: wrap execution in `try/catch` and call `recordHealth(store, "council-monthly", t, err ? ["council-monthly: " + err] : [], fetch, { immediate: true })`.
   - Add unit tests in `netlify/lib/health.test.mjs` verifying `immediate: true` alerts on the 1st error, does not re-alert on a 2nd consecutive error, and sends a recovery alert when the next run succeeds.
5. [ ] **P2-7 — Link `corridor-pulse/AGENTS.md` to `ai_ops`:**
   - Add a one-line header note at the top of `corridor-pulse/AGENTS.md`: `Follows the shared rules at github.com/Roids01/ai_ops/AGENTS.md. Report status to ai_ops/STATE.md.`
6. [ ] **Verify & open PR:**
   - Run `npm test` and `node tools/smoke.mjs` (per `corridor-pulse/AGENTS.md`).
   - Push `claude/reliability-hardening` and open a PR against `main`. Once merged, update `ai_ops/STATE.md` and `## Results` below.

## Acceptance checks
- [ ] `npm test` passes (all `netlify/lib/*.test.mjs` and `simulator/tests/*.test.cjs`, including new tests for both `thinkingFor(model)` branches, `stop_reason`, rate limits, and `health.mjs` `immediate` alerts).
- [ ] `node tools/smoke.mjs` passes with zero errors.
- [ ] All 4 Anthropic call sites (`ask.mjs`, `briefRequest`, `writeDigest`, `summarizeDoc`) use `thinkingFor(model)` (`thinking: { type: "disabled" }` for `claude-haiku-*`, `output_config: { effort: "low" }` otherwise) and handle `stop_reason` `"max_tokens"` and `"refusal"` cleanly without throwing inside `JSON.parse`.
- [ ] `ask.mjs` blocks over-limit visitors before calling Anthropic, does not persist a slot on `!blocks.length` / network errors / upstream 5xx, and **does** persist the slot on every HTTP 200 Anthropic reply (including refusal and `max_tokens`).
- [ ] `class.mjs` (`start`) and `push.mjs` (`test`) enforce daily IP-hashed caps; `ingest.mjs` enforces a body size cap.
- [ ] `health.mjs` `immediate: true` alerts on the first error for daily/weekly/monthly jobs; `civic-summarize` records a clean health tick even when there are no new PDFs to summarize.
- [ ] All changes land in a single PR against `main` (1 Netlify deploy); no secrets or `.env` committed.

## Risks / open questions
- `ask-limit` and the new `class-limit` / `push-limit` blobs use single-blob read-modify-write in Netlify Blobs (acceptable at personal/civic traffic scale; not strongly atomic under heavy burst concurrency).
- For `civic-summarize`, if `ANTHROPIC_API_KEY` is intentionally unset in a preview environment, avoid triggering false watchdog alerts in `EXPECT` or keep `civic-summarize` recording `[]` when skipping cleanly.

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
