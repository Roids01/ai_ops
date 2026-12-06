---
project: pi4-skynet
title: Add GitHub Actions pytest CI and Promote main as Default Branch
author: gemini
executor: claude
status: draft
created: 2026-12-05
---

## Goal
Add a fast offline GitHub Actions `pytest` workflow to `Roids01/skynet_intel` and promote `main` as the repository's default branch **after** the ReliefWeb F1–F5 fixes merge so `claude/reliefweb-feed` is not stranded.

## Context
- `Roids01/skynet_intel` currently has `claude/intel-collector-mvp` as its default branch (no `main` branch yet) and no `.github/workflows/` CI.
- Having a feature branch as default caused single-branch clones to miss `claude/reliefweb-feed` and breaks standard agent branch assumptions (`ai_ops/AGENTS.md §1a`).
- **Ordering dependency:** Execute **after** `plans/2026-12-05-pi4-skynet-reliefweb-fixes.md` lands on `claude/reliefweb-feed` (per Claude's review).

## Steps
1. [ ] **Prerequisite check:** Confirm `plans/2026-12-05-pi4-skynet-reliefweb-fixes.md` is complete and `claude/reliefweb-feed` has all offline tests passing (`pytest -q`).
2. [ ] **Add GitHub Actions CI (`.github/workflows/ci.yml`):**
   - Trigger on `push` to `main` and `pull_request`.
   - Use `actions/checkout@v4` + `actions/setup-python@v5` (Python 3.12), run `pip install -e '.[dev]' && pytest -q`.
   - Keep it offline-only (zero secrets or network calls; runs in <10s).
3. [ ] **Create and promote `main`:**
   - Merge `claude/intel-collector-mvp` (and `claude/reliefweb-feed` once approved/ready, or branch `main` from `claude/intel-collector-mvp` and retarget the ReliefWeb PR onto `main`) so no work is lost or stranded.
   - Set `main` as the default branch on GitHub (`gh repo edit Roids01/skynet_intel --default-branch main`, or Alex sets it in GitHub Settings if token scope doesn't allow repo admin edits).
   - Do **not** delete old branches without Alex's OK (`ai_ops/AGENTS.md §6`).
4. [ ] **Verify & close:** Confirm CI passes on `main`, update `ai_ops/STATE.md` and `## Results` below.

## Acceptance checks
- [ ] `.github/workflows/ci.yml` passes on push/PR in <15s with zero network calls.
- [ ] `main` exists on `origin` and is the default branch of `Roids01/skynet_intel`.
- [ ] `claude/reliefweb-feed` is either merged into `main` or cleanly rebased/targeted against `main` with no lost commits.
- [ ] No runtime dependencies added (stdlib-only at runtime preserved) and no secrets committed.

## Risks / open questions
- `gh repo edit --default-branch main` requires admin permission on the repo; if the scoped token rejects it, Alex flips the default branch in GitHub → Settings → General → Default branch in one click.

## Results (filled in by executor)
- Commits:
- Metrics:
- Notes:
