"""Ficus microcarpa (小叶榕 / 细叶榕). Short fluted trunk of fused stems, heavy spreading limbs, dense dark glossy dome,
curtains of rusty aerial roots, some grown into prop trunks (old-town habit). Leaves elliptic-obovate <=12x9 cm, typically 5-8 cm."""
import numpy as np, math
from meshkit import Mesh, tube, blade, norm, rot

STAGES = {
    'young': dict(trunk_h=2.0, r=0.18, limbs=4, limbL=3.2, depth=3, roots=0, props=0, leaf=0.06),
    'street': dict(trunk_h=2.8, r=0.38, limbs=5, limbL=5.2, depth=4, roots=60, props=0, leaf=0.06, trim=2.3),
    'old': dict(trunk_h=3.0, r=0.75, limbs=7, limbL=5.0, depth=5, roots=90, props=6, leaf=0.065),
}
def interp(t, xs, ys): return float(np.interp(t, xs, ys))
LEAF = lambda t: interp(t, [0, .15, .5, .8, 1], [.15, .6, 1, .85, .1])

CLUMPS = []
def build(stage='old', seed=9, detail=1.0):
    P = STAGES[stage]; rng = np.random.default_rng(seed); m = Mesh(); roots = []; CLUMPS.clear()
    th = P['trunk_h']; n = 14
    pts = np.array([[0.05 * math.sin(i * .5), 0.04 * math.cos(i * .4), th * 1.1 * i / n] for i in range(n + 1)])
    R = P['r']; lobes = int(rng.integers(5, 8)); ph = rng.uniform(0, 6)
    def flute(i, t):
        z = pts[i, 2]
        return 1 + 0.16 * math.sin(lobes * t + ph + z * 0.6) + 0.07 * math.sin(2 * lobes * t + 1.3) + 0.9 * math.exp(-z / 0.35) * (0.6 + 0.4 * math.sin(lobes * t + ph))
    radii = [R * (1 - 0.18 * i / n) for i in range(n + 1)]
    tube(m, pts, radii, seg=int(36 * detail), mat='bark', radial=flute, vscale=0.6, uscale=3)
    top = pts[-1]
    for l in range(P['limbs']):
        phi = l * 2 * math.pi / P['limbs'] + rng.normal(0, .25)
        z0 = th * rng.uniform(.75, 1.0)
        elev = math.radians(rng.uniform(30, 55))
        start = np.array([0, 0, z0]) + np.array([math.cos(phi), math.sin(phi), 0]) * R * 0.5
        limb(m, start, phi, elev, P['limbL'] * rng.uniform(.8, 1.15), R * 0.45, 0, P, rng, detail, roots)
    # aerial roots: pendulous strands in bundles hanging from limb undersides
    rr = rng.permutation(len(roots))[:int(P['roots'] * detail)]
    for idx in rr:
        p = roots[idx]
        for s in range(int(rng.integers(2, 12))):
            q = p + rng.normal(0, .12, 3) * np.array([1, 1, 0])
            ground = 0.16; length = (q[2] - ground) * min(1.0, rng.uniform(.1, 1.0) ** 0.7)
            if 'trim' in P: length = min(length, max(0.2, q[2] - P['trim']))
            k = max(3, int(length / 0.4)); pts_r = [q]
            for j in range(k):
                pts_r.append(pts_r[-1] + np.array([rng.normal(0, .02), rng.normal(0, .02), -length / k]))
            tube(m, pts_r, list(np.linspace(0.012, 0.005, k + 1)), seg=3, mat='root', color=(0.36, 0.27, 0.19, 1))
    # prop roots: aerial roots that reached the ground and thickened into secondary trunks
    for k in range(P['props']):
        p = roots[int(rng.integers(len(roots)))] if roots else top
        q = np.array([p[0], p[1], 0.0]); r0 = rng.uniform(.06, .16)
        line = [q + np.array([0, 0, z]) + rng.normal(0, .02, 3) * np.array([1, 1, 0]) for z in np.linspace(0, p[2], 8)]
        tube(m, line, [r0 * 1.5] + [r0] * 6 + [r0 * .7], seg=10, mat='bark', vscale=.6,
             radial=lambda i, t: 1 + 0.12 * math.sin(4 * t + i))
    return m

def limb(m, start, phi, elev, L, r0, depth, P, rng, detail, roots):
    k = max(3, int(L / 0.45)); d = np.array([math.cos(phi) * math.cos(elev), math.sin(phi) * math.cos(elev), math.sin(elev)])
    pts = [start]; p = start.copy()
    want = [0.05, 0.22, 0.32, 0.35, 0.35, 0.35][depth]          # scaffold limbs level off; outer shoots turn up to the light
    for j in range(k):
        s = (j + 1) / k
        d = norm(d + np.array([0, 0, (want - d[2]) * 0.18]) + rng.normal(0, .07, 3))
        p = p + d * L / k; pts.append(p)
    pts = np.array(pts); radii = [max(0.004, r0 * (1 - 0.6 * j / k)) for j in range(k + 1)]
    tube(m, pts, radii, seg=max(4, int((16 - 3 * depth) * detail)), mat='bark', vscale=0.6, uscale=2 if depth == 0 else 1, cap=True)
    if depth <= 1:
        for j in range(1, k): roots.append(pts[j] - np.array([0, 0, radii[j]]))
    if depth < P['depth']:
        # apical continuation (no blunt ends) + laterals
        limb(m, pts[-1], math.atan2(d[1], d[0]) + rng.normal(0, .25), math.asin(max(-1, min(1, d[2]))) + rng.normal(0, .15),
             L * rng.uniform(.55, .7), radii[-1] * 0.95, depth + 1, P, rng, detail, roots)
        nch = int(rng.integers(1, 3)) + (2 if depth == 0 else 1 if depth == 1 else 0)
        for c in range(nch):
            t = rng.uniform(.25, .9); j = min(k - 1, int(t * k))
            cphi = math.atan2(d[1], d[0]) + rng.choice([-1, 1]) * rng.uniform(.5, 1.3)
            celev = math.radians(rng.uniform(10, 50) + 8 * depth)
            limb(m, pts[j], cphi, celev, L * rng.uniform(.45, .65), radii[j] * .6, depth + 1, P, rng, detail, roots)
    if depth >= P['depth'] - 1:
        for j in range(1, k + 1):
            for c in range(2 if depth == P['depth'] else 1):
                off = rng.normal(0, .25, 3) + d * 0.2 + np.array([0, 0, 0.15])
                CLUMPS.append((pts[j] + off, norm(d + np.array([0, 0, .8]) + rng.normal(0, .4, 3)), rng.uniform(.75, 1.3)))

def cluster(m, c, rng, P, detail):
    d = norm(rng.normal(0, 1, 3) + np.array([0, 0, 0.6])); L = rng.uniform(.25, .5)
    base = c + rng.normal(0, .12, 3); tip = base + d * L
    tube(m, [base, tip], [0.006, 0.003], seg=3, mat='bark')
    nl = int(rng.integers(14, 26) * detail)
    g = np.array([0.07, 0.15, 0.035]) * rng.uniform(.8, 1.25)
    young = rng.random() < .12
    for i in range(nl):
        t = (i + .5) / nl; pos = base + (tip - base) * t
        a = i * 2.4; out = norm(np.cross(d, [math.cos(a), math.sin(a), 0.3]))
        ld = norm(out + d * 0.4 + np.array([0, 0, 0.1])); ll = P['leaf'] * rng.uniform(.75, 1.25) * (0.75 if t > .8 else 1)
        col = g if not (young and t > .55) else np.array([0.13, 0.22, 0.05])
        blade(m, pos, ld, np.cross(ld, [0, 0, 1.0]) + 1e-9, ll, ll * 0.32, LEAF, k=2, fold=0.08, droop=0.4,
              mat='leaf', color=(*(col * rng.uniform(.9, 1.1)), 1), up=np.array([0, 0, 1.0]))

def clump_mesh(seed, P=STAGES['old'], nleaf=170, R=0.5):
    """One reusable foliage clump: short twigs radiating from a node, leaves crowded toward the outer shell."""
    rng = np.random.default_rng(seed); m = Mesh()
    for t in range(9):
        d = norm(rng.normal(0, 1, 3) + np.array([0, 0, 0.9])); L = R * rng.uniform(.6, 1.0)
        tube(m, [np.zeros(3), d * L], [0.008, 0.003], seg=3, mat='bark')
    g = np.array([0.07, 0.15, 0.035])
    for i in range(nleaf):
        v = norm(rng.normal(0, 1, 3) + np.array([0, 0, 0.7]))
        pos = v * R * rng.uniform(.45, 1.0) ** 0.5
        ld = norm(v + rng.normal(0, .5, 3) + np.array([0, 0, .2])); ll = P['leaf'] * rng.uniform(.75, 1.25)
        col = g * rng.uniform(.75, 1.25)
        if rng.random() < .06: col = np.array([0.14, 0.23, 0.05])     # flush of new leaves
        if rng.random() < .03: col = np.array([0.30, 0.26, 0.06])     # yellowing old leaf
        blade(m, pos, ld, np.cross(ld, [0, 0, 1.0]) + 1e-9, ll, ll * 0.32, LEAF, k=2, fold=0.08, droop=0.4,
              mat='leaf', color=(*col, 1), up=np.array([0, 0, 1.0]))
    return m
