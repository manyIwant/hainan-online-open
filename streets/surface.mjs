// IV's TSL nodes own the actual atlas, glazing, night lighting and wet reflections.
// Modulate exposed surfaces only. No extra textures or displaced vertices.
export function cladding(T, q, original, bare, age) {
  const {float, vec3, mix, step, smoothstep, fract, floor, abs, fwidth} = T
  const {layer, seed, uv, grid} = q
  const type = floor(layer.add(.5)).toVar()
  const is = n => float(type.equal(n))
  const village = is(7), historic = is(33)
  const office = step(8,type).mul(step(type,10)).add(is(19)).add(is(35))
  const units = uv.mul(grid.element(T.int(type))).toVar()
  const old = smoothstep(.35,.94,age).toVar()
  // Use the engine's lot identity, not a noise field that cuts across walls.
  const lot = fract(seed.mul(53.17)).toVar()
  const washed = mix(vec3(1.16,.99,.75),vec3(.69,.92,1.03),lot)
  const plaster = mix(vec3(1.07,1.03,.96),washed,old.mul(.75))
  const pigment = mix(plaster, mix(vec3(.73,.94,.90),vec3(1.10,.79,.63),lot), village)
  const trim = mix(pigment,vec3(1.16,.98,.70),historic)
  const panel = mix(trim,vec3(.78,.92,1.05),office)
  const bay = fract(units.x).toVar(), floorY = fract(units.y).toVar()
  const aa = fwidth(units).length().max(.002).toVar()
  const near = smoothstep(.025,.18,aa).oneMinus()
  const line = (x,w) => smoothstep(w,aa.add(w),x).oneMinus()
  const joint = line(abs(floorY.sub(.98)),.013).mul(near)
  // Wall v increases downwards. Pick two different runoff lengths at the
  // jambs of each bay. Fade narrow streaks with the footprint of a pixel.
  const edge = abs(bay.sub(.5))
  const weather = fract(floor(units.x.mul(2)).mul(.617).add(lot)).toVar()
  const trail = edge.sub(weather.mul(.08).add(.26)).abs()
  const wet = line(trail,.022).mul(smoothstep(.63,.73,floorY))
    .mul(smoothstep(.71,weather.mul(.2).add(.8),floorY).oneMinus()).mul(weather).mul(old).mul(near)
  const ledge = smoothstep(.86,.98,floorY).mul(old).mul(near)
  const runoff = vec3(.42,.35,.40).mul(wet).add(ledge.mul(.12))
  const tint = panel.mul(vec3(1).sub(joint.mul(.21)).sub(runoff))
  return original.mul(mix(vec3(1),tint,bare.clamp(0,1)))
}

export function pavement(T, color, fine, worn, wetSafe, dry, normal) {
  const {attribute, floor, step, smoothstep, fract, vec2, vec3, dot, mix, abs, float, fwidth, positionWorld} = T
  const raw = attribute('layer','float')
  // 32..63 are procedural lots, >=128 encodes sidewalk heading in 32 steps.
  const sidewalk = step(128,raw)
  const material = mix(floor(raw.add(.5)),floor(raw.sub(128).div(32)),sidewalk).toVar()
  const road = float(material.equal(2)).mul(wetSafe).toVar()
  const path = float(material.equal(8)).add(float(material.equal(0))).add(float(material.equal(11)))
  const up = smoothstep(.84,.99,normal.y).mul(dry)
  const p = positionWorld.xz
  const lod = smoothstep(.025,.18,fwidth(p).length()).oneMinus()
  // Offset coarse construction joints rather than repeating cracks every texture period.
  const field = vec2(dot(p,vec2(.93,.37)),dot(p,vec2(-.37,.93))).toVar()
  const coarse = worn.sample(field.mul(.036)).y.toVar()
  const stain = smoothstep(.48,.78,coarse).mul(.22)
  const seam = abs(fract(field.x.add(coarse.mul(.44)).add(fine.r.mul(.035)).div(8.7)).sub(.5)).mul(8.7)
  const breaks = smoothstep(.30,.57,coarse)
  const seal = smoothstep(.014,fwidth(p).length().add(.046),seam).oneMinus().mul(lod).mul(breaks)
  const stone = fine.r.sub(.48).mul(.44)
  const asphalt = vec3(1.12,1.085,1.02).mul(stone.add(1).sub(stain).sub(seal.mul(.38)))
  const paving = mix(vec3(1.06,1.03,.98),vec3(.74,.79,.73),smoothstep(.29,.80,coarse))
  const tint = mix(vec3(1),asphalt,road).mul(mix(vec3(1),paving,path))
  return color.mul(mix(vec3(1),tint,up))
}
