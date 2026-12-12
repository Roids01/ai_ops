#!/usr/bin/env bash
# verify.sh — offline checks for the Homepage config in ./homepage.
# Run from anywhere:  ./verify.sh
#
# Checks:
#   1. Every *.yaml file in ./homepage loads with Python's yaml module.
#   2. custom.js passes `node --check`.
#   3. Every url / href / field / key / siteMonitor value in the original
#      snapshot still appears, unchanged, in ./homepage (same file, same
#      number of times).
#
# Optional override:
#   SNAPSHOT_DIR   snapshot to compare against (default: <repo>/snapshots/homepage)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOMEPAGE_DIR="$SCRIPT_DIR/homepage"
SNAPSHOT_DIR="${SNAPSHOT_DIR:-$SCRIPT_DIR/../../snapshots/homepage}"

FAILED=0
pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; FAILED=1; }

# --- 1 + 3: YAML load and protected values (one Python run) ---
if ! command -v python3 >/dev/null 2>&1; then
  fail "python3 not found"
else
  python3 - "$HOMEPAGE_DIR" "$SNAPSHOT_DIR" <<'PY' || FAILED=1
import json, os, sys
from collections import Counter

try:
    import yaml
except ImportError:
    print("FAIL  Python yaml module not installed (try: sudo apt install python3-yaml)")
    sys.exit(1)

homepage_dir, snapshot_dir = sys.argv[1], sys.argv[2]
PROTECTED = {"url", "href", "field", "key", "siteMonitor"}
ok = True

def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)

def protected_values(node, out):
    """Collect (key, value) pairs for protected keys anywhere in the tree."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in PROTECTED:
                # json.dumps so nested values (e.g. field: {data: {...}}) compare cleanly
                out[(k, json.dumps(v, sort_keys=True, ensure_ascii=False))] += 1
            protected_values(v, out)
    elif isinstance(node, list):
        for item in node:
            protected_values(item, out)
    return out

# 1. Every YAML file in homepage/ must load.
loaded = {}
for name in sorted(os.listdir(homepage_dir)):
    if not name.endswith((".yaml", ".yml")):
        continue
    try:
        loaded[name] = load(os.path.join(homepage_dir, name))
        print(f"PASS  YAML loads: {name}")
    except Exception as exc:
        ok = False
        print(f"FAIL  YAML error in {name}: {exc}")

# 3. Protected values from the snapshot must still be present.
if not os.path.isdir(snapshot_dir):
    ok = False
    print(f"FAIL  snapshot folder not found: {snapshot_dir} (set SNAPSHOT_DIR)")
else:
    for name in sorted(os.listdir(snapshot_dir)):
        if not name.endswith((".yaml", ".yml")):
            continue
        before = protected_values(load(os.path.join(snapshot_dir, name)), Counter())
        if not before:
            continue
        if name not in loaded:
            ok = False
            print(f"FAIL  {name} is missing or failed to load in homepage/")
            continue
        after = protected_values(loaded[name], Counter())
        missing = before - after  # values lost or changed
        if missing:
            ok = False
            for (k, v), n in sorted(missing.items()):
                print(f"FAIL  {name}: {k}: {v} missing ({n}x)")
        else:
            print(f"PASS  {name}: all {sum(before.values())} url/href/field/key/siteMonitor values unchanged")

sys.exit(0 if ok else 1)
PY
fi

# --- 2: JavaScript syntax ---
if ! command -v node >/dev/null 2>&1; then
  fail "node not found (needed for custom.js check)"
elif node --check "$HOMEPAGE_DIR/custom.js"; then
  pass "custom.js syntax (node --check)"
else
  fail "custom.js syntax (node --check)"
fi

echo
if [[ $FAILED -eq 0 ]]; then
  echo "All checks passed."
else
  echo "Some checks FAILED."
fi
exit $FAILED
