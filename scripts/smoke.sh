#!/bin/sh
set -eu
python - <<'PY'
import json
from urllib.request import urlopen
with urlopen('http://localhost:8000/health', timeout=8) as response:
    data=json.load(response)
assert data == {'status': 'ok', 'database': 'connected'}, data
print('SMOKE PASS: web app and database reachable')
PY
