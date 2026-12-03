# Pi 4 — `skynet`

The live Raspberry Pi 4. Reached from Alex's PC (`node`) over the Tailscale tailnet.
Refer to machines by hostname only — no tailnet IPs, keys, or passwords in this file.

_Last updated: 2026-12-03 by Claude Code (from what Alex has described; hardware details still to be confirmed)_

## Hardware & OS
| Item | Value |
|---|---|
| Model | Raspberry Pi 4 (RAM: TODO) |
| Storage | TODO (SD card or SSD? size, % used) |
| OS | TODO (`cat /etc/os-release`) |
| Kernel | TODO (`uname -r`) |
| Idle temp | TODO (`vcgencmd measure_temp`) |
| SSH user | TODO |

## Network
- On tailnet as `skynet`; Alex's PC is `node`.
- Pi-hole on skynet is the tailnet's DNS (set in Tailscale admin).

## Services (Docker)
| Service | Purpose | Port | Notes |
|---|---|---|---|
| Pi-hole | Ad/tracker blocking, tailnet DNS | TODO | Changing it affects DNS for every tailnet device — plan first |
| Uptime Kuma | Uptime monitoring | TODO | |
| Homepage | Dashboard | TODO | Themed around Momus, Cyber Dragon style |

Compose files / data volumes live at: TODO (`docker inspect` mounts)

## Planned
- **Intelligence dashboard:** Telegram bot (on hold), SQLite backend, data collectors for commute, geopolitical, biosurveillance, and economic feeds. Architecture stage, no code yet.

## Read-only inventory commands
Safe to run any time (AGENTS.md §6):
```bash
hostnamectl; cat /etc/os-release; uname -r
free -h; df -h /; vcgencmd measure_temp
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
docker inspect --format '{{.Name}}: {{range .Mounts}}{{.Source}} {{end}}' $(docker ps -q)
systemctl is-active tailscaled docker
```
