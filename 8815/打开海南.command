#!/bin/zsh
set -eu
cd "${0:A:h}"
if /usr/sbin/lsof -nP -iTCP:8818 -sTCP:LISTEN >/dev/null; then echo '8818 已占用'; exit 1; fi
./start.command &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..180}; do
  kill -0 "$pid" || exit 1
  if curl --noproxy '*' -fsSI http://127.0.0.1:8818/ 2>/dev/null | grep -qi 'X-HO-Icons-SHA256: local-review-bootstrap'; then
    open -a Safari 'http://127.0.0.1:8818/index.html?localPlay=nanning&review=1&gov=0&adaptive=off'
    wait "$pid"
    exit
  fi
  sleep 1
done
exit 1
