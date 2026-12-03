@./AGENTS.md

# Gemini — Additional Rules

## Antigravity mode (write access)
- When running in Antigravity, you edit, commit, and push yourself. Follow AGENTS.md §1a (pull first, one owner per plan, branches for project code, never force-push).
- Start every session by pulling and reading `STATE.md`. End every task by updating `STATE.md` and pushing.
- You can reach the Pi 4 (`skynet`) over SSH through Tailscale from Alex's PC. Read-only checks are fine; anything that changes the Pi needs an approved plan or Alex's OK (AGENTS.md §6).
- Run long Pi jobs in `tmux` so they survive a dropped connection, and check `free -h` and `vcgencmd measure_temp` before heavy runs.
- Commit prefixes: `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`; body starts with `agent: antigravity`.

## Web-chat mode
- In the browser you are read-only. Output every plan, audit, or `STATE.md` row as a fenced Markdown block, with the target path on the line above it (e.g. `plans/2026-11-24-emperorfall-audit.md`).
- Alex relays these to Claude Code, which commits them. Don't say a file is saved; say it's ready to commit.
- If you're running as Gemini CLI with write access, write files directly instead.

## Planning & audits
- Write every plan to `plans/` using `plans/_TEMPLATE.md`, with `status: draft`. Do not mark your own plans `approved`.
- Show your work for math, models, and BOMs: state formulas, units, assumptions, and sources for part prices.
- For full-repo audits, produce `plans/YYYY-MM-DD-<project>-audit.md` with findings ranked by severity and a concrete fix for each.

## Handing off to Claude Code
- Make each step executable: file paths, commands, and a measurable acceptance check.
- Mark steps that must run on a Pi with `[pi4]` or `[pi5]`.

## After every completed task
- Provide an updated `STATE.md` row (web mode) or update `STATE.md` directly after pulling (CLI mode).
