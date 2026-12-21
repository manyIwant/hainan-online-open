"""Cocos nucifera (椰子) — Haikou street / coastal coconut palm. Parameters follow CTAHR CFT + field habit."""
import numpy as np, math
from meshkit import Mesh, tube, blade, ellipsoid, norm, rot

STAGES = {
    # trunk height m, lean deg at base, live fronds, frond length m, leaflet max m, dead hanging fronds, nut clusters
    'young':  dict(h=1.6, lean=4, fronds=18, L=4.2, lmax=0.85, dead=1, nuts=0, rbase=0.30, rtop=0.17, droop=0.8),
    'adult':  dict(h=8.5, lean=14, fronds=28, L=5.0, lmax=1.0, dead=3, nuts=3, rbase=0.24, rtop=0.135, droop=1.25),
    'old':    dict(h=15.5, lean=20, fronds=22, L=4.4, lmax=0.85, dead=2, nuts=2, rbase=0.22, rtop=0.115, droop=1.15),
}

def interp(t, xs, ys): return float(np.interp(t, xs, ys))

def build(stage='adult', seed=3, detail=1.0):
    P = STAGES[stage]; rng = np.random.default_rng(seed); m = Mesh()
    # ---- trunk: leans at base then sweeps toward vertical (wind-trained coastal habit)
    az = rng.uniform(0, 2 * math.pi); lean = math.radians(P['lean'])
    n = max(6, int(P['h'] / 0.2)); pts = [np.zeros(3)]; d = np.array([math.sin(lean) * math.cos(az), math.sin(lean) * math.sin(az), math.cos(lean)])
    for i in range(1, n + 1):
        s = i / n
        tgt = np.array([0, 0, 1.0]) + np.array([math.cos(az), math.sin(az), 0]) * 0.15 * math.sin(s * 5 + seed)
        d = norm(d + (norm(tgt) - d) * (0.035 if stage != 'young' else 0.1) + rng.normal(0, 0.006, 3))
        pts.append(pts[-1] + d * P['h'] / n)
    pts = np.array(pts); L = np.linspace(0, P['h'], len(pts))
    r = P['rtop'] + (P['rbase'] - P['rtop']) * np.exp(-L / 0.55) + 0.01 * np.sin(L * 1.3 + seed)
    r[-3:] *= np.array([1.05, 1.1, 1.12])  # slight swelling under crown
    tube(m, pts, r, seg=int(14 * detail) + 2, mat='trunk', vscale=1.0, uscale=1.0,
         radial=lambda i, t: 1 + 0.03 * math.sin(3 * t + i * 0.2))
    top = pts[-1]; up = norm(pts[-1] - pts[-3])
    # ---- crown boot: fibrous leaf-sheath mass
    boot = [top - up * 0.25 + up * k * 0.16 for k in range(7)]
    tube(m, boot, [P['rtop'] * 1.15, P['rtop'] * 1.45, P['rtop'] * 1.7, P['rtop'] * 1.7, P['rtop'] * 1.45, P['rtop'] * 1.0, 0.04],
         seg=14, mat='sheath', vscale=2.0, uscale=2.0, radial=lambda i, t: 1 + 0.12 * math.sin(7 * t + i))
    crown = top + up * 0.55
    # ---- fronds (golden-angle phyllotaxis; age 0 = spear leaf)
    nf = P['fronds']; ga = math.radians(137.508)
    for i in range(nf):
        a = i / (nf - 1); phi = i * ga + rng.uniform(-.1, .1)
        side_h = np.array([math.cos(phi), math.sin(phi), 0])
        base = crown - up * (0.9 * a) + side_h * (0.10 + 0.18 * a)
        elev0 = math.radians(interp(a, [0, .15, .5, .85, 1], [80, 52, 18, -12, -38]) + rng.normal(0, 5))
        Lf = P['L'] * interp(a, [0, .12, .3, 1], [.55, .85, 1, .92]) * rng.uniform(.92, 1.06)
        droop = P['droop'] * interp(a, [0, .3, 1], [.15, .55, 1.0]) * rng.uniform(.85, 1.15)
        frond(m, base, side_h, elev0, Lf, droop, a, P, rng, detail)
    # ---- dead fronds hanging against trunk
    for k in range(P['dead']):
        phi = rng.uniform(0, 2 * math.pi); side_h = np.array([math.cos(phi), math.sin(phi), 0])
        frond(m, crown - up * 1.0 + side_h * 0.2, side_h, math.radians(rng.uniform(-80, -65)), P['L'] * 0.8, 0.2, 1.0, P, rng, detail * 0.6, dead=True)
    # ---- nut clusters tucked under the mid fronds
    for c in range(P['nuts']):
        phi = c * 2.2 + rng.uniform(0, 1); sh = np.array([math.cos(phi), math.sin(phi), 0])
        cc = crown - up * 0.75 + sh * 0.35
        stalk = [crown - up * 0.4 + sh * 0.15, cc + up * 0.1, cc - up * 0.15 + sh * 0.1]
        tube(m, stalk, [0.03, 0.025, 0.02], seg=5, mat='stalk', color=(0.55, 0.42, 0.12, 1))
        for k in range(int(rng.integers(6, 11))):
            off = rng.normal(0, 1, 3) * np.array([.18, .18, .14]) + sh * 0.12
            col = (0.13, 0.24, 0.04, 1) if rng.random() < .8 else (0.45, 0.34, 0.06, 1)
            ellipsoid(m, cc + off, (0.11, 0.11, 0.13), axis=norm(-up + rng.normal(0, .4, 3)), mat='nut', color=col)
    return m

def frond(m, base, side_h, elev0, Lf, droop, a, P, rng, detail, dead=False):
    # rachis as a gravity-bent curve
    k = 16; d = norm(side_h * math.cos(elev0) + np.array([0, 0, 1.0]) * math.sin(elev0)); p = base.copy(); pts = [p]
    for j in range(k):
        s = (j + 1) / k
        d = norm(d + np.array([0, 0, -1.0]) * droop * 2.2 / k * (0.4 + s))
        p = p + d * Lf / k; pts.append(p)
    pts = np.array(pts)
    pet = 0.22
    rr = [interp(j / k, [0, .1, .25, 1], [0.085, .05, .04, .008]) for j in range(k + 1)]
    rcol = (0.30, 0.27, 0.11, 1) if not dead else (0.25, 0.18, 0.10, 1)
    tube(m, pts, rr, seg=6, mat='rachis', color=rcol, vscale=0.5)
    # leaflets
    npairs = int(round((95 if not dead else 60) * detail))
    seglen = np.linalg.norm(np.diff(pts, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seglen)])
    lmax = P['lmax'] * (0.75 + 0.25 * min(1, Lf / P['L']))
    for side in (-1, 1):
        for q in range(npairs):
            t = (q + rng.uniform(-.3, .3)) / npairs
            if rng.random() < (0.03 if not dead else 0.15): continue
            sl = cum[-1] * (pet + (1 - pet) * t)
            j = min(k - 1, np.searchsorted(cum, sl) - 1); f = (sl - cum[j]) / max(seglen[j], 1e-6)
            pos = pts[j] + (pts[j + 1] - pts[j]) * f
            T = norm(pts[j + 1] - pts[j]); S = norm(np.cross(T, [0, 0, 1.0])) * side
            if np.linalg.norm(np.cross(T, [0, 0, 1.0])) < 1e-3: S = norm(np.cross(T, [1, 0, 0])) * side
            U = norm(np.cross(S * side, T))
            tw = (0.2 + 0.9 * a) * t * side * 0.9
            S = rot(S, T, tw); U = rot(U, T, tw)
            ln = lmax * interp(t, [0, .3, .65, 1], [.55, 1, .82, .22]) * rng.uniform(.9, 1.08)
            if rng.random() < (0.07 if not dead else 0.3): ln *= rng.uniform(.35, .8)   # torn / wind-shredded
            alpha = math.radians(interp(t, [0, 1], [62, 40]) + rng.normal(0, 4))
            beta = math.radians(interp(a, [0, .4, 1], [14, -22, -58]) + rng.normal(0, 9) if not dead else rng.uniform(-90, -60))
            dirv = norm(T * math.cos(alpha) + (S * math.cos(beta) + U * math.sin(beta)) * math.sin(alpha))
            w = 0.034 * rng.uniform(.85, 1.1) * (0.8 if dead else 1)
            if dead:
                c0 = np.array([0.30, 0.22, 0.12]) * rng.uniform(.8, 1.1)
                col = lambda tt, c0=c0: (*c0, 1)
            else:
                g = np.array([0.22, 0.31, 0.05]) * rng.uniform(.82, 1.12)
                old = np.array([0.40, 0.36, 0.07]); g = g + (old - g) * max(0, a - .65) * 2.0
                tipb = max(0, a - .55) * 1.4 * rng.uniform(.3, 1)
                col = lambda tt, g=g, tipb=tipb: (*(g + (np.array([0.30, 0.20, 0.08]) - g) * min(1, tipb * max(0, tt - .7) * 3.3)), 1)
            blade(m, pos, dirv, S * math.cos(beta) * 0 + np.cross(dirv, U) + 1e-9, ln, w,
                  lambda tt: interp(tt, [0, .1, .65, 1], [.3, 1, .8, .03]), k=max(3, int(5 * detail)),
                  fold=0.35, droop=(0.35 + 0.9 * a) * (1.6 if dead else 1), mat='leaflet', color=col, up=U)
