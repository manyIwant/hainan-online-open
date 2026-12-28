// Where two things meet it is darker: under a parked car, along the foot of a wall, below a balcony, in the crown of a tree. Worked out at half size from the depth of the last finished
// picture and looked up by position in the next one, so only light from the sky is weakened, never the sun or a lamp.
export function makeContact(T, cfg) {
  const {Fn, If, Loop, float, vec2, vec3, vec4, ivec2, uniform, renderGroup, texture, textureLoad, uv, mix, max, min, dot, cross, normalize, fract, floor, cos, sin, smoothstep, step, select, positionWorld, NodeMaterial, QuadMesh, RenderTarget, Matrix4, Vector2} = T
  const u = v => uniform(v).setGroup(renderGroup), P = u(new Matrix4()), Pi = u(new Matrix4()), was = u(new Matrix4()), back = u(new Matrix4()), size = u(new Vector2(2, 2)), tick = u(0), live = u(0), keep = u(0), seenFrom = u(new Matrix4())
  const rt = () => { const r = new RenderTarget(2, 2, {type: T.UnsignedByteType, format: T.RGBAFormat, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: false}); r.texture.generateMipmaps = false; return r }
  const raw = rt(), done = rt(), past = rt(), R = cfg.contactReach, acos = x => { const a = x.abs(), r = a.mul(-.156583).add(1.570796).mul(a.oneMinus().max(0).sqrt()); return select(x.greaterThanEqual(0), r, float(Math.PI).sub(r)) }
  raw.texture.name = 'contact, raw'; done.texture.name = 'contact'; past.texture.name = 'contact, last'
  const quad = (out, name) => { const m = new NodeMaterial(); m.name = 'own: ' + name; m.fragmentNode = out; m.blending = T.NoBlending; m.depthTest = m.depthWrite = false; m.fog = m.lights = false; return new QuadMesh(m) }
  let pass = null, first, second, n = 0; const look = new Matrix4(), shown = texture(done.texture)
  const build = p => {
    pass = p; const t = p.renderTarget, dims = u(new Vector2()).onRenderUpdate(() => new Vector2(t.width, t.height)), px = q => ivec2(q.clamp(0, .99999).mul(dims)), D = q => textureLoad(t.depthTexture, px(q), 0).r
    const at = (q, d) => { const h = Pi.mul(vec4(q.x.mul(2).sub(1), q.y.mul(2).oneMinus(), d, 1)); return h.xyz.div(h.w) }
    first = quad(Fn(() => {
      const q = uv(), d = D(q).toVar(), out = float(1).toVar()
      If(d.greaterThan(1e-6).and(d.lessThan(.99999)), () => {
        const p0 = at(q, d).toVar(), far = p0.z.negate(), V = normalize(p0.negate()).toVar(), e1 = dims.reciprocal().toVar(), g = (a, b) => at(q.add(vec2(a, b).mul(e1)), D(q.add(vec2(a, b).mul(e1)))), pl = g(-1, 0), pr = g(1, 0), pu = g(0, -1), pd = g(0, 1)
        const gx = select(pl.z.sub(p0.z).abs().lessThan(pr.z.sub(p0.z).abs()), p0.sub(pl), pr.sub(p0)), gy = select(pd.z.sub(p0.z).abs().lessThan(pu.z.sub(p0.z).abs()), p0.sub(pd), pu.sub(p0)), N = normalize(cross(gx, gy)).toVar()
        const c = floor(q.mul(size)), ign = fract(fract(dot(c.add(tick.mul(5.588238)), vec2(.06711056, .00583715))).mul(52.9829189)).toVar(), jit = fract(ign.mul(7.13).add(.37)), reach = P.element(1).element(1).mul(.5 * R).div(far).clamp(.004, .22).toVar(), aspect = size.y.div(size.x), ao = float(0).toVar(), SL = cfg.contactSlices, ST = cfg.contactSteps
        Loop(SL, ({i}) => {
          const a = float(i).add(ign).mul(Math.PI / SL), dir = vec2(cos(a), sin(a)).toVar(), axis = normalize(cross(vec3(dir.x, dir.y, 0), V)).toVar(), pn = N.sub(axis.mul(dot(N, axis))).toVar(), len = pn.length().max(1e-4), nn = acos(dot(pn.div(len), V).clamp(-1, 1)).mul(select(dot(pn, vec3(dir.x, dir.y, 0)).greaterThanEqual(0), 1, -1)).toVar(), hi = vec2(-1, -1).toVar()
          Loop(ST, ({i: j}) => { const s = float(j).add(jit).div(ST), o = dir.mul(vec2(aspect, -1)).mul(s.mul(s).mul(reach).add(size.y.reciprocal().mul(1.2))).toVar(); for (const side of [0, 1]) { const e = side ? q.sub(o) : q.add(o), v = at(e, D(e)).sub(p0).toVar(), l = v.length().max(1e-4), ch = mix(float(-1), dot(v, V).div(l), l.mul(l).div(R * R).oneMinus().clamp(0, 1)), h = side ? hi.y : hi.x; h.assign(max(h, ch)) } })
          const h1 = nn.add(max(acos(hi.y).negate().sub(nn), -Math.PI / 2)), h2 = nn.add(min(acos(hi.x).sub(nn), Math.PI / 2)), arc = (h, g) => cos(h.mul(2).sub(g)).negate().add(cos(g)).add(h.mul(2).mul(sin(g))).mul(.25); ao.addAssign(len.mul(arc(h1, nn).add(arc(h2, nn))))
        })
        out.assign(mix(ao.div(SL).clamp(0, 1), 1, smoothstep(90, 160, far)))
      })
      return vec4(out, out, out, 1)
    })(), 'contact')
    second = quad(Fn(() => {
      const q = uv(), d = D(q).toVar(), z = at(q, d).z.toVar(), sum = float(0).toVar(), w = float(0).toVar(), lo = float(1).toVar(), up = float(0).toVar(), tex = texture(raw.texture)
      for (let y = -2; y < 2; y++) for (let x = -2; x < 2; x++) { const e = q.add(vec2(x + .5, y + .5).div(size)), v = tex.sample(e).level(0).r.toVar(), k2 = at(e, D(e)).z.sub(z).abs().div(z.negate().mul(.02).add(.06)).oneMinus().max(.02); sum.addAssign(v.mul(k2)); w.addAssign(k2); lo.assign(min(lo, v)); up.assign(max(up, v)) }
      const now = sum.div(w).toVar(), world = back.mul(vec4(at(q, d), 1)), c = was.mul(vec4(world.xyz, 1)), e = c.xy.div(c.w).mul(vec2(.5, -.5)).add(.5), ok = step(0, e.x).mul(step(e.x, 1)).mul(step(0, e.y)).mul(step(e.y, 1)).mul(keep), r = mix(now, texture(past.texture).sample(e).level(0).r.clamp(lo, up), ok.mul(.86))
      return vec4(r, r, r, 1)
    })(), 'contact, calmed')
  }
  const L = {
    seen: null, raw, done, past,
    scenePass(p) { const f = p.updateBefore.bind(p); p.updateBefore = frame => { const r = f(frame); L.seen = p; return r } },
    /** 1 = open, 0 = closed in. */
    open: Fn(() => { const c = seenFrom.mul(vec4(positionWorld, 1)), e = c.xy.div(c.w).mul(vec2(.5, -.5)).add(.5), ok = step(.002, e.x).mul(step(e.x, .998)).mul(step(.002, e.y)).mul(step(e.y, .998)).mul(step(0, c.w)).mul(live); return mix(float(1), shown.sample(e).level(0).r, ok) }),
    update(r) {
      const p = L.seen; if (!cfg.contact || !p?.renderTarget?.depthTexture) { live.value = 0; return } if (p !== pass) { build(p); keep.value = 0; n = 0 }
      const cam = p.camera, w = Math.max(2, p.renderTarget.width >> 1), h = Math.max(2, p.renderTarget.height >> 1); for (const t of [raw, done, past]) t.setSize(w, h); size.value.set(w, h); tick.value = ++n % 64
      P.value.copy(cam.projectionMatrix); Pi.value.copy(cam.projectionMatrixInverse); back.value.copy(cam.matrixWorld); was.value.copy(seenFrom.value); look.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)
      const old = r.getRenderTarget(); r.setRenderTarget(raw); first.render(r); r.setRenderTarget(done); second.render(r); r.copyTextureToTexture(done.texture, past.texture); r.setRenderTarget(old); seenFrom.value.copy(look); live.value = 1; keep.value = 1
    },
  }
  return L
}
