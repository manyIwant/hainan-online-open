// The city is drawn in tiles of one square kilometre, whole or not at all: standing in one, all of its ground and buildings go to the graphics card, also what lies behind
// the player. Here the triangles of a big tile are put in order of place once, in small slices over a few frames, and from then on only the squares in view are drawn.
// The same triangles with the same corners in the same picture; nothing is simplified. Works on any batch the client marks as a static one.
const hilbert = (n, x, y) => { let d = 0; for (let s = n >> 1; s > 0; s >>= 1) { const rx = (x & s) > 0 ? 1 : 0, ry = (y & s) > 0 ? 1 : 0; d += s * s * ((3 * rx) ^ ry); if (!ry) { if (rx) { x = s - 1 - x; y = s - 1 - y } [x, y] = [y, x] } } return d }
/** Order of the squares of an n by n grid along a curve that keeps neighbours together, so that what is in view falls into few runs. */
export function route(n) { let p = 1; while (p < n) p <<= 1; const q = []; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) q.push([hilbert(p, x, y), y * n + x]); q.sort((a, b) => a[0] - b[0]); const r = new Uint16Array(n * n); q.forEach((e, i) => { r[e[1]] = i }); return r }
const LIVE = 12 << 20                                                                         // smaller pages may be packed again by the client in the background; those are left alone
export function makeCells(T, {big = 9000, goal = 3000, most = 14, slice = 1.2, gap = 160} = {}) {
  const tables = new WeakMap(), queue = [], stats = {sorted: 0, waiting: 0, ms: 0, worst: 0, dropped: 0}, planes = new Float64Array(20), kept = new WeakMap(); let on = true
  const heavy = page => { const G = page.geometry, I = G.index; if (!I) return false; let v = 0, i = 0; for (const q of page._geometryInfo) if (q.active) { v += q.reservedVertexCount; i += q.reservedIndexCount } let b = 0; for (const a of Object.values(G.attributes)) b += a.itemSize * a.array.BYTES_PER_ELEMENT; return v * b + i * I.array.BYTES_PER_ELEMENT > LIVE }
  // a slot of a page can be given to another tile, or moved: a few corners tell whether it still holds what was sorted
  const mark = (page, q) => { const X = page.geometry.index.array, P = page.geometry.attributes.position.array; let h = q.indexCount * 31 + q.vertexCount; for (let k = 0; k < 12; k++) { const v = X[q.indexStart + Math.floor((q.indexCount - 1) * k / 11)]; h = (h * 33 + (v - q.vertexStart) + P[v * 3] * 7 + P[v * 3 + 2] * 13) % 2147483647 } return h }
  const begin = (page, id, q) => {
    const P = page.geometry.attributes.position, box = page.getBoundingBoxAt(id, new T.Box3())
    if (!box || P.isInterleavedBufferAttribute || P.itemSize !== 3 || !(P.array instanceof Float32Array)) return null
    const tris = q.indexCount / 3, n = Math.max(2, Math.min(most, Math.ceil(Math.sqrt(tris / goal)))), w = Math.max(box.max.x - box.min.x, 1), d = Math.max(box.max.z - box.min.z, 1)
    return {page, id, n, way: route(n), x0: box.min.x, z0: box.min.z, kx: n / w, kz: n / d, start: q.indexStart, count: q.indexCount, X: page.geometry.index.array, P: P.array, mark: mark(page, q), cell: new Uint16Array(tris), size: new Uint32Array(n * n + 1), at: 0, step: 0}
  }
  const work = (j, until) => {
    const {X, P, cell, start, n, way, size} = j, tris = j.count / 3
    if (j.step === 0) { while (j.at < tris) { const e = Math.min(tris, j.at + 4096); for (let t = j.at; t < e; t++) { const i = start + t * 3, a = X[i] * 3, b = X[i + 1] * 3, c = X[i + 2] * 3, x = ((P[a] + P[b] + P[c]) / 3 - j.x0) * j.kx, z = ((P[a + 2] + P[b + 2] + P[c + 2]) / 3 - j.z0) * j.kz, k = way[Math.max(0, Math.min(n - 1, z | 0)) * n + Math.max(0, Math.min(n - 1, x | 0))]; cell[t] = k; size[k + 1]++ } j.at = e; if (performance.now() > until) return false }
      for (let k = 1; k <= n * n; k++) size[k] += size[k - 1]; j.next = size.slice(); j.out = new X.constructor(j.count); j.box = new Float32Array(n * n * 6); for (let k = 0; k < n * n; k++) j.box.set([1e9, 1e9, 1e9, -1e9, -1e9, -1e9], k * 6); j.step = 1; j.at = 0 }
    while (j.at < tris) { const e = Math.min(tris, j.at + 4096), B = j.box, O = j.out; for (let t = j.at; t < e; t++) { const k = cell[t], b = k * 6, o = j.next[k]++ * 3; for (let q = 0; q < 3; q++) { const v = X[start + t * 3 + q], p = v * 3, x = P[p], y = P[p + 1], z = P[p + 2]; O[o + q] = v; if (x < B[b]) B[b] = x; if (y < B[b + 1]) B[b + 1] = y; if (z < B[b + 2]) B[b + 2] = z; if (x > B[b + 3]) B[b + 3] = x; if (y > B[b + 4]) B[b + 4] = y; if (z > B[b + 5]) B[b + 5] = z } } j.at = e; if (performance.now() > until) return false }
    return true
  }
  const commit = j => {
    const {page, id} = j, q = page._geometryInfo[id], G = page.geometry; if (!q?.active || G.index.array !== j.X || G.attributes.position.array !== j.P || q.indexStart !== j.start || q.indexCount !== j.count || mark(page, q) !== j.mark) { stats.dropped++; return false }
    j.X.set(j.out, j.start); G.index.addUpdateRange(j.start, j.count); G.index.needsUpdate = true; page.cameraBlocks?.delete(id)
    tables.get(page).set(id, {start: j.start, count: j.count, mark: mark(page, q), size: j.size, box: j.box, n: j.n * j.n}); stats.sorted++; return true
  }
  const drop = j => { tables.get(j.page)?.delete(j.id) }
  /** Called once a frame before anything is drawn. */
  function tick(budget = slice) {
    const t0 = performance.now(); let did = false
    while (queue.length && performance.now() - t0 < budget) { const j = queue[0]; did = true; try { if (j.page.geometry.index?.array !== j.X) { queue.shift(); drop(j); stats.dropped++; continue } if (!work(j, t0 + budget)) break; queue.shift(); if (!commit(j)) drop(j); break } catch (e) { queue.shift(); drop(j); console.warn('cells', e) } }
    stats.waiting = queue.length; if (did) { const ms = performance.now() - t0; stats.ms += ms; stats.worst = Math.max(stats.worst, ms) }
  }
  const M = new Float64Array(16)
  function eyes(page, camera) {                                                                 // six planes of the view, in the page's own coordinates
    const p = camera.projectionMatrix.elements, v = camera.matrixWorldInverse.elements, w = page.matrixWorld.elements, A = M, vw = eyes.t ??= new Float64Array(16)
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) vw[c * 4 + r] = v[r] * w[c * 4] + v[4 + r] * w[c * 4 + 1] + v[8 + r] * w[c * 4 + 2] + v[12 + r] * w[c * 4 + 3]
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) A[c * 4 + r] = p[r] * vw[c * 4] + p[4 + r] * vw[c * 4 + 1] + p[8 + r] * vw[c * 4 + 2] + p[12 + r] * vw[c * 4 + 3]
    // left, right, bottom, top, and the side towards the viewer; the far side is left to the client
    const put = (k, a, s) => { for (let c = 0; c < 4; c++) planes[k * 4 + c] = A[c * 4 + 3] + s * A[c * 4 + a] }; put(0, 0, 1); put(1, 0, -1); put(2, 1, 1); put(3, 1, -1); for (let c = 0; c < 4; c++) planes[16 + c] = camera.isPerspectiveCamera ? A[c * 4 + 3] : 0; if (!camera.isPerspectiveCamera) planes[19] = 1
  }
  // the mirror of the water draws only the strip where water is; the client hands over the sides of that strip in world coordinates
  function strip(page, frustum) { const w = page.matrixWorld.elements; for (let k = 0; k < 5; k++) { const q = frustum.planes[k], n = q.normal, d = q.constant; for (let c = 0; c < 4; c++) planes[k * 4 + c] = w[c * 4] * n.x + w[c * 4 + 1] * n.y + w[c * 4 + 2] * n.z + (c === 3 ? d : 0) } }
  const seen = (B, b) => { for (let k = 0; k < 20; k += 4) { const x = planes[k], y = planes[k + 1], z = planes[k + 2]; if (x * (x > 0 ? B[b + 3] : B[b]) + y * (y > 0 ? B[b + 4] : B[b + 1]) + z * (z > 0 ? B[b + 5] : B[b + 2]) + planes[k + 3] < 0) return false } return true }
  /** Called by the client's batch after it has listed the tiles in view, before it sorts and joins them. */
  function split(page, camera, mode) {
    if (!on || mode !== 'merged' || camera.isArrayCamera || !page._mergedDrawCount || !page.geometry.index || !page.geometry.userData.staticBatchFrame || !page.perObjectFrustumCulled) return
    const info = page._geometryInfo; let any = false; for (const q of info) if (q.active && q.indexCount / 3 >= big) { any = true; break } if (!any) return
    let T = tables.get(page); if (!T) { if (!heavy(page)) return; tables.set(page, T = new Map()) }
    const by = page._multiDrawBytesPerElement, n = page._mergedDrawCount, S = page._mergedDrawStarts, C = page._mergedDrawCounts, U = page._mergedDrawInstanceCounts, out = kept.get(page) ?? []; out.length = 0; let ready = false
    for (let m = 0; m < n; m++) {
      const s = S[m] / by; let id = -1; if (C[m] / 3 >= big && U[m] === 1) for (let k = 0; k < info.length; k++) if (info[k].active && info[k].indexStart === s && info[k].indexCount === C[m]) { id = k; break }
      if (id < 0) { out.push(S[m], C[m], U[m]); continue }
      let e = T.get(id); const q = info[id]
      if (e && e.box && (e.start !== q.indexStart || e.count !== q.indexCount || e.mark !== mark(page, q))) { T.delete(id); e = undefined }
      if (!e) { const j = begin(page, id, q); T.set(id, {}); if (j) queue.push(j); out.push(S[m], C[m], U[m]); continue }
      if (!e.box) { out.push(S[m], C[m], U[m]); continue }
      if (!ready) { const f = camera.userData.planarCull?.frustum; f?.planes?.length >= 5 ? strip(page, f) : eyes(page, camera); ready = true }
      let a = -1, b = -1; for (let k = 0; k < e.n; k++) { const f = e.size[k], g = e.size[k + 1]; if (f === g || !seen(e.box, k * 6)) continue; if (a >= 0 && f - b <= gap) { b = g; continue } if (a >= 0) out.push((s + a * 3) * by, (b - a) * 3, 1); a = f; b = g } if (a >= 0) out.push((s + a * 3) * by, (b - a) * 3, 1)
    }
    kept.set(page, out); const c = out.length / 3; if (c > S.length) { const z = Math.ceil(c * 1.5); page._mergedDrawStarts = new Int32Array(z); page._mergedDrawCounts = new Int32Array(z); page._mergedDrawInstanceCounts = new Int32Array(z) }
    for (let m = 0; m < c; m++) { page._mergedDrawStarts[m] = out[m * 3]; page._mergedDrawCounts[m] = out[m * 3 + 1]; page._mergedDrawInstanceCounts[m] = out[m * 3 + 2] } page._mergedDrawCount = c
  }
  return {split, tick, stats, get on() { return on }, set on(v) { on = v }, _work: work, _begin: begin, _seen: (B, b, p) => { planes.set(p); return seen(B, b) }}
}
