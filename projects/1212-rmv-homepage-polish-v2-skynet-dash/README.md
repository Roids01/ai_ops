# Homepage Polish v2 (skynet dashboard)

## What this is

A cleaned-up config for the Homepage dashboard on skynet (`http://skynet:3000`).
It splits the page into three tabs, so anyone in the house can check things from a phone
in a few seconds:

- **Commute**: MBTA boards (Commute and Stations). Opens first.
- **Ops**: skynet and skynetjr health, Pi-hole, and live status from Uptime Kuma.
- **Garden**: plant shelf and hydro sensors.

Every card gets the same Cyber Dragon x Momus look. See `CHANGES.md` for exactly what
changed and the steps you still need to do by hand.

## Files

| File | What it does |
|---|---|
| `homepage/` | The full Homepage config folder. Started as a copy of `snapshots/homepage/`; only `settings.yaml`, `services.yaml`, `custom.css` and `custom.js` were edited. |
| `install.sh` | Run on skynet. Backs up the live config, copies in the new files, restarts Homepage. |
| `rollback.sh` | Run on skynet. Puts back the newest backup made by `install.sh`. |
| `verify.sh` | Offline checks. Safe to run anywhere. |
| `.env.example` | The environment variables Homepage needs, with placeholder values. |
| `CHANGES.md` | What changed on each tab and card, plus the "Do by hand" list. |

## Verify

Run this on skynetjr from this folder (inside the `ai_ops` repo):

```bash
./verify.sh
```

It checks that:

1. every YAML file in `homepage/` loads (needs Python's `yaml` module: `sudo apt install python3-yaml`);
2. `custom.js` has no syntax errors (`node --check`);
3. every `url`, `href`, `field`, `key` and `siteMonitor` value from `snapshots/homepage/`
   still appears, unchanged, in `homepage/`.

It ends with `All checks passed.` or `Some checks FAILED.` Check 3 needs the snapshot
folder, so run it inside the repo, or point `SNAPSHOT_DIR` at a copy of the snapshot.

## Install

1. Copy this whole folder to skynet (it needs `homepage/` next to `install.sh`).
2. On skynet, from this folder, do a dry run first. It prints the backup path and the
   files it would copy, and changes nothing:
   ```bash
   ./install.sh --dry-run
   ```
3. Then install for real:
   ```bash
   ./install.sh
   ```
   This:
   - copies the live config folder `~/skynet-stack/homepage/config` to
     `~/skynet-stack/homepage/config.bak-YYYYmmdd-HHMMSS`;
   - copies these files from `homepage/` into the live folder: `settings.yaml`,
     `services.yaml`, `widgets.yaml`, `bookmarks.yaml`, `docker.yaml`,
     `kubernetes.yaml`, `proxmox.yaml`, `custom.css`, `custom.js` (nothing else in the
     live folder is touched);
   - runs `docker restart homepage` (with `sudo` if your user can't reach Docker);
   - shows the last 30 log lines and prints how to roll back.
4. Set `HOMEPAGE_VAR_UPTIME_KUMA_SLUG` on skynet (see below and `CHANGES.md`).
5. Open `http://skynet:3000` and hard-refresh (Ctrl+Shift+R).

## Roll back

On skynet, from this folder:

```bash
./rollback.sh
```

What it does, step by step:

1. Finds the newest `~/skynet-stack/homepage/config.bak-*` folder (the backup made by
   the most recent `install.sh` run). If there is none, it stops with an error.
2. Shows the backup it will restore and asks `Roll back to this backup? [y/N]`.
   Anything other than `y` cancels and changes nothing.
3. Moves the current config folder aside to
   `~/skynet-stack/homepage/config.pre-rollback-YYYYmmdd-HHMMSS`, so the rollback can
   be undone. (This name is different on purpose, so running `rollback.sh` again still
   picks the install backup.)
4. Copies the backup folder back to `~/skynet-stack/homepage/config`.
5. Runs `docker restart homepage` (with `sudo` if needed).
6. Prints the command to undo the rollback.

Then hard-refresh the page (Ctrl+Shift+R).

The backup is the whole config folder, so the rollback puts back every file in it, not
only the nine that `install.sh` copies.

## Environment variables

### Used by Homepage (`services.yaml`)

Set these in the Homepage container's environment on skynet (for example the `.env` file
your docker compose file uses). Copy `.env.example` as a starting point and never commit
the real values. After adding or changing one, re-create the container
(`docker compose up -d homepage`); a plain `docker restart` does not pick up new values.

| Variable | Used by | What to put in it |
|---|---|---|
| `HOMEPAGE_VAR_PIHOLE_KEY` | Pi-hole card | Pi-hole v6 app password (Pi-hole admin > Settings > Web interface / API). Already used by the live config. |
| `HOMEPAGE_VAR_PORTAINER_KEY` | Portainer card | Portainer access token (Portainer > My account > Access tokens). Already used by the live config. |
| `HOMEPAGE_VAR_UPTIME_KUMA_SLUG` | Uptime Kuma card | **New.** Slug of your Uptime Kuma status page: the part after `/status/` in its address. Not a secret, but it must match a real status page. |

### Optional script settings

You only need these if your setup differs from the defaults.

| Variable | Used by | Default |
|---|---|---|
| `HOMEPAGE_CONFIG_DIR` | `install.sh`, `rollback.sh` | `~/skynet-stack/homepage/config` |
| `HOMEPAGE_CONTAINER` | `install.sh`, `rollback.sh` | `homepage` |
| `SNAPSHOT_DIR` | `verify.sh` | `../../snapshots/homepage` (relative to this folder) |

Example: `HOMEPAGE_CONTAINER=homepage2 ./install.sh --dry-run`
