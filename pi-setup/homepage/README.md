# `skynet` Homepage Dashboard Config (Redacted Template)

Version-controlled, redacted backup of the **Cyber Dragon × Momus** theme running on `skynet` (`ghcr.io/gethomepage/homepage:latest`, port `3000`, mounted at `/home/roids01/homepage/config`).

No tailnet IPs, LAN IPs, or API keys are stored here (see `ai_ops/AGENTS.md §6`).

## Files
- `settings.yaml` — layout (`Core Services` 4-across, `System` 3-across, `Corridor Pulse` / `Pi & Ops` side-by-side, `Projects` 4-across), `hairline` cards, `refined` stat blocks, equal heights.
- `services.yaml.example` — service & Glances v4 definitions with placeholders (`<skynet-host>`, `<pi-lan-ip>`, `<pihole-api-key>`).
- `widgets.yaml` — top command bar (`greeting`, `search`, `resources`, `datetime`, `openmeteo`).
- `bookmarks.yaml` — Corridor Pulse, Pi & Ops, and Projects links.
- `custom.css` — Cyber Dragon obsidian armor, hex scale plating, unified single-row header, glowing Docker status pills, `JetBrains Mono` telemetry numbers, and airy `Top Processes` styling.
- `custom.js` — trims Linux 15-char `/proc/<pid>/comm` truncated parentheticals (e.g. `next-server (v` → `next-server`) in `Top Processes`.

## Restore / apply on `skynet`
Back up first, copy the non-secret files (`settings.yaml`, `widgets.yaml`, `bookmarks.yaml`, `custom.css`, `custom.js`) into `/home/roids01/homepage/config/`, keep your live `services.yaml` (or fill placeholders from `services.yaml.example`), and restart:

```bash
cp -a ~/homepage/config ~/homepage/config.bak.$(date +%Y%m%d-%H%M%S)
sudo docker restart homepage
```
