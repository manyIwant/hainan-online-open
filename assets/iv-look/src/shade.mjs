// The light of 8855, hour by hour, with one thing put right: the shade. When the sun is low the original dims the sky's light twice, once in the sky picture and once more on top,
// and the road in the shade of the houses goes black. Sky, sun, sunset and night keep their colours.
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }
export function makeShade(cfg, state) {
  return (S, w) => {
    const el = S.skyEl, low = ss(-5, 2, el) * (1 - ss(14, 45, el)), day = ss(-7, 0, el)
    if (cfg.shade) { state.calm.value = cfg.calm * day; state.open.value = 1 + cfg.lift * day + cfg.liftLow * low; S.ambientIntensity *= 1 + .5 * low }
    const k = state.sky, mean = (n, a, b, t) => k[n].value.setRGB(...['r', 'g', 'b'].map(q => a[q] * (1 - t) + b[q] * t)); mean('horizon', S.horizonAnti, S.horizonSun, .35); mean('zenith', S.midAnti, S.zenith, .5)
    k.ground.value.setRGB(...['r', 'g', 'b'].map((q, i) => .10 * k.horizon.value[q] + .02 * S.lamps * [1, .8, .55][i]))
  }
}
