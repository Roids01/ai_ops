#!/usr/bin/env bash
# install.sh — copy the polished Homepage config onto skynet.
# Run this ON skynet from the project folder:  ./install.sh [--dry-run]
#
# Steps: back up the live config, copy in the config files from ./homepage,
# restart the Homepage container, show its last 30 log lines, and print
# how to roll back.
#
# Optional overrides (environment variables):
#   HOMEPAGE_CONFIG_DIR   live config folder (default: ~/skynet-stack/homepage/config)
#   HOMEPAGE_CONTAINER    container name     (default: homepage)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$SCRIPT_DIR/homepage"
CONFIG_DIR="${HOMEPAGE_CONFIG_DIR:-$HOME/skynet-stack/homepage/config}"
CONTAINER="${HOMEPAGE_CONTAINER:-homepage}"

# Only these files are copied. Anything else in the live folder (logs,
# icons, etc.) is left alone.
CONFIG_FILES=(
  settings.yaml services.yaml widgets.yaml bookmarks.yaml
  docker.yaml kubernetes.yaml proxmox.yaml
  custom.css custom.js
)

DRY_RUN=0
case "${1:-}" in
  "") ;;
  --dry-run|-n) DRY_RUN=1 ;;
  -h|--help) echo "Usage: $0 [--dry-run]"; exit 0 ;;
  *) echo "Unknown option: $1" >&2; echo "Usage: $0 [--dry-run]" >&2; exit 2 ;;
esac

# Run a docker command, using sudo if this user can't reach the docker daemon.
docker_cmd() {
  if docker info >/dev/null 2>&1; then
    docker "$@"
  else
    sudo docker "$@"
  fi
}

# Same timestamp naming as v1: config.bak-YYYYmmdd-HHMMSS
BACKUP_DIR="${CONFIG_DIR}.bak-$(date +%Y%m%d-%H%M%S)"

# Sanity checks before touching anything.
if [[ ! -d "$SRC_DIR" ]]; then
  echo "ERROR: source folder not found: $SRC_DIR" >&2
  exit 1
fi
for f in "${CONFIG_FILES[@]}"; do
  if [[ ! -f "$SRC_DIR/$f" ]]; then
    echo "ERROR: missing source file: $SRC_DIR/$f" >&2
    exit 1
  fi
done
if [[ ! -d "$CONFIG_DIR" ]]; then
  echo "ERROR: live config folder not found: $CONFIG_DIR" >&2
  echo "Set HOMEPAGE_CONFIG_DIR if it lives somewhere else." >&2
  exit 1
fi

echo "Live config : $CONFIG_DIR"
echo "Backup to   : $BACKUP_DIR"
echo "Container   : $CONTAINER"
echo "Files to copy from $SRC_DIR:"
for f in "${CONFIG_FILES[@]}"; do
  echo "  $f -> $CONFIG_DIR/$f"
done

if [[ $DRY_RUN -eq 1 ]]; then
  echo
  echo "DRY RUN: nothing was changed."
  echo "Would run: cp -a \"$CONFIG_DIR\" \"$BACKUP_DIR\""
  echo "Would run: docker restart $CONTAINER   (sudo fallback)"
  echo "Would run: docker logs --tail 30 $CONTAINER"
  exit 0
fi

echo
echo "Backing up..."
cp -a "$CONFIG_DIR" "$BACKUP_DIR"
echo "Backup saved: $BACKUP_DIR"

echo "Copying config files..."
for f in "${CONFIG_FILES[@]}"; do
  cp "$SRC_DIR/$f" "$CONFIG_DIR/$f"
done

echo "Restarting $CONTAINER..."
docker_cmd restart "$CONTAINER"

# Give the container a moment to start before reading its logs.
sleep 3
echo
echo "---- last 30 log lines ($CONTAINER) ----"
docker_cmd logs --tail 30 "$CONTAINER" 2>&1 || true
echo "----------------------------------------"

echo
echo "Done. Open http://skynet:3000 and hard-refresh (Ctrl+Shift+R)."
echo
echo "To roll back:"
echo "  $SCRIPT_DIR/rollback.sh"
echo "or by hand:"
echo "  rm -rf \"$CONFIG_DIR\" && cp -a \"$BACKUP_DIR\" \"$CONFIG_DIR\" && docker restart $CONTAINER"
