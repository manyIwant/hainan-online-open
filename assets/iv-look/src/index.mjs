// What this project adds to the city of 8855. The look stays that of 8855; every part can be switched off by itself, and without this file the game is the original one.
import {makeCells} from './cells.mjs'
import {makeContact} from './contact.mjs'
import {makeSurfaces} from './surfaces.mjs'
import {makeShade} from './shade.mjs'
import {makeFronts} from './fronts.mjs'
import {makeCount} from './count.mjs'
export const CONFIG = {cells: true, lamps: true, mirror: true, unseen: true, shade: true, surfaces: true, contact: true, contactReach: 1.8, contactSlices: 2, contactSteps: 4, calm: .62, lift: .35, liftLow: .42, tar: 1.42, roadOpen: 2.2, lacquer: 1, glass: .9, leaf: 1,
  fronts: false, relief: .62, reliefFar: 150, detail: .8, relief2: .5, weather: 1, bleach: .16, vivid: 1, lightWall: 1, runs: [.52, .54, .45], crisp: 4, hues: [[1, 1, 1], [1, 1, 1]], from: '', worn: .8, cracks: .5, count: true}
// the two looks of our own house fronts
export const LOOKS = {
  // old houses freshly painted in the pale colours of the south, drawn edges, no dirt
  clean: {fronts: true, weather: 0, bleach: 0, detail: .30, relief2: .22, vivid: 1.35, lightWall: 1.12, hues: [[1.08, .99, .80], [.84, 1.02, .93], [.84, .96, 1.08], [1.10, .90, .86], [1.10, 1.03, .72], [1.03, 1.02, .98]]},
  // twenty summers later: strip tile and mosaic with dark joints, rain runs, yellowed white
  lived: {fronts: true, weather: 1.0, bleach: .04, detail: 1.15, relief2: .55, vivid: 1.32, lightWall: 1.5, runs: [.66, .61, .50], hues: [[1.06, .98, .82], [1.08, .93, .82], [.98, 1.0, .93], [1.07, .96, .76]]},
}
export function install(T, opt = {}) {
  const cfg = {...CONFIG, ...LOOKS[opt.look], ...opt}, state = {spots: null, age: 0, look: null, mirrored: null}, u = v => T.uniform(v).setGroup(T.renderGroup), col = () => u(new T.Color())
  state.calm = u(0); state.open = u(1); state.sky = {zenith: col(), horizon: col(), ground: col()}
  const contact = makeContact(T, cfg), shade = makeShade(cfg, state), fronts = cfg.fronts ? makeFronts(T, cfg, state) : null
  const L = {
    cfg, state, fronts, T, cells: makeCells(T, cfg.cellsOptions),
    ...cfg.count ? {count: makeCount(T)} : {},                    // seconds on the traffic lights
    from: base => cfg.from ? base + cfg.from : undefined,      // where the city's pictures lie
    split: (page, camera, mode) => { if (cfg.unseen && !page.occlusionTest && page.material?.userData?.waterPlanar) { page.occlusionTest = true; W.no = 0; W.list.push(page) } if (cfg.cells) L.cells.split(page, camera, mode) },
    /** Before anything of this frame is drawn. */
    before(renderer, scene, camera, dt) { if (cfg.cells) L.cells.tick(); if (cfg.lamps) lamps(scene); contact.update(renderer) },
    contact, scenePass: p => contact.scenePass(p), material: makeSurfaces(T, cfg, state, contact, fronts), front: q => fronts ? fronts.front(q) : false, crisp: (px, uv) => fronts?.crisp(px, uv), lean: r => fronts ? fronts.lean(r) : r,
    look(S, w) { shade(S, w); state.look = S },
    /** Before the water's mirror is drawn; false = not this time. */
    mirror(q, renderer, scene, camera) {
      if (cfg.unseen && renderer && hiddenWater(renderer, scene, camera)) { state.skipped++; return false }
      // The client keeps the mirror picture of the water for as long as the camera stands still: it stays evening in the canal after dark. When the light has moved on by a twentieth it is drawn again.
      const w = state.look, now = performance.now(); if (!cfg.mirror || !w) return
      const v = [w.lightIntensity, w.lamps, w.exposure, ...['horizonSun', 'zenith', 'cloudColor'].flatMap(n => [w[n].r, w[n].b]), w.cloudLight], was = state.mirrored
      if (was && (now - was.at < 400 || !v.some((x, i) => Math.abs(x - was.v[i]) > .05 * Math.max(Math.abs(x), Math.abs(was.v[i]), .004)))) return
      state.mirrored = {at: now, v}; if (was) q.invalidate()
    },
  }
  // For the mirror the client draws the whole city a second time in every frame in which the camera moves and water lies in its direction within 420 metres, also when houses stand
  // in front of all of it. The graphics card is asked whether a single dot of the water was seen; as long as the answer is no, the mirror is left as it is.
  const W = {list: [], age: 0, frame: 0, at: -99, no: 0, eye: null, way: null, on: false}; state.water = W; state.skipped = 0
  function hiddenWater(renderer, scene, camera) {
    W.frame++; const B = renderer.backend, e = camera.matrixWorld.elements
    if (!W.on) { if (!B?.isWebGPUBackend || typeof B.resolveOccludedAsync !== 'function' || !B.getOcclusionData) return false; W.on = true; const ask = B.resolveOccludedAsync
      B.resolveOccludedAsync = async function (context) {
        const D = this.getOcclusionData(context), asked = D.currentOcclusionQueryObjects; await ask.call(this, context)
        const c = context.camera; if (!c?.isPerspectiveCamera || c.userData.planarCull || !asked || !D.occluded || !W.eye) return; const m = c.matrixWorld.elements; if (Math.hypot(m[12] - W.eye[0], m[14] - W.eye[2]) > 1) return; let any = false, seen = false; for (const o of asked) if (o) { any = true; if (!D.occluded.has(o)) seen = true } if (!any) return
        W.at = W.frame; W.no = seen ? 0 : W.no + 1
      } }
    if (W.age-- <= 0) { W.age = 90; W.list.length = 0; scene.traverse(o => { if (o.isMesh && !Array.isArray(o.material) && o.material?.userData?.waterPlanar) { W.list.push(o); if (!o.occlusionTest) { o.occlusionTest = true; W.no = 0 } } }) }
    // a jump of the camera makes the last answer worthless
    const jump = !W.eye || Math.hypot(e[12] - W.eye[0], e[13] - W.eye[1], e[14] - W.eye[2]) > 3 || e[8] * W.way[0] + e[9] * W.way[1] + e[10] * W.way[2] < .94; W.eye = [e[12], e[13], e[14]]; W.way = [e[8], e[9], e[10]]
    if (jump) { W.no = 0; return false }
    return W.no >= 3 && W.frame - W.at <= 6
  }
  // When the last street lamp goes to nothing the client drops its lamp grid and builds every shader of the city again: at half past seven in the morning buildings vanish for some frames.
  // A lamp by day keeps a breath of light and no reach, which costs nothing and keeps the grid.
  function lamps(scene) {
    if (!state.spots || ++state.age % 240 === 0) { state.spots = []; scene.traverse(o => { if (o.isSpotLight && /^Street light/.test(o.name)) state.spots.push(o) }) }
    for (const o of state.spots) if (!o.intensity) { o.intensity = 1e-6; if (o.distance > .02) { o.__reach = o.distance; o.distance = .01 } } else if (o.__reach && o.intensity > 1e-5) { o.distance = o.__reach; o.__reach = 0 }
  }
  return globalThis.__own = L
}
