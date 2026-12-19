#!/bin/zsh
set -eu
cd "${0:A:h}/../.."
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ ! -f node_modules/three/build/three.module.js ]]; then npm ci --ignore-scripts; fi
if [[ ! -f app/independence/node_modules/@dimforge/rapier3d-compat/dist/rapier.mjs ]]; then npm --prefix app/independence ci --ignore-scripts; fi
node --input-type=module <<'JS'
import {startServer} from './tools/serve_aurora.mjs'
import {spawn} from 'node:child_process'
const srv=await startServer(0)
const url='http://127.0.0.1:'+srv.address().port+'/app/independence/index.html'
console.log(url+'   按 Control+C 结束试玩')
spawn('open',[url])
JS
