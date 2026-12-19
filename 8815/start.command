#!/bin/zsh
set -eu
cd "${0:A:h}"
if [[ -z "${HAIKOU_8815_HOME:-}" ]]; then
  roots=("$HOME"/Downloads/Hainan-8815-Preview.*(N/))
  if (( ${#roots} != 1 )); then echo '请设置 HAIKOU_8815_HOME 指向已授权 8815 外部依赖目录。'; exit 1; fi
  export HAIKOU_8815_HOME="$roots[1]"
fi
exec /usr/bin/python3 -B bootstrap.py
