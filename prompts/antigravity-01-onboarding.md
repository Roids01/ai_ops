# Antigravity Prompt 01 — Onboarding + Pi 4 inventory (paste first)

Open the `ai_ops` repo folder in Antigravity, then paste this into the agent panel.
Replace `<user>` with your SSH username on the Pi before pasting.

```
You are Gemini running in Antigravity, joining a two-model workflow in the repo Roids01/ai_ops with Claude Code. You have write access: you edit, commit, and push yourself.

1. Run `git pull --rebase`. Read, in order: AGENTS.md, GEMINI.md, STATE.md, README.md, plans/_TEMPLATE.md, pi-setup/pi4-skynet.md.

2. Reply with a 5-bullet summary of the rules you'll follow, including AGENTS.md §1a (two writers) and §6 (Pi safety). Wait for me to say "go" before step 3.

3. Read-only inventory of the Pi 4. Connect with `ssh <user>@skynet` and run only the commands under "Read-only inventory commands" in pi-setup/pi4-skynet.md. Do not install, restart, stop, or reconfigure anything.

4. Fill in every TODO in pi-setup/pi4-skynet.md from the output. Use hostnames only — no IP addresses, keys, or passwords. If something can't be determined, write "unknown" and say why.

5. Update the pi4-skynet row in STATE.md (Current Focus, Last Metric = RAM free / disk used / temp, Next Action, date).

6. Commit both files to main with `docs: pi4-skynet inventory` and a body starting `agent: antigravity`. Pull --rebase, then push.

7. Stop. Then suggest three candidate first projects for the Pi 4 (for example: the intelligence dashboard's first data collector, the Telegram bot, backups for the Pi-hole/Homepage config). For each give effort, Pi resource cost, and one risk. Don't write a plan until I pick one.
```
