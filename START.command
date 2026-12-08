#!/usr/bin/env bash
# Run from Finder or: bash START.command
set -euo pipefail
cd -- "$(dirname -- "$0")"
trap 'printf "\nStartup failed. Read the error above before trying another link.\n" >&2' ERR
for tool in python3 node npm; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. Install Python 3.11+ and Node.js 20+ first." >&2; exit 1; }
done
python3 -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
node -e 'if (+process.versions.node.split(".")[0] < 20) { console.error("Node.js 20+ required"); process.exit(1) }'
echo "[1/3] Preparing Python environment..."
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
if [[ ! -f .venv/medlink-requirements.txt ]] || ! cmp -s requirements.txt .venv/medlink-requirements.txt; then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/medlink-requirements.txt
fi
echo "[2/3] Installing and building frontend..."
if [[ ! -x frontend/node_modules/.bin/vite || ! -f frontend/node_modules/.medlink-lock ]] || ! cmp -s frontend/package-lock.json frontend/node_modules/.medlink-lock; then
  npm ci --prefix frontend --no-audit --no-fund
  cp frontend/package-lock.json frontend/node_modules/.medlink-lock
fi
npm run build --prefix frontend
echo "[3/3] Launching the full application..."
exec .venv/bin/python -m scripts.start_local "$@"
