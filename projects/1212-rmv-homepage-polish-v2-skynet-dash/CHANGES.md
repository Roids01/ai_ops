# Homepage Polish v2: what changed

This compares `homepage/` with the original snapshot in `snapshots/homepage/`.
Only four files changed: `settings.yaml`, `services.yaml`, `custom.css` and `custom.js`.
No group or card was renamed, and every URL, IP, `field` and `key` is the same as before.

## Tabs

| Before (v1) | After (v2) |
|---|---|
| **Daily**: Commute, Stations, Garden | **Commute**: Commute, Stations |
| **Skynet**: skynet | **Ops**: skynet, skynetjr |
| skynetjr had no tab | **Garden**: Garden |

- Commute is still the first tab, so it opens by default on a phone.
- skynetjr now lives on the Ops tab instead of being left without a tab.
- The reserved **Intel Watch** slot (for Momus) is still there, commented out, in both
  `settings.yaml` (under Ops) and `services.yaml`.
- `custom.js`: the tab list in `tabs()` changed from `Daily, Skynet` to
  `Commute, Ops, Garden`, so the highlighted active tab still works. It also skips
  group headings, because "Commute" and "Garden" are both a tab name and a group name.

## Commute tab

| Card | What changed |
|---|---|
| Chelsea ⇄ Brigham Circle | Icon is now cyan (`mdi-bus-clock-#00e5ff`). Layout: 2 cards per row. |
| Commuter Rail | Icon is now cyan (`mdi-train-#00e5ff`). Layout: 2 cards per row. |
| My Stations | Icon is now cyan (`mdi-subway-variant-#00e5ff`). Full width (1 per row). |

The MBTA boards (colored times, line dots) from v1 are unchanged.

## Ops tab

| Card | What changed |
|---|---|
| Pi-hole | Nothing. The widget (version 6, `HOMEPAGE_VAR_PIHOLE_KEY`) is kept as is. |
| Uptime Kuma | **New live widget** (`type: uptimekuma`, `http://skynet:3001`, slug from `HOMEPAGE_VAR_UPTIME_KUMA_SLUG`). Shows sites up/down and uptime. |
| ntfy, Portainer, Glances | Nothing, apart from the shared look below. |
| skynetjr, skynetjr CPU, skynetjr Memory, skynetjr Temp, Ollama | Moved onto the Ops tab. Nothing else changed. |

Both skynet and skynetjr rows show 5 cards across.

## Garden tab

| Card | What changed |
|---|---|
| Air & Light | Moved to its own tab. Icon is now cyan (`mdi-sprout-#00e5ff`). |
| Hydro & Peppers | Moved to its own tab. Icon is now cyan (`mdi-water-thermometer-#00e5ff`). |

The green / amber / red value colors from v1 are unchanged. 2 cards per row.

## One look on every tab (`custom.css`)

A new block between `skynet-polish v2 BEGIN` and `skynet-polish v2 END`. The v1 block is untouched.

- Every card has the same minimum height and padding.
- Every icon (brand PNGs and `mdi-` icons) is the same size with the same cyan glow.
- Every section header has the same spacing and a small cyan bar in front.
- The active tab gets a gold Momus underline. Gold is used nowhere else.
- On screens 640px wide or less (phones), everything stacks into one column with no sideways scrolling.

`settings.yaml` keeps `cardStyle`, `useEqualHeights` and `headerStyle` as they were, and adds
`style: row` plus a column count for each group so cards line up.

## Do by hand

These steps can't be done from the files in this folder.

1. **Create the Uptime Kuma status page.** Open `http://skynet:3001`, go to
   *Status Pages*, add a page and add the monitors you want to see. Note its slug
   (the part after `/status/` in the page's address).
2. **Set the slug on skynet.** Add `HOMEPAGE_VAR_UPTIME_KUMA_SLUG=<your-slug>` to the
   environment of the Homepage container (the `.env` file or `environment:` list your
   docker compose file uses for Homepage). Use `.env.example` in this folder as a guide.
   Never commit the real `.env`.
3. **Restart the container.** `install.sh` already runs `docker restart homepage`, which
   is enough for the config files. A new environment variable is only picked up when the
   container is re-created, so after step 2 run `docker compose up -d homepage` from the
   folder with skynet's compose file (add `sudo` if needed).
4. **Hard refresh.** Open `http://skynet:3000` and press Ctrl+Shift+R (on a phone, reload
   the page or clear the site's cache) so the new CSS and JS load.
5. **Decide about the tailnet IPs.** `services.yaml` still contains the Tailscale
   (`100.x.x.x`) addresses from the snapshot, used by the MBTA cards and the skynetjr
   cards. They were copied exactly so nothing breaks. `AGENTS.md` asks us not to commit
   tailnet IPs. Decide whether to keep them, or swap them for hostnames (for example
   `skynetjr`) after checking those names resolve from inside the Homepage container.
