// Instance buffers belong to a pool. Geometry, materials and textures belong
// to a species and survive travel. Never dispose a mesh from a live draw list.
let deviceQueue, nextID = 1, retired = [], idleGeneration = 0
function retire(mesh) {
  group.remove(mesh)
  retired.push(mesh)
  if (retired.length !== 1) return
  requestAnimationFrame(() => {
    const batch = retired
    retired = []
    const done = () => { for (const m of batch) m.dispose() }
    if (deviceQueue?.onSubmittedWorkDone) deviceQueue.onSubmittedWorkDone().then(done, done)
    else requestAnimationFrame(done)
  })
}

function retier(cam, focal) {
  const t0 = performance.now()
  const near = [], want = new Map()
  for (const p of pools.values()) {
    p.n = 0
    p.first = p.cap
    p.end = 0
    p.close = false
  }
  // Preserve the original tier thresholds and cap. Reuse scratch arrays and
  // update the selected record directly when the near cap is exceeded.
  for (const rec of cells.values()) {
    const {pos,n} = rec.plan, kind = NKIND[rec.kind] || 'broad'
    for (let i = 0; i < n; i++) {
      const dx = pos[i*4] - cam.x, dy = pos[i*4+1] - cam.y, dz = pos[i*4+2] - cam.z
      const d = Math.sqrt(dx*dx + dy*dy + dz*dz)
      const q = tierOf(d, pos[i*4+3], kind, cfg.lod, focal)
      rec.tr[i] = q
      if (q === NEAR) near.push([d, rec, i])
    }
  }
  if (near.length > cfg.lod.near_cap) {
    near.sort((a,b) => a[0]-b[0])
    for (let j = cfg.lod.near_cap; j < near.length; j++) {
      const [,rec,i] = near[j]
      rec.tr[i] = MID
    }
  }
  for (const rec of cells.values()) {
    for (let i = 0; i < rec.tr.length; i++) {
      const q = rec.tr[i]
      if (q === HIDDEN) continue
      const key = rec.poolKeys[i][q]
      want.set(key, (want.get(key) || 0) + 1)
    }
  }
  for (const [key,n] of want) {
    if (!models[key]) { loadSpecies(key.split('|')[0]); continue }
    const p = pool(key)
    ensure(p,n)
    p.used = t0
  }

  let fallback = 0
  for (const [cell,rec] of cells) {
    const {tr,poolKeys,plan:{m,pos}} = rec
    // Handoff is atomic per cell. A failed or pending decode leaves the
    // native matrices in place. Never duplicate the ready half of a cell.
    let ready = true, visible = 0
    for (let i = 0; i < tr.length; i++) {
      if (tr[i] === HIDDEN) continue
      visible++
      if (!pools.get(poolKeys[i][tr[i]])?.ready) ready = false
    }
    if (rec.hidden !== ready) setScale(cell, rec, ready)
    if (!ready) { fallback += visible; continue }
    for (let i = 0; i < tr.length; i++) {
      const q = tr[i]
      if (q === HIDDEN) continue
      const p = pools.get(poolKeys[i][q]), slot = p.n++
      // A plan matrix is immutable. Upload only the contiguous range covering
      // changed owners, including after cell reuse and capacity growth.
      if (p.owners[slot] !== rec.ids + i) {
        p.owners[slot] = rec.ids + i
        p.mesh.instanceMatrix.array.set(m.subarray(i*16,i*16+16), slot*16)
        p.first = Math.min(p.first,slot)
        p.end = slot+1
      }
      if (q === MID && !p.close) {
        const dx = pos[i*4]-cam.x, dz = pos[i*4+2]-cam.z
        const radius = p.mesh.castShadow ? 96 : 84
        p.close = dx*dx + dz*dz <= radius*radius
      }
    }
  }
  let drawn = 0, trees = 0, shadows = 0, uploads = 0
  const byTier = [0,0,0], treesByTier = [0,0,0]
  for (const [key,p] of pools) {
    if (!p.n && t0 - p.used > 90000) {
      retire(p.mesh)
      pools.delete(key)
      continue
    }
    p.mesh.count = p.n
    p.mesh.castShadow = p.lod === NEAR || (p.lod === MID && p.close)
    if (p.mesh.castShadow) shadows += p.n
    trees += p.n
    drawn += p.n*p.model.tris
    byTier[p.lod] += p.n*p.model.tris
    treesByTier[p.lod] += p.n
    if (p.end > p.first) {
      const attr = p.mesh.instanceMatrix
      attr.clearUpdateRanges?.()
      attr.addUpdateRange?.(p.first*16, (p.end-p.first)*16)
      attr.needsUpdate = true
      uploads += p.end-p.first
    }
  }
  lastRun = {ms: +(performance.now()-t0).toFixed(2), drawn, trees, byTier, treesByTier, fallback, shadows, uploads}
}
