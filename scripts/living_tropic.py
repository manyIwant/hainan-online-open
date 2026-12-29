"""Apply the second flora pass after v_streets.patch_flora."""
from pathlib import Path


def transform(src: str) -> str:
    def once(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError('Unrecognized first-pass flora: ' + old[:64])
        src = src.replace(old, new)

    if 'function requestScene()' not in src:
        raise ValueError('First-pass scene lifecycle is required')
    # A GLB uses the same material index on several variants and LODs.
    once('function material(g, mi) {', '''function material(g, mi) {
  g.mats ??= new Map()
  if (g.mats.has(mi)) return g.mats.get(mi)''')
    once("m.name = 'flora ' + name", "m.name = 'flora ' + name; g.mats.set(mi, m)")
    once(".catch(e => console.error('flora: model', key, e))", """.catch(e => {
    console.warn('flora: keeping native trees', key, e)
    setTimeout(() => { loading.delete(key); dirty = true }, 30000)
  })""")
    once('if (p.mesh) { group.remove(p.mesh); p.mesh.dispose() }', '''if (p.mesh) retire(p.mesh)
  p.owners = new Float64Array(cap)
  // onBeforeRender runs after scene traversal. This mesh joins the next list.
  p.ready = false
  requestAnimationFrame(() => { if (p.mesh === mesh) { p.ready = true; dirty = true } })''')
    once('group.removeFromParent()', '''group.removeFromParent()
    const idle = ++idleGeneration
    setTimeout(() => {
      if (cells.size || idle !== idleGeneration) return
      for (const p of pools.values()) retire(p.mesh)
      pools.clear()
    }, 90000)''')
    once('if (enabled) setScale(cell, rec, true)', '''rec.tr = new Int8Array(p.n)
    rec.ids = nextID
    nextID += p.n
    rec.poolKeys = p.keys.map(k => [k + '|0', k + '|1', k + '|2'])''')
    once('if (rec.hidden !== on && cell.userData.treeSource) setScale(cell, rec, on)',
         'if (!on && rec.hidden && cell.userData.treeSource) setScale(cell, rec, false)')
    once('group.visible = on; dirty = true; label()', '''if (!on) {
    for (const p of pools.values()) { p.n = 0; p.mesh.count = 0 }
    lastRun = {ms: 0, drawn: 0, trees: 0}
  }
  group.visible = on; dirty = true; label()''')
    start, end = 'function retier(cam, focal) {', 'const sentinel = new C.Mesh('
    if src.count(start) != 1 or src.count(end) != 1 or src.index(start) >= src.index(end):
        raise ValueError('Unrecognized flora tiering')
    body = (Path(__file__).resolve().parents[1] / 'streets/tropic.js').read_text()
    src = src[:src.index(start)] + body + '\n' + src[src.index(end):]
    once('if (!enabled || !cells.size) return', '''if (!enabled || !cells.size || camera.userData?.planarCull) return
  deviceQueue = renderer.backend?.device?.queue''')
    once('retier_ms: lastRun.ms,', '''retier_ms: lastRun.ms,
          native_fallback: lastRun.fallback || 0, shadow_trees: lastRun.shadows || 0,
          uploaded_matrices: lastRun.uploads || 0,''')
    once('s + p.cap * 64', 's + p.cap * 72')
    return src
