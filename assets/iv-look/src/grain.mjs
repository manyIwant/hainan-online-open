// One small picture of roughness that every surface near the player shares: how high, how worn, and which way it leans. Made here from numbers, no photograph and no foreign file.
// It repeats without a seam, and its smaller copies average out by themselves, so detail fades with distance and nothing flickers.
export function rough(n = 256, seed = 7) {
  let s = seed >>> 0; const rnd = () => (s = Math.imul(s ^ s >>> 15, 2246822519) + 0x9e3779b9 >>> 0) / 4294967296, smooth = t => t * t * (3 - 2 * t)
  const layer = cells => { const g = Float32Array.from({length: cells * cells}, rnd); return (x, y) => { const u = x / n * cells, v = y / n * cells, a = Math.floor(u), b = Math.floor(v), p = smooth(u - a), q = smooth(v - b), G = (i, j) => g[(j % cells) * cells + i % cells]; return (G(a, b) * (1 - p) + G(a + 1, b) * p) * (1 - q) + (G(a, b + 1) * (1 - p) + G(a + 1, b + 1) * p) * q } }
  const mixed = parts => { const L = parts.map(([c, w]) => [layer(c), w]), f = new Float32Array(n * n); let lo = 1e9, hi = -1e9; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { let v = 0; for (const [l, w] of L) v += l(x, y) * w; f[y * n + x] = v; lo = Math.min(lo, v); hi = Math.max(hi, v) } return f.map(v => (v - lo) / (hi - lo)) }
  const fine = mixed([[128, 1], [64, .8], [32, .35]]), worn = mixed([[4, 1], [8, .6], [16, .4], [48, .2]]), out = new Uint8Array(n * n * 4), at = (x, y) => fine[((y + n) % n) * n + (x + n) % n]
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const i = y * n + x, dx = at(x - 1, y) - at(x + 1, y), dy = at(x, y - 1) - at(x, y + 1); out.set([fine[i] * 255, worn[i] * 255, Math.max(0, Math.min(255, 127.5 + dx * 220)), Math.max(0, Math.min(255, 127.5 + dy * 220))], i * 4) }
  return {n, data: out}
}
export function makeGrain(T) {
  const {n, data} = rough(), t = new T.DataTexture(data, n, n, T.RGBAFormat); t.name = 'grain'; t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = 1008; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true
  return t
}
