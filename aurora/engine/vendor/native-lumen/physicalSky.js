/**
 * Aurora III · PROJECT LIGHT — physical sky model (CPU side).
 *
 * Single-scattering Rayleigh + Mie + ozone atmosphere over a spherical Earth, with a small multiple-scattering
 * term, evaluated in linear Rec.709 RGB. Radiance is in cd/m² (nits) and illuminance in lux, so the light rig,
 * exposure and night lighting all share one scale. The GLSL sky (skyShader.js) mirrors these constants and
 * formulas, so the CPU numbers drive the lights and the GPU draws the same sky.
 *
 * Humidity/haze: Haikou is a humid coastal city; `haze` scales the Mie aerosol density (1 = clear continental,
 * 2–3 = typical humid tropical coast, 5+ = haze before a storm).
 */

export const EARTH_R = 6360e3;
export const ATMO_R = 6460e3;
export const RAYLEIGH = [5.802e-6, 13.558e-6, 33.1e-6];
export const RAYLEIGH_H = 8000;
export const MIE_SCATTER = 3.996e-6;
export const MIE_EXTINCT = 4.44e-6;
export const MIE_H = 1200;
export const MIE_G = 0.8;
export const OZONE = [0.65e-6, 1.881e-6, 0.085e-6];
/** Solar illuminance at the top of the atmosphere (lux), split equally over RGB in luminance terms. */
export const SOLAR_LUX = 127500;
/** Scene unit: three.js light intensity = lux / LUX_SCALE, scene radiance = nits / LUX_SCALE. */
export const LUX_SCALE = 30000;

const LUMA = [0.2126, 0.7152, 0.0722];
export const luminance = (c) => c[0] * LUMA[0] + c[1] * LUMA[1] + c[2] * LUMA[2];

function densities(h) {
  const r = Math.exp(-h / RAYLEIGH_H);
  const m = Math.exp(-h / MIE_H);
  const o = Math.max(0, 1 - Math.abs(h - 25000) / 15000);
  return [r, m, o];
}

function raySphere(oy, dy, radius) {
  // origin (0, oy, 0), direction with vertical component dy (unit); returns far hit distance
  const b = oy * dy;
  const c = oy * oy - radius * radius;
  const disc = b * b - c;
  if (disc < 0) return -1;
  return -b + Math.sqrt(disc);
}

/** Transmittance from altitude h along a direction with cos(zenith) = mu, to the top of the atmosphere. */
export function transmittance(mu, h = 0, haze = 1, steps = 24) {
  const r = EARTH_R + h;
  // ground hit -> no light (sun below the horizon at this point)
  const bq = r * mu;
  const cq = r * r - EARTH_R * EARTH_R;
  if (mu < 0 && bq * bq - cq >= 0) return [0, 0, 0];
  const len = raySphere(r, mu, ATMO_R);
  const ds = len / steps;
  let dr = 0, dm = 0, dO = 0;
  for (let i = 0; i < steps; i++) {
    const t = (i + 0.5) * ds;
    // position along the ray: horizontal offset t*sqrt(1-mu²), vertical r + t*mu
    const px = t * Math.sqrt(Math.max(0, 1 - mu * mu));
    const py = r + t * mu;
    const hh = Math.sqrt(px * px + py * py) - EARTH_R;
    const [a, b, c] = densities(hh);
    dr += a * ds; dm += b * ds; dO += c * ds;
  }
  return [0, 1, 2].map((k) => Math.exp(-(RAYLEIGH[k] * dr + MIE_EXTINCT * haze * dm + OZONE[k] * dO)));
}

const phaseR = (c) => (3 / (16 * Math.PI)) * (1 + c * c);
export function phaseM(c, g = MIE_G) {
  const g2 = g * g;
  return (3 / (8 * Math.PI)) * ((1 - g2) * (1 + c * c)) / ((2 + g2) * Math.pow(1 + g2 - 2 * g * c, 1.5));
}

/**
 * Sky radiance (nits, linear RGB) seen from the ground in direction view (unit [x,y,z], +Y up) with the
 * sun in direction sun. Below the horizon the view ray hits a dark ground (radiance from aerial perspective only).
 */
export function skyRadiance(view, sun, haze = 1, steps = 16, split = null) {
  const mu = Math.max(view[1], -0.2);
  const r0 = EARTH_R + 2;
  let len = raySphere(r0, mu, ATMO_R);
  const bq = r0 * mu, cq = r0 * r0 - EARTH_R * EARTH_R;
  if (mu < 0 && bq * bq - cq >= 0) len = -bq - Math.sqrt(bq * bq - cq);
  len = Math.min(len, 400e3);
  const cosT = view[0] * sun[0] + view[1] * sun[1] + view[2] * sun[2];
  const pr = phaseR(cosT), pm = phaseM(cosT);
  const L = [0, 0, 0];
  const Lm = [0, 0, 0];                    // single Mie without its phase function (split mode)
  let odr = 0, odm = 0, odo = 0;
  for (let i = 0; i < steps; i++) {
    // quadratic step spacing: the 1.2 km Mie layer and the lowest Rayleigh air get most of the samples
    const a0 = i / steps, a1 = (i + 1) / steps;
    const t = len * ((a0 + a1) * 0.5) ** 2;
    const ds = len * (a1 * a1 - a0 * a0);
    // sample at (vx·t, r0 + vy·t, vz·t) with the planet centre at the origin; its local zenith is p / |p|
    const vy = mu, vxz = Math.sqrt(Math.max(0, 1 - vy * vy)), hv = Math.hypot(view[0], view[2]) || 1;
    const px = (view[0] / hv) * vxz * t, pz = (view[2] / hv) * vxz * t, py = r0 + vy * t;
    const rr = Math.sqrt(px * px + py * py + pz * pz);
    const h = rr - EARTH_R;
    const [dR, dM, dO] = densities(h);
    odr += dR * ds; odm += dM * ds; odo += dO * ds;
    const muS = (px * sun[0] + py * sun[1] + pz * sun[2]) / rr;
    const Ts = transmittance(muS, h, haze, 8);
    for (let k = 0; k < 3; k++) {
      const Tv = Math.exp(-(RAYLEIGH[k] * odr + MIE_EXTINCT * haze * odm + OZONE[k] * odo));
      const scat = RAYLEIGH[k] * dR * pr + MIE_SCATTER * haze * dM * pm;
      // multiple scattering: an isotropic share of the single-scattered light, larger in a hazy sky
      const ms = (RAYLEIGH[k] * dR + MIE_SCATTER * haze * dM) * (0.06 + 0.03 * haze) / (4 * Math.PI);
      if (split) {
        L[k] += Tv * Ts[k] * (RAYLEIGH[k] * dR * pr + ms) * ds;
        Lm[k] += Tv * Ts[k] * MIE_SCATTER * haze * dM * ds;
      } else {
        L[k] += Tv * Ts[k] * (scat + ms) * ds;
      }
    }
  }
  if (split) {
    split.mie = Lm.map((v) => v * SOLAR_LUX);
  }
  return L.map((v) => v * SOLAR_LUX);
}

/** Cosine-weighted sky illuminance on a horizontal surface (lux) and the average sky colour. */
export function skyIlluminance(sun, haze = 1, n = 48) {
  const E = [0, 0, 0];
  let wsum = 0;
  for (let i = 0; i < n; i++) {
    // Hammersley over the upper hemisphere, cosine weighted
    const u = (i + 0.5) / n;
    let bits = i;
    bits = ((bits << 16) | (bits >>> 16)) >>> 0;
    bits = (((bits & 0x55555555) << 1) | ((bits & 0xAAAAAAAA) >>> 1)) >>> 0;
    bits = (((bits & 0x33333333) << 2) | ((bits & 0xCCCCCCCC) >>> 2)) >>> 0;
    bits = (((bits & 0x0F0F0F0F) << 4) | ((bits & 0xF0F0F0F0) >>> 4)) >>> 0;
    bits = (((bits & 0x00FF00FF) << 8) | ((bits & 0xFF00FF00) >>> 8)) >>> 0;
    const v = bits / 4294967296;
    const cosT = Math.sqrt(1 - u), sinT = Math.sqrt(u), phi = 2 * Math.PI * v;
    const dir = [sinT * Math.cos(phi), cosT, sinT * Math.sin(phi)];
    const L = skyRadiance(dir, sun, haze, 10);
    for (let k = 0; k < 3; k++) E[k] += L[k];
    wsum += 1;
  }
  // E = π · mean(L) for cosine-weighted samples
  return E.map((v) => (v / wsum) * Math.PI);
}

/**
 * The full light state for a moment: sun, sky, moon and urban night glow, with weather.
 *   sunDir/moonDir: unit [x,y,z]; cloudCover 0..1; rain 0..1; haze as above.
 * Returns lux / nits values and three.js-ready normalized colours.
 */
export function lightState({ sunDir, moonDir = [0, -1, 0], moonIllum = 0, cloudCover = 0.35, rain = 0, haze = 2.2, skyglowLux = 1.2 }) {
  const overcast = Math.min(1, Math.max(cloudCover, rain * 0.9 + cloudCover * 0.3));
  const sunUp = sunDir[1];
  const Tsun = transmittance(sunUp, 2, haze);
  const sunLuxClear = SOLAR_LUX * luminance(Tsun);
  // mean direct-sun transmission through the cumulus field (per-pixel cloud shadows add the pattern on top)
  const cloudT = Math.max(0.04, 1 - 0.82 * Math.pow(overcast, 1.4)) * (1 - rain * 0.85);
  const sunLux = sunLuxClear * cloudT;
  const skyClear = sunUp > -0.2 ? skyIlluminance(sunDir, haze, 32) : [0, 0, 0];
  // under cloud the sky turns grey and its level follows the light the clouds let through (CIE overcast)
  const skyClearLux = luminance(skyClear);
  const overcastLux = (sunLuxClear * Math.max(0, sunUp) * 0.22 + skyClearLux * 0.6) * (1 - rain * 0.82);   // a tropical downpour: ~2–6 klux at mid-afternoon
  const skyLuxDay = skyClearLux * (1 - overcast) + overcastLux * overcast;
  const skyTint = skyClearLux > 1e-6 ? skyClear.map((c) => c / skyClearLux) : [1, 1, 1];
  const grey = [1, 1, 1];
  const skyColor = [0, 1, 2].map((k) => skyTint[k] * (1 - overcast) + grey[k] * overcast);
  // moonlight (full moon ≈ 0.25 lux) and urban skyglow keep night readable and correctly coloured
  const moonLux = Math.max(0, moonDir[1]) > 0 ? 0.26 * moonIllum * Math.min(1, moonDir[1] * 3) * (1 - overcast * 0.8) : 0;
  const glow = skyglowLux * (1 + overcast * 1.6);        // clouds reflect the city back down
  const skyLux = skyLuxDay + glow + moonLux * 0.15;
  const glowColor = [1.0, 0.78, 0.55];                     // sodium/LED mix reflected by humid air
  const night = Math.min(1, glow / Math.max(1e-3, skyLuxDay + glow));
  const skyCol = [0, 1, 2].map((k) => skyColor[k] * (1 - night) + glowColor[k] * night);
  const sunColor = (() => {
    const l = luminance(Tsun);
    return l > 1e-6 ? Tsun.map((c) => c / l) : [1, 0.6, 0.3];
  })();
  return {
    sunDir, moonDir,
    overcast,
    sunColor,                                // linear RGB, luminance 1
    sunLux,                                  // direct, on a surface facing the sun
    sunLuxClear,
    cloudTransmission: cloudT,
    skyLux,                                  // diffuse on a horizontal surface
    skyColor: skyCol,
    moonLux,
    skyglowLux: glow,
    nightFactor: Math.max(0, Math.min(1, (0.05 - sunUp) / 0.17)),
    // the scene's key illuminance on a horizontal surface (incident meter)
    keyLux: sunLux * Math.max(0, sunUp) + skyLux + moonLux * Math.max(0, moonDir[1]),
  };
}

/**
 * Exposure from an incident-light reading (lux), as a light meter would: EV100 = log2(E·100 / 250).
 * three.js exposure = LUX_SCALE / (1.2 · 2^EV100) · 2^compensation. `minEV` keeps night from being pushed to
 * daylight brightness (the eye does not fully adapt either).
 */
export function exposureFromLux(lux, { compensation = 0, minEV = 2.6, maxEV = 16.5 } = {}) {
  const ev = Math.min(maxEV, Math.max(minEV, Math.log2(Math.max(1e-4, lux) * 100 / 250)));
  return { ev100: ev, exposure: (LUX_SCALE / (1.2 * Math.pow(2, ev))) * Math.pow(2, compensation) };
}
