#!/usr/bin/env bash
# rollback.sh — restore the newest Homepage config backup on skynet.
# Run this ON skynet:  ./rollback.sh
#
# Steps: find the newest config.bak-* folder, ask to confirm, move the current
# config aside to config.pre-rollback-YYYYmmdd-HHMMSS, restore the backup,
# and restart Homepage.
#
# The "pre-rollback" name is different on purpose, so running this script
# again still picks the newest install backup instead of undoing itself.
#
# Optional overrides (environment variables):
#   HOMEPAGE_CONFIG_DIR   live config folder (default: ~/skynet-stack/homepage/config)
#   HOMEPAGE_CONTAINER    container name     (default: homepage)
set -euo pipefail

CONFIG_DIR="${HOMEPAGE_CONFIG_DIR:-$HOME/skynet-stack/homepage/config}"
CONTAINER="${HOMEPAGE_CONTAINER:-homepage}"

# Run a docker command, using sudo if this user can't reach the docker daemon.
docker_cmd() {
  if docker info >/dev/null 2>&1; then
    docker "$@"
  else
    sudo docker "$@"
  fi
}

# Backups are named config.bak-YYYYmmdd-HHMMSS, so the last one in sorted
# order is the newest.
LATEST=""
for d in "${CONFIG_DIR}".bak-*; do
  [[ -d "$d" ]] && LATEST="$d"
done

if [[ -z "$LATEST" ]]; then
  echo "ERROR: no backups found matching ${CONFIG_DIR}.bak-*" >&2
  exit 1
fi

SAVE_DIR="${CONFIG_DIR}.pre-rollback-$(date +%Y%m%d-%H%M%S)"

echo "Live config      : $CONFIG_DIR"
echo "Restore from     : $LATEST"
echo "Current saved to : $SAVE_DIR"
echo "Container        : $CONTAINER"
read -r -p "Roll back to this backup? [y/N] " answer
if [[ ! "$answer" =~ ^[Yy]$ ]]; then
  echo "Cancelled. Nothing was changed."
  exit 0
fi

# Keep the current config so the rollback itself can be undone.
if [[ -d "$CONFIG_DIR" ]]; then
  mv "$CONFIG_DIR" "$SAVE_DIR"
  echo "Current config saved: $SAVE_DIR"
fi

cp -a "$LATEST" "$CONFIG_DIR"
echo "Restored: $LATEST -> $CONFIG_DIR"

echo "Restarting $CONTAINER..."
docker_cmd restart "$CONTAINER"

echo
echo "Done. Open http://skynet:3000 and hard-refresh (Ctrl+Shift+R)."
echo "To undo this rollback:"
echo "  rm -rf \"$CONFIG_DIR\" && mv \"$SAVE_DIR\" \"$CONFIG_DIR\" && docker restart $CONTAINER"
