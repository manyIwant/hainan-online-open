"""Roystonea regia (王棕 / 大王椰子). Smooth concrete-grey trunk with mid bulge, glossy green crownshaft, plumose arching fronds."""
import numpy as np, math
from meshkit import Mesh, tube, blade, norm, rot

STAGES = {
    'young': dict(h=3.0, shaft=1.1, fronds=10, L=3.0, lmax=0.75, rb=0.26, bulge=0.06, bulge_at=0.45),
    'adult': dict(h=12.5, shaft=1.9, fronds=15, L=3.8, lmax=0.9, rb=0.27, bulge=0.07, bulge_at=0.55),
    'old':   dict(h=19.0, shaft=1.8, fronds=13, L=3.6, lmax=0.85, rb=0.26, bulge=0.05, bulge_at=0.5),
}
def interp(t, xs, ys): return float(np.interp(t, xs, ys))

def build(stage='adult', seed=7, detail=1.0):
    P = STAGES[stage]; rng = np.random.default_rng(seed); m = Mesh()
    n = max(8, int(P['h'] / 0.25)); h = P['h']
    pts = np.array([[0.02 * math.sin(i * 0.3 + seed), 0.02 * math.cos(i * 0.2), h * i / n] for i in range(n + 1)])
    z = pts[:, 2] / h
    # flared base, bulge around bulge_at, taper to 0.75 under crownshaft (NParks: bulges slightly toward middle)
    r = P['rb'] * (0.82 + 0.35 * np.exp(-pts[:, 2] / 0.45) + P['bulge'] / P['rb'] * 2.2 * np.exp(-((z - P['bulge_at']) / 0.22) ** 2) - 0.08 * z)
    tube(m, pts, r, seg=int(16 * detail), mat='trunk', vscale=1.0)
    top = pts[-1]; up = np.array([0, 0, 1.0])
    # crownshaft: smooth glossy green, slightly wider than trunk top, tapering to the frond insertion
    sl = P['shaft']; cs = [top + up * sl * k / 8 for k in range(9)]
    cr = [r[-1] * 1.05, r[-1] * 1.18, r[-1] * 1.22, r[-1] * 1.2, r[-1] * 1.15, r[-1] * 1.08, r[-1] * 0.98, r[-1] * 0.85, r[-1] * 0.6]
    tube(m, cs, cr, seg=16, mat='crownshaft', color=(1, 1, 1, 1), vscale=0.6)
    # ring where shaft meets trunk (leaf scar band)
    tube(m, [top - up * 0.02, top + up * 0.04], [r[-1] * 1.07, r[-1] * 1.07], seg=16, mat='trunk', color=(0.8, 0.78, 0.72, 1))
    crown = top + up * sl
    nf = P['fronds']; ga = math.radians(137.508)
    for i in range(nf):
        a = i / (nf - 1); phi = i * ga
        sh = np.array([math.cos(phi), math.sin(phi), 0])
        base = crown - up * 0.35 * a + sh * 0.05
        elev0 = math.radians(interp(a, [0, .2, .6, 1], [84, 65, 40, 15]) + rng.normal(0, 4))
        Lf = P['L'] * interp(a, [0, .15, .35, 1], [.6, .9, 1, .95]) * rng.uniform(.93, 1.05)
        droop = interp(a, [0, .3, 1], [.5, 1.3, 2.4]) * rng.uniform(.9, 1.1)
        frond(m, base, sh, elev0, Lf, droop, a, P, rng, detail)
    return m

def frond(m, base, sh, elev0, Lf, droop, a, P, rng, detail):
    k = 18; d = norm(sh * math.cos(elev0) + np.array([0, 0, 1.0]) * math.sin(elev0)); p = base.copy(); pts = [p]
    for j in range(k):
        s = (j + 1) / k; d = norm(d + np.array([0, 0, -1.0]) * droop * 1.6 / k * (0.3 + 1.2 * s)); p = p + d * Lf / k; pts.append(p)
    pts = np.array(pts)
    tube(m, pts, [interp(j / k, [0, .08, .3, 1], [.07, .04, .025, .006]) for j in range(k + 1)], seg=6, mat='rachis', color=(0.36, 0.40, 0.16, 1), vscale=.5)
    seglen = np.linalg.norm(np.diff(pts, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seglen)])
    npairs = int(110 * detail); pet = 0.12
    for side in (-1, 1):
        for q in range(npairs):
            t = (q + rng.uniform(-.3, .3)) / npairs
            if rng.random() < .02: continue
            sl = cum[-1] * (pet + (1 - pet) * t); j = min(k - 1, np.searchsorted(cum, sl) - 1); f = (sl - cum[j]) / max(seglen[j], 1e-6)
            pos = pts[j] + (pts[j + 1] - pts[j]) * f
            T = norm(pts[j + 1] - pts[j]); S = norm(np.cross(T, [0, 0, 1.0])) * side; U = norm(np.cross(S * side, T))
            ln = P['lmax'] * interp(t, [0, .25, .6, 1], [.6, 1, .85, .25]) * rng.uniform(.9, 1.08)
            # plumose: leaflets inserted in several ranks (up / level / down) -> feathery, not a flat comb
            rank = q % 3
            beta = math.radians([42, 5, -38][rank] + rng.normal(0, 8) - 15 * a)
            alpha = math.radians(interp(t, [0, 1], [70, 45]) + rng.normal(0, 5))
            dirv = norm(T * math.cos(alpha) + (S * math.cos(beta) + U * math.sin(beta)) * math.sin(alpha))
            g = np.array([0.12, 0.22, 0.04]) * rng.uniform(.85, 1.12) + np.array([0.06, 0.04, 0.0]) * a
            blade(m, pos, dirv, np.cross(dirv, U) + 1e-9, ln, 0.03 * rng.uniform(.85, 1.1),
                  lambda tt: interp(tt, [0, .1, .7, 1], [.35, 1, .75, .02]), k=max(3, int(5 * detail)),
                  fold=0.25, droop=1.0 + 0.6 * t, mat='leaflet', color=(*g, 1), up=U)
