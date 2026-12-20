#!/bin/zsh
set -eu
cd "${0:A:h}/../.."
export GENESIS_ROAD_SURFACE="${GENESIS_ROAD_SURFACE:-1}"
export GENESIS_PORT="${GENESIS_PORT:-8818}"
export HAIKOU_8815_STATE="${HAIKOU_8815_STATE:-$HOME/Library/Application Support/Hainan-Private-Preview/road-II/overlay-new}"
exec ./8815/start.command
