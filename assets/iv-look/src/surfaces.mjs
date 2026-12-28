// What things are made of. Colours, patterns, drawn outlines and the stepped shading of people and cars stay those of 8855; this adds what a hand would feel:
// grit and wear on the road, plaster and stains on walls, sky in glass and lacquer, light through leaves, and the shade where things touch.
import {makeGrain} from './grain.mjs'
export function makeSurfaces(T, cfg, state, contact, fronts) {
  const {Fn, vec2, vec3, vec4, float, mix, smoothstep, clamp, max, min, dot, pow, normalize, select, normalView, normalWorld, positionViewDirection, positionWorld, cameraPosition, texture, attribute} = T
  const grain = texture(makeGrain(T)), sky = state.sky, lum = c => dot(c, vec3(.2126, .7152, .0722)), sat = c => { const h = max(c.r, max(c.g, c.b)), l = min(c.r, min(c.g, c.b)); return h.sub(l).div(h.max(1e-4)) }
  // The sky as a surface mirrors it: pale at the horizon, deep above, houses and road below.
  const above = Fn(([d]) => { const y = d.y, up = mix(sky.horizon, sky.zenith, smoothstep(0, .55, y)), down = sky.ground; return mix(down, up, smoothstep(-.05, .06, y)) })
  // In a street the lower part of what glass shows is not sky but the houses opposite: a skyline of blocks, which slides along as one walks.
  const aroundOf = grain => Fn(([d]) => {
    const turn = T.atan(d.z, d.x).mul(5.1).add(dot(positionWorld.xz, vec2(.021, .017))), block = turn.floor(), step = grain.sample(vec2(block.mul(.173), .37)).level(0).x, tall = step.mul(.62).add(.04), house = mix(sky.horizon, vec3(lum(sky.horizon)), .5).mul(step.mul(.30).add(.22)), rows = smoothstep(.35, .5, d.y.mul(34).fract()).mul(.22).oneMinus()
    return mix(above(d), house.mul(rows), smoothstep(tall.add(.012), tall.sub(.012), d.y).mul(smoothstep(-.02, .02, d.y)))
  })
  const around = aroundOf(grain), grit = {sample: p => fronts.skin(p, 0)}, aroundWall = cfg.fronts ? aroundOf(grit) : around
  const mirror = () => { const V = normalize(cameraPosition.sub(positionWorld)), N = normalWorld; return {dir: T.reflect(V.negate(), N), facing: dot(N, V).clamp(0, 1)} }
  const add = (s, v) => { s.emissiveNode = s.emissiveNode ? vec3(s.emissiveNode).add(v) : v }
  // The engine shares one shader between materials whose nodes are the same objects, so what many materials use is made once; the tag keeps kinds that only differ in behaviour apart.
  const open = contact.open(), tag = float(1), kind = (s, k) => { s['own' + k + 'Node'] = tag }
  const shade = s => { s.aoNode = s.aoNode ? float(s.aoNode).mul(open) : open }
  // The original paints its sky deep blue and lights the shade with exactly that blue: grey asphalt turns navy, then black. In a street most of that light has touched pale walls and clouds
  // before it reaches the ground, so here it is calmer in colour and a little stronger; the sky itself keeps its blue. Only blue is calmed: what the evening sky throws on a wall stays gold.
  const calm = (s, dull = 0, more = 1, tint = [.94, 1, 1.12]) => { if (!s.setupEnvironment) return; kind(s, dull ? 'Dull' : 'Sky'); const make = s.setupEnvironment.bind(s); s.setupEnvironment = b => { const inner = make(b); if (!inner) return inner; const N = new T.LightingNode(); N.setup = v => { inner.build(v); const c = v.context.iblIrradiance, g = v.context.radiance, cold = q => smoothstep(.05, .45, q.b.sub(q.r).div(q.b.max(1e-4))); c.assign(mix(c, vec3(...tint).mul(lum(c)), state.calm.mul(cold(c))).mul(state.open).mul(more)); if (dull) g.assign(mix(g, vec3(.96, 1, 1.08).mul(lum(g)), state.calm.mul(dull).min(1).mul(cold(g)))) }; return N } }
  const lean = (base, k) => normalize(base.add(T.cameraViewMatrix.mul(vec4(k.x, 0, k.y, 0)).xyz))
  const road = s => {
    const p = positionWorld.xz.toVar(), a = grain.sample(p.mul(1.18)).toVar(), b = grain.sample(p.mul(.062).add(a.y.mul(.004))).toVar(), c = vec4(s.colorNode).toVar(), L = lum(c.rgb).toVar(), tar = smoothstep(.34, .18, sat(c.rgb)).mul(smoothstep(.16, .07, L)).toVar(), was = float(s.roughnessNode ?? T.materialRoughness).toVar(), dry = smoothstep(.16, .42, was).toVar(), hard = smoothstep(.40, .22, sat(c.rgb)).mul(dry).toVar()     // standing water stays smooth: it is a mirror
    const grit = a.x.sub(.5).mul(mix(.22, .85, tar)).mul(hard), wear = b.y.sub(.56).mul(mix(.14, .42, tar)).mul(hard), specks = smoothstep(.80, .93, a.x).mul(tar).mul(dry).mul(.030)
    s.colorNode = vec4(c.rgb.mul(mix(1, cfg.tar, tar)).mul(grit.add(wear).add(1).max(.3)).add(specks), c.a)
    if (cfg.cracks) { const m = grain.sample(p.mul(.021).add(a.y.mul(.0016))), seam = smoothstep(.0052, .0016, m.y.sub(.5).abs()).mul(smoothstep(.50, .62, grain.sample(p.mul(.0083)).x)).mul(tar).mul(dry); s.colorNode = vec4(s.colorNode.rgb.mul(seam.mul(cfg.cracks).oneMinus()), c.a) }
    s.roughnessNode = was.sub(b.y.sub(.5).mul(.34).mul(tar).mul(dry)).add(a.x.sub(.5).mul(.18).mul(hard)).clamp(.03, 1)
    const base = s.normalNode ?? normalView, up = smoothstep(.55, .9, normalWorld.y).mul(hard); s.normalNode = lean(vec3(base), a.zw.sub(.5).mul(mix(.35, 1.0, tar)).mul(up))
    shade(s)
  }
  // road paint: thinned by tyres and rain until the stones show through, greyed by dust; the lines stay readable
  const paint = s => {
    if (!s.colorNode || !cfg.worn) return; const p = positionWorld.xz, c = vec4(s.colorNode).toVar(), L = lum(c.rgb), up = smoothstep(.85, .97, normalWorld.y), white = smoothstep(.30, .55, L).mul(up).toVar(), a = grain.sample(p.mul(.83)).toVar(), b = grain.sample(p.mul(.071)).toVar(), d = grain.sample(p.mul(.31).add(a.y.mul(.03)))
    const thin = a.x.mul(.42).add(d.y.mul(.38)).add(b.y.mul(.42)), gone = smoothstep(.60, .74, thin).mul(cfg.worn).mul(white).toVar(), dust = smoothstep(.35, .75, b.y.mul(.6).add(d.x.mul(.4)))
    s.colorNode = vec4(mix(c.rgb.mul(mix(vec3(1), vec3(.86, .83, .76), dust.mul(white).mul(cfg.worn))), vec3(.060, .062, .066), gone.mul(.88)), c.a); s.roughnessNode = mix(float(s.roughnessNode ?? T.materialRoughness), float(.86), white.mul(.7))
  }
  // plaster and tiles: fine grit close by, broad stains that run down the wall, a little darker at the foot
  const wall = (s, touch, front) => {
    if (!s.colorNode) return; const G = front ? grit : grain, p = positionWorld, N = normalWorld, side = p.x.mul(N.z).sub(p.z.mul(N.x)).toVar(), flat = smoothstep(.75, .4, N.y.abs()).toVar(), q = mix(p.xz, vec2(side, p.y), T.step(.5, flat)), run = G.sample(vec2(side.mul(.115), p.y.mul(.017))).y, broad = G.sample(q.mul(.021)).y
    const was = vec4(s.colorNode).toVar(), r = float(s.roughnessNode ?? T.materialRoughness).toVar(), solid = smoothstep(.34, .55, r), V = normalize(cameraPosition.sub(p)); let c = was, finish = r, a, tone
    if (!front) { a = G.sample(q.mul(.92)).toVar(); tone = a.x.sub(.5).mul(.15) } else {
      // what the wall is built of, laid out from the same corner as its windows, so that joints run true; old houses differ from each other although their plan is the same
      const {place, more, close} = fronts, ours = T.step(.5, place.z).toVar(); a = mix(G.sample(q.mul(.92)), close, ours).toVar(); const bare = mix(float(1), more.x, ours).toVar(), age = mix(float(.4), more.z, ours)
      tone = a.x.sub(.5).mul(mix(.15, cfg.detail, ours)).mul(bare)
      // rain leaves grey-green runs under the roofs and along the joints, more on old houses; the sun takes the strength out of old paint
      const wet = smoothstep(.50, .78, run.mul(.62).add(broad.mul(.38)).add(G.sample(vec2(side.mul(.42), p.y.mul(.045))).y.sub(.5).mul(.30))).mul(flat).mul(age).mul(cfg.weather).mul(solid).toVar()
      c = vec4(mix(was.rgb, was.rgb.mul(vec3(...cfg.runs)), wet.mul(.55)), was.a).toVar(); c = vec4(mix(c.rgb, vec3(lum(c.rgb)).mul(1.06), age.mul(cfg.bleach).mul(solid)), c.a)
      s.roughnessNode = null
      const base = s.normalNode ?? normalView; s.normalNode = Fn(() => { const n = vec3(base).toVar(), o = normalize(N), t = normalize(T.cross(o, vec3(0, 1, 0)).add(1e-5)), k = close.zw.sub(.5).mul(2).mul(more.x).mul(T.step(.5, place.z)).mul(cfg.relief2); return normalize(n.add(T.cameraViewMatrix.mul(vec4(t.mul(k.x).add(vec3(0, 1, 0).mul(k.y)), 0)).xyz)) })()
      finish = r.sub(a.y.mul(.42).mul(bare).mul(ours).mul(solid)).add(wet.mul(.15))
    }
    const stain = run.sub(.55).mul(.20).mul(flat).add(broad.sub(.55).mul(.16)).add(tone); s.colorNode = vec4(c.rgb.mul(stain.mul(solid).add(1)), c.a)
    s.roughnessNode = finish.add(a.x.sub(.5).mul(.14).mul(solid)).clamp(.04, 1)
    // window glass: never quite flat, and it shows sky and the houses opposite, more the flatter one looks along it
    const bent = normalize(N.add(G.sample(q.mul(.09)).zwz.sub(.5).mul(.16))), f = dot(N, V).clamp(0, 1).oneMinus().pow(4).mul(.72).add(.09), glass = smoothstep(.30, .12, r).mul(flat)
    add(s, (front ? aroundWall : around)(T.reflect(V.negate(), bent)).mul(f).mul(glass).mul(cfg.glass))
    // no contact shade here: in rain with the lamps on these walls already read 15 pictures, the grit is the 16th, and 16 is all that a graphics card has to offer
    if (touch) shade(s)
    if (front) fronts.sun(s)
  }
  // lacquer and glass of the drawn cars: the sky stands on the upper side with a clean edge, as in the best painted posters; the stepped shading underneath is untouched
  const car = s => {
    const c = vec3((s.colorNode ?? T.materialColor).rgb), body = attribute('paint', 'float').greaterThan(.5), blue = c.b.div(c.r.max(1e-3)), glass = body.not().and(blue.greaterThan(1.2)).and(blue.lessThan(7)).and(lum(c).greaterThan(.045)), m = mirror(), f = m.facing.oneMinus().pow(4)
    add(s, around(m.dir).mul(select(glass, f.mul(.75).add(.12), select(body, f.mul(.42).add(.03), float(0)))).mul(cfg.lacquer))
  }
  // sunlight that comes out of the far side of a leaf, and no crown that shines like one sheet of paper
  const leaf = s => {
    kind(s, 'Leaf')
    const make = s.setupLightingModel.bind(s)
    s.setupLightingModel = b => { const m = make(b), direct = m.direct.bind(m); m.direct = (q, builder) => { const {lightDirection: l, lightColor: c, reflectedLight: r} = q, gloss = r.directSpecular.toVar(); direct(q, builder); r.directSpecular.assign(gloss.add(r.directSpecular.sub(gloss).mul(.25)))
      const back = dot(normalView, l).negate().clamp(0, 1), haze = dot(positionViewDirection, l).negate().clamp(0, 1).pow(3); r.directDiffuse.addAssign(c.mul(T.diffuseColor.rgb.mul(vec3(1.15, 1.25, .55))).mul(back.mul(.55).add(haze.mul(.22))).div(Math.PI).mul(cfg.leaf)) }; return m }
    shade(s)
  }
  const seen = state.materials = new Map()
  return (s, e, id, style) => {
    const name = e.name ?? '', key = [id, name, style?.kind].join(' | '); seen.set(key, (seen.get(key) ?? 0) + 1); if (!cfg.surfaces) return
    if (style?.kind === 'ink') return
    if (style?.paint && /vehicles|street (cars|e-bikes)/.test(name)) return car(s)
    if (style?.kind) return
    const green = /^flora .*_(leaf|imp|rachis)$/.test(name) || /leaves/.test(name)
    if (id === 'ground') calm(s, 1.4, cfg.roadOpen); else if (green) calm(s, 1.4, 1.25, [.98, 1.05, .82]); else if (id !== 'water' && id !== 'waterShore' && id !== 'waterAssetNight') calm(s)
    if (id === 'ground') return road(s)
    if (id === 'marks') return paint(s)
    if (green) return leaf(s)
    if (id === 'compoundWall') return wall(s, true)
    if (/^building/.test(id ?? '')) return wall(s, false, cfg.fronts && id !== 'buildingAssetNight')
  }
}
