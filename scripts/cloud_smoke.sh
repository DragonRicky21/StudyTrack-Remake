#!/usr/bin/env bash
set -euo pipefail
url="${1:?Usage: scripts/cloud_smoke.sh https://your-live-domain}"
body="$(curl --fail --silent --show-error --max-time 10 "${url%/}/health")"
python -c 'import json,sys; o=json.loads(sys.argv[1]); assert o=={"status":"ok","database":"connected"}, o; print("PASS cloud health: database connected")' "$body"
