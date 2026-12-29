// The city's house fronts, drawn by us (paint/). This side brings them to life: every window gets awning, washing and leaves in colours of its own, balconies, sills and machines throw a real
// shadow that wanders with the sun, and from an arm's length a wall shows what it is made of. One picture is read, the same the wall used before for its grit, so nothing is added to what a graphics card must bind.
export const TILE = 1.2, KINDS = 8, SIZE = 384, DEEP = 1.2, SPAN = 2
// metres per storey module (width, height) of the forty fronts, what they are built of (see paint/skins.py), and how old they look
const F = [[19.8, 17.4, 1, 1], [19.8, 17.4, 2, 1], [21, 18, 1, .8], [21.6, 17.7, 3, .35], [20.4, 17.7, 3, .35], [21.6, 18.6, 4, .4], [22.8, 12.4, 3, .5], [19.2, 18, 2, 1], [18, 24, 5, .1], [18, 24, 5, .1], [20.8, 23.4, 5, .2], [22.8, 22.8, 4, .3], [21.6, 14.4, 2, .8], [22.8, 22.8, 1, .3], [18, 16.5, 5, .25], [18, 16, 5, .6], [12.6, 23, 3, .5], [22.8, 23.4, 4, .4], [4, 4, 6, .8], [12.4, 17.8, 5, .1],
  [20.4, 18, 3, .3], [20.4, 17.7, 0, .4], [21, 18, 4, .25], [21.6, 18, 0, .3], [21, 17.7, 0, .4], [20.4, 17.7, 3, .3], [21, 17.7, 0, .35], [21.6, 18, 0, .3], [21.6, 18.3, 3, .3], [21, 18, 1, .8], [21, 17.7, 0, .4], [21.6, 18, 1, .4], [19.8, 17.7, 7, .9], [20.4, 13.6, 6, 1], [25.6, 13.5, 5, .15], [18.6, 24.6, 5, .05], [22.8, 14.4, 2, .4], [21.6, 14.4, 7, .5], [25.2, 13.2, 3, .4], [20.4, 18.6, 1, .6]]
/** The materials picture; until it has arrived walls are plain. */
export function makeSkin(T, url) {
  const t = new T.DataArrayTexture(new Uint8Array(SIZE * SIZE * 4 * KINDS).fill(128), SIZE, SIZE, KINDS); t.name = 'skin'; t.format = T.RGBAFormat; t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = 1008; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true
  t.ready = fetch(url).then(r => { if (!r.ok) throw Error('materials ' + r.status); return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() }).then(b => { if (b.byteLength !== t.image.data.length) throw Error('materials: wrong size'); t.image.data = new Uint8Array(b); t.needsUpdate = true; return true }).catch(e => { console.warn('own materials not loaded', e); return false })
  return t
}
export function makeFronts(T, cfg, state) {
  const {float, vec2, vec3, vec4, mix, select, smoothstep, clamp, max, min, dot, normalize, fract, floor, step, texture, property, If, positionWorld} = T
  const skinPicture = makeSkin(T, new URL('./skin.bin.gz', import.meta.url)), picture = texture(skinPicture), table = T.array(F.map(f => T.vec4(...f)))
  const place = property('vec4', 'ownPlace'), more = property('vec4', 'ownMore'), lodOf = property('float', 'ownLod')          // where on the module, which front (+1; 0 = not one of ours); how much bare wall, seed, age, material
  const rnd = p => fract(T.sin(dot(p, vec2(12.9898, 78.233))).mul(43758.5453)), pick = (list, h) => list.slice(1).reduce((a, c, i) => mix(a, vec3(...c), step((i + 1) / list.length, h)), vec3(...list[0]))
  const AWNING = [[.10, .24, .46], [.09, .30, .22], [.42, .44, .42], [.40, .12, .08], [.20, .38, .52], [.60, .54, .42]], WASH = [[.72, .72, .70], [.55, .10, .10], [.12, .20, .42], [.70, .56, .20], [.62, .34, .40], [.20, .40, .42], [.14, .14, .17]], LEAF = [[.07, .17, .05], [.13, .25, .07], [.10, .20, .11], [.22, .28, .08]]
  // The lean of a wall is worked out apart from its colour, and a picture read in both places would be bound twice; there is room for sixteen. So it is read once, here, and handed on.
  const skin = (p, k) => picture.sample(p).depth(k), close = property('vec4', 'ownClose')
  const tag = float(1); let last = null
  return {
    skin, skinPicture, place, more, close, table,
    /** From close by the borders between wall, frame and glass are drawn as edges, not as the blur of a stretched picture. */
    crisp(px, uv) {
      if (!cfg.fronts) return; const d = T.fwidth(uv).mul(SIZE * 2), k = float(.8).div(max(max(d.x, d.y), .12)).clamp(1, cfg.crisp), cut = m => m.sub(.46).mul(k).add(.46).clamp(0, 1), w = px.a.oneMinus().div(.37)
      px.assign(vec4(px.r, cut(px.g), cut(px.b), select(px.a.greaterThan(.625), cut(w).mul(.37).oneMinus(), px.a)))
    },
    /** Inside the client's own wall shader: colours of the wall instead of plain grey parts. Returns true when the front is drawn our way. */
    front(q) {
      if (!cfg.fronts) return false; last = q
      const {paint, base, px, uv, layer, relief, grid, a, b, c, pa, pb, seed} = q, i = T.int(layer.add(.5)), size = table.element(i).toVar(), g = grid.element(i), cells = uv.mul(g), cell = floor(cells).toVar(), h = rnd(cell.add(seed.mul(173).add(vec2(.37, .71)))).toVar(), r = relief.sample(vec3(uv, layer)).toVar()
      const along = uv.x.mul(size.x), h2 = rnd(vec2(floor(along.mul(3.1)), cell.y.add(seed.mul(57)))), leaf = pick(LEAF, fract(h.mul(7.3).add(floor(along.mul(2.3)).mul(.31)))), bloom = step(.86, fract(h.mul(31.7))).mul(step(.62, px.r)), green = mix(leaf, vec3(.62, .06, .26), bloom.mul(.85))
      const own = pick(AWNING, h).mul(c).add(pick(WASH, h2).mul(a)).add(green.mul(b)).add(vec3(.5, .06, .05).mul(a.add(b).add(c).oneMinus().max(0))), wear = size.w
      const hue = pick(cfg.hues, fract(seed.mul(29.7))), plain = base.mul(mix(vec3(1), hue, smoothstep(.3, .7, wear))).mul(a.add(b).add(c).oneMinus()).add(pa.mul(a)).add(pb.mul(b)).add(vec3(.62, .62, .60).mul(c)), grey = vec3(dot(plain, vec3(.2126, .7152, .0722))), wall = max(mix(grey, plain, cfg.vivid), vec3(0)).mul(cfg.lightWall)
      paint.assign(mix(wall, own, r.a).mul(px.r.mul(1.15)))
      place.assign(vec4(uv.mul(size.xy), layer.add(1), r.b.mul(SPAN).sub(DEEP))); more.assign(vec4(clamp(px.a.sub(.63).div(.37), 0, 1).mul(r.a.oneMinus()).mul(c.oneMinus()), seed, wear, size.z))
      // old houses differ from each other although their plan is the same: strip tile, mosaic, washed grit or bare render
      const lot = fract(seed.mul(41.3)), old = step(.75, wear).mul(step(size.z, 3.5)), kind = mix(size.z, select(lot.lessThan(.34), float(1), select(lot.lessThan(.62), float(2), select(lot.lessThan(.82), float(3), float(6)))), old)
      close.assign(skin(uv.mul(size.xy).div(TILE), T.int(kind.add(.5))))
      const d = T.fwidth(uv).mul(SIZE); lodOf.assign(T.log2(max(max(d.x, d.y), 1e-4)).max(0))
      return true
    },
    /** The client's relief picture keeps height and own colour where it expects "up"; give it that back. */
    lean(r) { if (!cfg.fronts) return r; const x = r.x.mul(2).sub(1), up = r.y.mul(2).sub(1), y = max(up, 0).mul(.5).add(min(up, 0)).toVar(); return vec4(r.x, y.mul(.5).add(.5), x.mul(x).add(y.mul(y)).oneMinus().max(0).sqrt().mul(.5).add(.5), 1) },
    /** Sun on the relief: from each point a few steps towards the sun; whatever stands higher than the ray keeps the light away. */
    sun(s) {
      if (!cfg.relief || !s.setupLightingModel) return; s.ownFrontNode = tag
      const make = s.setupLightingModel.bind(s); s.setupLightingModel = B => { const m = make(B), direct = m.direct.bind(m); m.direct = (light, builder) => {
        const l = light.lightNode?.light; if (!l?.isDirectionalLight || !last) return direct(light, builder)
        const {relief, side, up, out, view} = last, L = light.lightDirection, open = float(1).toVar(), N = normalize(out), far = view.length()
        If(place.z.greaterThan(.5).and(dot(L, N).greaterThan(.02)).and(far.lessThan(cfg.reliefFar)), () => {
          const i = T.int(place.z.sub(.5)), size = table.element(i).toVar(), t = vec2(dot(L, normalize(side)), dot(L, normalize(up)).negate()).toVar(), flat = t.length().max(1e-3).toVar(), way = t.div(flat).div(size.xy).toVar(), rise = dot(L, N).div(flat).toVar(), uv = place.xy.div(size.xy).toVar(), dark = float(0).toVar(), sharp = lodOf.toVar()
          for (const d of [.07, .16, .30, .52, .85, 1.3]) { const z = relief.sample(vec3(uv.add(way.mul(d)), place.z.sub(1))).level(sharp).b.mul(SPAN).sub(DEEP); dark.assign(max(dark, smoothstep(.02, .05 + d * .22, z.sub(place.w).sub(rise.mul(d))))) }
          open.assign(dark.mul(cfg.relief).mul(smoothstep(cfg.reliefFar, cfg.reliefFar * .6, far)).oneMinus())
        })
        direct({...light, lightColor: light.lightColor.mul(open)}, builder)
      }; return m }
    },
  }
}
