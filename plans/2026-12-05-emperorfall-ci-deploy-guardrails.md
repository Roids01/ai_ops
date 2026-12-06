---
project: emperorfall
title: EmperorFall Netlify Deploy Ignore, GitHub Actions CI & AGENTS.md
author: gemini
executor: claude
status: draft
created: 2026-12-05
---

## Goal
Stop unnecessary Netlify production deploys on doc/tool-only commits (`netlify.toml` exclude-list `ignore` rule), add fast GitHub Actions CI + `npm run check:build` verifying `npm run build` and up-to-date built files, add `AGENTS.md` linking back to `ai_ops`, and clean up a dead conditional in `build.mjs`.

## Context
- `EmperorFall/netlify.toml` currently publishes `.` with `command = ""` and **no `ignore` rule**, so pushing changes to `README.md`, `tools/balance.mjs`, `AGENTS.md`, or `.github/` triggers a paid Netlify deploy.
- The repo root also serves `sw.js` (service worker) and `models/` (3 assets) alongside `index.html`, `game.js`, `i18n-es.js`, `data/`, `icons/`, and `manifest.webmanifest`. Using an **exclude list** (matching `corridor-pulse/netlify.toml`) ensures `sw.js`, `models/`, and any future served files always deploy by default.
- There is currently no `.github/workflows/` CI, so edits to `src/game/*.js` or `src/ink/*.ink` can merge with syntax errors, Ink compile failures, or stale root build files (`index.html`, `game.js` 476 KB, `i18n-es.js` 92 KB, `data/court_*.json`).
- `tools/balance.mjs` uses Playwright (not in `devDependencies`), so CI should run fast build + freshness verification (`npm ci && npm run check:build`) without downloading Chromium on every commit.
- `build.mjs:48` has `if(process.argv.includes('--dev')||true)` (dead condition; `dist/dev.html` is always needed by `npm run balance`).
- Independent of Balance Pass 2 (`plans/2026-12-03-emperorfall-balance-pass2.md`); touches no gameplay mechanics or balance numbers.

## Steps
1. [ ] **Branch:** From up-to-date `main` in `Roids01/EmperorFall`, create `claude/ci-deploy-guardrails`.
2. [ ] **Add Netlify exclude-list `ignore` rule (`netlify.toml`):** Mirror `corridor-pulse/netlify.toml`'s exclude pattern so `sw.js`, `models/`, `index.html`, `game.js`, `i18n-es.js`, `data/`, `icons/`, `manifest.webmanifest`, and any future served file deploy by default while non-served files skip deploys:
   ```toml
   [build]
     # The playable files are prebuilt and committed (run `npm run build` after editing src/), so Netlify serves the repo root as is.
     publish = "."
     command = ""
     # Skip deploy when a push changes nothing the site serves (tools, docs, CI, unbuilt src/). Exit 0 = skip.
     ignore = "git diff --quiet $CACHED_COMMIT_REF $COMMIT_REF -- . ':(exclude)src' ':(exclude)tools' ':(exclude).github' ':(exclude).gitignore' ':(exclude)README.md' ':(exclude)AGENTS.md' ':(exclude)CLAUDE.md' ':(exclude)CREDITS.md' ':(exclude)package.json' ':(exclude)package-lock.json' ':(exclude)build.mjs'"
   ```
3. [ ] **Clean up `build.mjs:48` and add `check:build` (`package.json`):**
   - In `build.mjs:48`, remove the dead `if(process.argv.includes('--dev')||true)` wrapper (keep writing `dist/dev.html` unconditionally, matching the header comment and `npm run balance`).
   - In `package.json`, add `"check:build": "node build.mjs && git diff --exit-code index.html game.js i18n-es.js data/"` (keeping `"test"` free for actual tests later, and avoiding false failures when developers have uncommitted local edits mid-work).
4. [ ] **Add GitHub Actions CI (`.github/workflows/ci.yml`):**
   - Trigger on `push` to `main` and `pull_request`.
   - Use `actions/checkout@v4` + `actions/setup-node@v4` (Node 22, `cache: npm`), run `npm ci && npm run check:build` (fails with a clear message if Ink/JS build fails or `src/` was edited without running `npm run build`).
5. [ ] **Add `AGENTS.md`:**
   - Include the standard hub header (`Follows the shared rules at github.com/Roids01/ai_ops/AGENTS.md. Report status to ai_ops/STATE.md.`).
   - Document source vs. generated files: edit `src/game/*.js`, `src/ink/*.ink`, `src/i18n-es.js`, `src/head.html`, `src/body.html`, `src/style.css`; **never** edit or dump generated `game.js` (476 KB), `i18n-es.js` (92 KB), `index.html`, or `data/court_*.json` directly; always run `npm run build` and commit built outputs alongside `src/`.
   - Document `npm run build`, `npm run check:build`, and `npm run balance -- --games N` commands.
6. [ ] **Verify & open PR:**
   - Run `npm ci && npm run check:build` locally and confirm `git status` is clean after `npm run build` (no spurious diffs in built files).
   - Push `claude/ci-deploy-guardrails`, verify the new GitHub Actions workflow runs green on the PR, and merge. Update `ai_ops/STATE.md` and `## Results` below.

## Acceptance checks
- [ ] `npm ci && npm run check:build` passes in <10 seconds with zero diffs to `index.html`, `game.js`, `i18n-es.js`, and `data/`.
- [ ] GitHub Actions `.github/workflows/ci.yml` runs green on the PR.
- [ ] `netlify.toml` exclude-list `ignore` command exits `0` when only `README.md` / `AGENTS.md` / `CREDITS.md` / `tools/` / `.github/` / `src/` change, and exits `1` when `sw.js`, `models/*`, `index.html`, `game.js`, `i18n-es.js`, `data/*`, `icons/*`, or any new served root file changes.
- [ ] `AGENTS.md` is present at repo root and points to `ai_ops/AGENTS.md` and `ai_ops/STATE.md`.
- [ ] No gameplay or balance changes; `dist/` remains gitignored.

## Risks / open questions
- Verify on the first non-served commit after merge that Netlify logs `"Canceled build due to build.ignore"` as expected (note: changing `netlify.toml` itself in this PR will trigger one deploy, which is fine and confirms the config parses cleanly).

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
