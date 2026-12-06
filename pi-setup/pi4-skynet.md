# Pi 4 — `skynet`

The live Raspberry Pi 4. Reached from Alex's PC (`node`) over the Tailscale tailnet.
Refer to machines by hostname only — no tailnet IPs, keys, or passwords in this file.

_Last updated: 2026-12-03 by Antigravity (confirmed via read-only inventory on skynet)_

## Hardware & OS
| Item | Value |
|---|---|
| Model | Raspberry Pi 4 (8 GB RAM; 7.6 GiB usable, 5.4 GiB available / 858 MiB free; 2.0 GiB swap) |
| Storage | microSD card (`/dev/mmcblk0p2`, 117G total, 16G used, 97G avail, 14% used) |
| OS | Debian GNU/Linux 13.8 (trixie), arm64 |
| Kernel | 6.18.50+rpt-rpi-v8 |
| Idle temp | 30.6°C |
| SSH user | `roids01` (note: `docker` commands require `sudo` for this user) |

## Network
- On tailnet as `skynet`; Alex's PC is `node`.
- Pi-hole on skynet is the tailnet's DNS (set in Tailscale admin).
- Core systemd services: `tailscaled` (active), `docker` (active).

## Services (Docker)
| Service | Purpose | Port | Notes |
|---|---|---|---|
| Pi-hole (`pihole/pihole:latest`) | Ad/tracker blocking, tailnet DNS | 53/tcp+udp (DNS), 8080/tcp (web UI → 80) | Healthy. Changing it affects DNS for every tailnet device — plan first |
| Uptime Kuma (`louislam/uptime-kuma:2`) | Uptime monitoring | 3001/tcp | Healthy |
| Homepage (`ghcr.io/gethomepage/homepage:latest`) | Dashboard | 3000/tcp | Healthy. Cyber Dragon × Momus theme (redacted backup in `pi-setup/homepage/`); mounts `docker.sock` |
| Portainer (`portainer/portainer-ce:lts`) | Docker management UI | 9443/tcp (HTTPS UI) | Mounts `docker.sock` |
| changedetection (`ghcr.io/dgtlmoon/changedetection.io:latest`) | Web page change monitoring | 5000/tcp | Pairs with sockpuppetbrowser |
| sockpuppetbrowser (`dgtlmoon/sockpuppetbrowser:latest`) | Headless browser for changedetection | Internal only (no host ports) | Companion container; no persistent mounts |

Data mounts & Docker volumes (from `docker inspect`):

- `/pihole`: `/home/roids01/pihole/etc-pihole`
- `/homepage`: `/home/roids01/homepage/config`, `/var/run/docker.sock`
- `/portainer`: `/home/roids01/portainer/data`, `/var/run/docker.sock`
- `/uptime-kuma`: `/var/lib/docker/volumes/uptime-kuma/_data`
- `/changedetection`: `/var/lib/docker/volumes/changedetection_changedetection-data/_data`
- `/sockpuppetbrowser`: none

Exact compose file paths: unknown (not exposed by `docker inspect` mounts; bind mounts sit under `/home/roids01/{pihole,homepage,portainer}/`).

## Planned
- **Intelligence dashboard:** Telegram bot (on hold), SQLite backend, data collectors for commute, geopolitical, biosurveillance, and economic feeds. Architecture stage, no code yet.

## Read-only inventory commands
Safe to run any time (AGENTS.md §6):
```bash
hostnamectl; cat /etc/os-release; uname -r
free -h; df -h /; vcgencmd measure_temp
sudo docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
sudo docker inspect --format '{{.Name}}: {{range .Mounts}}{{.Source}} {{end}}' $(sudo docker ps -q)
systemctl is-active tailscaled docker
```
