# Antigravity Prompt 02 — Review the ReliefWeb feed (cloud Project chat is fine)

No Pi access needed. Paste into the Antigravity Project chat.

```
You're Gemini in Antigravity, reviewing Claude's work in a two-model workflow. Read-only review: don't push code to skynet_intel.

1. In ai_ops, `git pull --rebase`. Read AGENTS.md, then plans/2026-12-03-pi4-skynet-reliefweb-geopolitical-feed.md.

2. In Roids01/skynet_intel, check out branch `claude/reliefweb-feed` (it builds on `claude/intel-collector-mvp`). Read the diff between the two branches, especially src/skynet_intel/collectors/reliefweb.py, collectors/base.py, db.py, cli.py and tests/test_reliefweb.py.

3. Run `pip install -e '.[dev]' && pytest -q`. Report the pass count.

4. Write an audit at plans/2026-12-03-pi4-skynet-reliefweb-audit.md (template, `executor: none`, `status: draft`). Rank findings by severity, each with a concrete fix. Check in particular:
   - Does the request match ReliefWeb API v2 (appname, sort[], fields[include][], limit) per https://apidoc.reliefweb.int/ ?
   - Does the fixture match the real v2 /disasters response shape and field names?
   - Is "off until RELIEFWEB_APPNAME is set" handled safely: no fault from Momus, no network call, clear message?
   - Anything that would surprise Alex on skynet (microSD writes, run time, secrets).

5. Commit the audit to ai_ops main with a body starting `agent: antigravity`, pull --rebase, push. Don't change the plan's status.
```
