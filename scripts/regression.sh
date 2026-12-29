#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -v
python3 -m unittest reality.test_cognition scripts.test_pages -v
node --test genesis/test_forest.mjs scripts/test_transport.mjs genesis/test_horizon.mjs reality/test_cognition.mjs
node --check reality/native.cjs
node --check reality/patrol.cjs
node --check pages/bootstrap.js
node --check pages/launch.mjs
node --check pages/pilot.mjs
node --check reality/pilot-pages.cjs
node --check scripts/pilot_worker.mjs
node --check pages/sw.js
python3 8815/launch_icons.py --check-bundle --bundle 8815/bundle
python3 scripts/pages_audit.py
