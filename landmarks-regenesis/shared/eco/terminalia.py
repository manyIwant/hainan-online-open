"""Terminalia mantaly (小叶榄仁). Monopodial straight trunk, whorls of horizontal plagiotropic branches -> flat lacy tiers;
small spathulate leaves in rosettes at short-shoot tips (NParks 2762: tiered crown, whorled leaves, pale grey mottled bark)."""
import numpy as np, math
from meshkit import Mesh, tube, blade, norm, rot

STAGES = {
    'young': dict(h=5.0, first=1.6, gap=0.75, per=4, Lb=2.0, rb=0.07, leaf=0.07),
    'adult': dict(h=11.0, first=2.6, gap=1.35, per=5, Lb=4.4, rb=0.17, leaf=0.075),
    'old':   dict(h=14.0, first=3.4, gap=1.35, per=5, Lb=6.5, rb=0.28, leaf=0.075, prof=[1, .97, .85, .6]),
}
def interp(t, xs, ys): return float(np.interp(t, xs, ys))
LEAF_PROF = lambda t: interp(t, [0, .25, .6, .85, 1], [.12, .35, .85, 1.0, .55])  # spathulate: narrow base, broad rounded tip

def build(stage='adult', seed=5, detail=1.0, leafy=1.0):
    P = STAGES[stage]; rng = np.random.default_rng(seed); m = Mesh(); ROSETTES.clear()
    h = P['h']; n = int(h / 0.25)
    pts = np.array([[0.03 * math.sin(i * .4 + seed), 0.03 * math.cos(i * .3), h * i / n] for i in range(n + 1)])
    r = np.array([P['rb'] * (1 - 0.92 * (z / h) ** 0.9) + P['rb'] * 0.35 * math.exp(-z / 0.4) for z in pts[:, 2]])
    tube(m, pts, r, seg=int(12 * detail), mat='bark', vscale=0.8, cap=True)
    z = P['first']; w = 0; ga = math.radians(137.5 / 2)
    while z < h - 0.4:
        tz = (z - P['first']) / max(.1, h - P['first'])
        Lb = P['Lb'] * interp(tz, [0, .5, .85, 1], P.get('prof', [1, .88, .62, .35])) * rng.uniform(.85, 1.1)
        rr = float(np.interp(z, pts[:, 2], r))
        for b in range(P['per']):
            if rng.random() < 0.12 and tz < .8: continue   # missing branches (pruning / breakage) as in street trees
            phi = w * ga * 2.3 + b * 2 * math.pi / P['per'] + rng.normal(0, .15)
            branch(m, np.array([0.0, 0, z]), phi, Lb, rr * 0.55, P, rng, detail, leafy)
        z += P['gap'] * rng.uniform(.85, 1.15); w += 1
    return m

def branch(m, base, phi, Lb, r0, P, rng, detail, leafy):
    hd = np.array([math.cos(phi), math.sin(phi), 0.0])
    k = 10; pts = [base]; d = norm(hd + np.array([0, 0, 0.12])); p = base.copy()
    for j in range(k):
        s = (j + 1) / k
        d = norm(d + np.array([0, 0, -0.05]) + rng.normal(0, 0.04, 3) * np.array([1, 1, .3]))  # slight sag + zigzag (sympodial)
        if s > .2: d[2] = max(min(d[2], 0.08), -0.12)
        if s > .75: d[2] += 0.04
        p = p + d * Lb / k; pts.append(p)
    pts = np.array(pts)
    tube(m, pts, [r0 * (1 - .85 * j / k) + .006 for j in range(k + 1)], seg=6, mat='bark', vscale=0.8)
    # fans of horizontal twigs in the branch plane, alternating sides
    side = norm(np.cross(hd, [0, 0, 1.0]))
    nt = int(Lb * 0.7 / 0.1)
    for q in range(nt):
        t = 0.3 + 0.7 * q / max(1, nt - 1)
        j = min(k - 1, int(t * k)); pos = pts[j] + (pts[j + 1] - pts[j]) * (t * k - j)
        sgn = 1 if q % 2 else -1
        ang = math.radians(rng.uniform(35, 70)) * sgn
        tdir = norm(rot(norm(pts[j + 1] - pts[j]), [0, 0, 1.0], ang) + np.array([0, 0, rng.uniform(-.05, .12)]))
        tl = (interp(t, [0, .5, 1], [0.7, 0.95, 0.5]) * min(1.0, Lb / 3) * rng.uniform(.7, 1.2) + 0.3) * 1.15
        twig(m, pos, tdir, tl, rng, P, detail, leafy, depth=0)
    # terminal rosette on branch tip
    rosette(m, pts[-1], norm(pts[-1] - pts[-2]), P, rng)

def twig(m, pos, d, L, rng, P, detail, leafy, depth):
    k = max(3, int(L / 0.07)); pts = [pos]; p = pos.copy()
    for j in range(k):
        d = norm(d + rng.normal(0, .12, 3) * np.array([1, 1, .2])); p = p + d * L / k; pts.append(p)
    pts = np.array(pts)
    tube(m, pts, list(np.linspace(0.012, 0.004, k + 1)), seg=3, mat='bark')
    # short shoots with rosettes along the twig (sympodial nodes) + tip
    for j in range(1, k + 1):
        rosette(m, pts[j], d, P, rng)
        if rng.random() < 0.3 * leafy: rosette(m, pts[j] + rng.normal(0, .03, 3), d, P, rng)
    if depth == 0:
        for jj in (1, 2):
            if rng.random() < 0.85:
                twig(m, pts[min(jj * k // 3, k - 1)], rot(d, [0, 0, 1.0], (1 if jj == 1 else -1) * rng.uniform(.5, 1.0)), L * .5, rng, P, detail, leafy, 1)

ROSETTES = []
def rosette(m, c, d, P, rng):
    """Record a rosette instance (position, facing, scale); geometry comes from rosette_mesh variants."""
    up = norm(np.array([0, 0, 1.0]) + rng.normal(0, .25, 3))
    ROSETTES.append((c, up, P['leaf'] / 0.075 * rng.uniform(.8, 1.2)))

def rosette_mesh(seed, n_leaf=None, leaf=0.085):
    rng = np.random.default_rng(seed); m = Mesh()
    n = n_leaf or int(rng.integers(5, 8)); base_ang = rng.uniform(0, 2 * math.pi)
    g = np.array([0.33, 0.52, 0.085]) * rng.uniform(.85, 1.12)
    odd = rng.integers(n) if seed % 4 == 0 else -1
    tube(m, [np.zeros(3), np.array([0, 0, 0.02])], [0.004, 0.003], seg=3, mat='bark')
    for i in range(n):
        a = base_ang + i * 2 * math.pi / n + rng.normal(0, .2)
        ld = norm(np.array([math.cos(a), math.sin(a), rng.uniform(.05, .35)]))
        L = leaf * rng.uniform(.75, 1.25)
        col = g * rng.uniform(.9, 1.1)
        if i == odd: col = np.array([0.40, 0.18, 0.06]) if seed % 8 == 0 else np.array([0.40, 0.40, 0.08])
        blade(m, np.array([0, 0, 0.02]) + ld * 0.004, ld, np.cross(ld, [0, 0, 1.0]) + 1e-9, L, L * 0.38, LEAF_PROF, k=3, fold=0.12,
              droop=0.25, mat='leaf', color=(*col, 1), up=np.array([0, 0, 1.0]))
    return m
