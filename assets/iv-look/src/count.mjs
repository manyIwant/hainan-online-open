// Seconds left, on the panels beside the lamps of a mast. The number comes from the clock that switches the lamps: 24 s green, 3 s amber, 2 s red for all, two groups, one of 64 starting points for every junction.
// No picture is read: seven bars per digit, broken into dots when one stands close. Panels carry lamp numbers from 640 up (5 × 128 + group × 64 + starting point).
const BARS = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]          // a b c d e f g from the lowest bit, as on every such display
export function makeCount(T) {
  const {float, vec2, vec3, select, smoothstep, If, attribute} = T
  const digit = (d, p) => { let bits = float(0); BARS.forEach((b, i) => { bits = select(d.equal(i), float(b), bits) }); bits = bits.toVar()
    const x = p.x.abs(), y = p.y, bar = (dx, dy, w, h) => smoothstep(.016, 0, dx.abs().sub(w)).mul(smoothstep(.016, 0, dy.abs().sub(h))), lying = h => bar(p.x, y.sub(h), .062, .022), upright = (side, up) => bar(p.x.sub(side * .095), y.sub(up * .115), .022, .082), has = i => bits.div(2 ** i).floor().mod(2)
    return [lying(.23), upright(1, 1), upright(1, -1), lying(-.23), upright(-1, -1), upright(-1, 1), lying(0)].reduce((s, b, i) => s.add(b.mul(has(i))), float(0)).min(1) }
  return ({lens, time, on, colour}) => If(lens.greaterThan(639.5), () => {
    const code = lens.sub(640).add(.5).floor(), group = code.div(64).floor(), start = code.sub(group.mul(64)), u = time.add(start.div(64).mul(58)).add(group.mul(29)).mod(58).toVar(), left = select(u.lessThan(24), float(24).sub(u), select(u.lessThan(27), float(27).sub(u), float(58).sub(u))).ceil().clamp(1, 99).toVar()
    const uv = vec2(attribute('uv', 'vec2')).toVar(), p = vec2(uv.x.negate(), uv.y).toVar(), tens = left.div(10).floor().toVar(), ones = left.sub(tens.mul(10)).toVar(), first = p.x.lessThan(0).toVar()
    const lit = digit(select(first, tens, ones).toVar(), vec2(p.x.sub(select(first, -.17, .17)), p.y)).mul(select(first.and(tens.lessThan(.5)), 0, 1)), dots = p.mul(1 / .023).fract().sub(.5).length(), near = p.x.fwidth().smoothstep(.012, .004)
    on.assign(lit.mul(T.mix(float(1), smoothstep(.55, .30, dots).mul(1.35), near))); colour.rgb.assign(select(u.lessThan(24), vec3(.12, 1, .45), select(u.lessThan(27), vec3(1, .58, .06), vec3(1, .12, .07))))
  }).Else(() => {})
}
