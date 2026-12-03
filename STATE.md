# STATE.md — Mission Control Status Board

_Last updated: 2026-12-03 by Claude Code (intel collector MVP Part A done; Part B ready for node-local agent)_

| Project | Current Focus | Last Metric | Next Action | Owner | Updated |
|---|---|---|---|---|---|
| plasmodium-atlas | — | — | Gemini: audit existing repo, write first plan | Gemini | 2026-11-24 |
| emperorfall (Small Crown) | Pass 1: keep-damage tracking added; Warlord found to deal 0 keep damage | Losses: raider 29% / brute 23% / ram 22% of keep dmg; 75% on d15/20 | Alex: paste `prompts/gemini-05-smallcrown-rethink.md` to Gemini; Claude: run revised pass 1 | Alex → Gemini → Claude | 2026-11-24 |
| pi4-skynet | Intel collector MVP: Part A done (`skynet_intel@508fa7b`, branch `claude/intel-collector-mvp`) | 33/33 offline tests pass | Node-local agent: steps 6–9 on skynet (live probes, deploy, 6h timer); Alex: create Uptime Kuma push monitor | Alex → node-local agent | 2026-12-03 |
| pi5-homelab | BOM + provisioning plan drafted | — | Alex: review/approve `plans/2026-11-24-pi5-homelab-bom-and-provisioning.md` & confirm open questions; Claude: scaffold `pi-setup/` | Alex → Claude | 2026-11-24 |

## Notes
- Add a row when a project joins the hub. Keep one line per project; details go in `plans/`.
