// Loaded by the page before the game's own program. ?own=0 leaves the game exactly as it was; ?fronts=0 keeps the walls it came with, ?fronts=A shows the fresh painted look instead of B, twenty summers later.
import T from './three-host.mjs'
import {install} from './index.mjs'
const q = new URLSearchParams(location.search), f = q.get('fronts'), look = f === '0' ? null : f === 'A' ? 'clean' : 'lived'
if (q.get('own') !== '0') install(T, {unseen: false, look, from: {clean: 'iv/looks/clean/walls/', lived: ''}[look] ?? 'iv/looks/original/walls/'})
