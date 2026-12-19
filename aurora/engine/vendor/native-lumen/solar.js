/**
 * Aurora III · PROJECT LIGHT — sun and moon position for Haikou.
 *
 * NOAA solar position algorithm (Meeus-based, accurate to ~0.01° for 1950–2050) and a low-precision lunar
 * position (Meeus ch. 47 leading terms, ~0.3°). Pure functions, no three.js: unit-tested in Node.
 *
 * Aurora frame: +X east, +Y up, +Z south.
 */

export const HAIKOU = { lat: 20.0466, lon: 110.3372, utcOffsetH: 8 };

const D2R = Math.PI / 180;
const R2D = 180 / Math.PI;

function julianDay(y, m, d, hUtc) {
  if (m <= 2) { y -= 1; m += 12; }
  const A = Math.floor(y / 100);
  const B = 2 - A + Math.floor(A / 4);
  return Math.floor(365.25 * (y + 4716)) + Math.floor(30.6001 * (m + 1)) + d + B - 1524.5 + hUtc / 24;
}

/** Days and hours as a Julian day; localHours may run past 24 or below 0 (rolls over). */
export function julianDayLocal(date, localHours, utcOffsetH = HAIKOU.utcOffsetH) {
  return julianDay(date.year, date.month, date.day, localHours - utcOffsetH);
}

/** Azimuth (deg, clockwise from north) and elevation (deg, refraction-corrected) of the sun. */
export function solarPosition(jd, lat = HAIKOU.lat, lon = HAIKOU.lon) {
  const T = (jd - 2451545.0) / 36525;
  const L0 = ((280.46646 + T * (36000.76983 + T * 0.0003032)) % 360 + 360) % 360;
  const M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
  const e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
  const C = Math.sin(M * D2R) * (1.914602 - T * (0.004817 + 0.000014 * T))
    + Math.sin(2 * M * D2R) * (0.019993 - 0.000101 * T) + Math.sin(3 * M * D2R) * 0.000289;
  const trueLong = L0 + C;
  const omega = 125.04 - 1934.136 * T;
  const lambda = trueLong - 0.00569 - 0.00478 * Math.sin(omega * D2R);
  const eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60;
  const eps = eps0 + 0.00256 * Math.cos(omega * D2R);
  const decl = Math.asin(Math.sin(eps * D2R) * Math.sin(lambda * D2R)) * R2D;
  const y = Math.tan((eps / 2) * D2R) ** 2;
  const eqTime = 4 * R2D * (y * Math.sin(2 * L0 * D2R) - 2 * e * Math.sin(M * D2R)
    + 4 * e * y * Math.sin(M * D2R) * Math.cos(2 * L0 * D2R) - 0.5 * y * y * Math.sin(4 * L0 * D2R)
    - 1.25 * e * e * Math.sin(2 * M * D2R));
  const utcMin = ((jd + 0.5) % 1) * 1440;
  const tst = ((utcMin + eqTime + 4 * lon) % 1440 + 1440) % 1440;
  let ha = tst / 4 - 180;
  if (ha < -180) ha += 360;
  return horizontal(lat, decl, ha, true);
}

function horizontal(lat, declDeg, haDeg, refract) {
  const cz = Math.sin(lat * D2R) * Math.sin(declDeg * D2R)
    + Math.cos(lat * D2R) * Math.cos(declDeg * D2R) * Math.cos(haDeg * D2R);
  const zen = Math.acos(Math.max(-1, Math.min(1, cz))) * R2D;
  let elev = 90 - zen;
  if (refract && elev > -0.575) {
    const te = Math.tan(elev * D2R);
    let r;
    if (elev > 5) r = 58.1 / te - 0.07 / te ** 3 + 0.000086 / te ** 5;
    else if (elev > -0.575) r = 1735 + elev * (-518.2 + elev * (103.4 + elev * (-12.79 + elev * 0.711)));
    elev += r / 3600;
  }
  const az = (Math.atan2(
    Math.sin(haDeg * D2R),
    Math.cos(haDeg * D2R) * Math.sin(lat * D2R) - Math.tan(declDeg * D2R) * Math.cos(lat * D2R),
  ) * R2D + 180 + 360) % 360;
  return { azimuth: az, elevation: elev, declination: declDeg, hourAngle: haDeg };
}

/** Low-precision moon: azimuth/elevation and illuminated fraction. */
export function lunarPosition(jd, lat = HAIKOU.lat, lon = HAIKOU.lon) {
  const T = (jd - 2451545.0) / 36525;
  const Lp = 218.3164477 + 481267.88123421 * T;
  const D = 297.8501921 + 445267.1114034 * T;
  const M = 357.5291092 + 35999.0502909 * T;
  const Mp = 134.9633964 + 477198.8675055 * T;
  const F = 93.272095 + 483202.0175233 * T;
  const lon_ = Lp + 6.289 * Math.sin(Mp * D2R) + 1.274 * Math.sin((2 * D - Mp) * D2R)
    + 0.658 * Math.sin(2 * D * D2R) + 0.214 * Math.sin(2 * Mp * D2R) - 0.186 * Math.sin(M * D2R);
  const lat_ = 5.128 * Math.sin(F * D2R);
  const eps = 23.439 - 0.0000004 * (jd - 2451545.0);
  const ra = Math.atan2(Math.sin(lon_ * D2R) * Math.cos(eps * D2R) - Math.tan(lat_ * D2R) * Math.sin(eps * D2R), Math.cos(lon_ * D2R)) * R2D;
  const dec = Math.asin(Math.sin(lat_ * D2R) * Math.cos(eps * D2R) + Math.cos(lat_ * D2R) * Math.sin(eps * D2R) * Math.sin(lon_ * D2R)) * R2D;
  const gmst = (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360;
  const ha = ((gmst + lon - ra) % 360 + 540) % 360 - 180;
  const pos = horizontal(lat, dec, ha, false);
  const phaseAngle = 180 - D % 360 - 6.289 * Math.sin(Mp * D2R) + 2.1 * Math.sin(M * D2R);
  pos.illumination = (1 + Math.cos(phaseAngle * D2R)) / 2;
  return pos;
}

/** Azimuth/elevation (deg) -> unit vector in the Aurora frame (+X east, +Y up, +Z south). */
export function directionFromAzEl(azimuthDeg, elevationDeg) {
  const a = azimuthDeg * D2R, e = elevationDeg * D2R;
  return [Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)];
}

/** Sun and moon for a Haikou calendar date and local clock time (hours, UTC+8). */
export function skyBodies(date, localHours) {
  const jd = julianDayLocal(date, localHours);
  const sun = solarPosition(jd);
  const moon = lunarPosition(jd);
  return {
    jd,
    sun: { ...sun, dir: directionFromAzEl(sun.azimuth, sun.elevation) },
    moon: { ...moon, dir: directionFromAzEl(moon.azimuth, moon.elevation) },
  };
}
