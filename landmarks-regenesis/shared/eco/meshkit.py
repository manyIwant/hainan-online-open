"""Mesh accumulation helpers (numpy) for procedural Hainan trees. Original code, no external assets."""
import numpy as np, math

def norm(v):
    v = np.asarray(v, float); n = np.linalg.norm(v, axis=-1, keepdims=True); n[n == 0] = 1; return v / n

class Mesh:
    """Accumulates verts/faces with per-face material slot, per-vertex colour (RGB + 'age' in A) and UVs (per loop)."""
    def __init__(self):
        self.V = []; self.F = []; self.M = []; self.C = []; self.UV = []; self.nv = 0
        self.slots = {}
    def slot(self, name):
        return self.slots.setdefault(name, len(self.slots))
    def add(self, verts, faces, uv=None, color=(1, 1, 1, 1), mat='default'):
        """verts (n,3); faces list of index tuples local; uv per-vertex (n,2); color per vertex (n,4) or single."""
        verts = np.asarray(verts, float); n = len(verts)
        off = self.nv
        self.V.append(verts)
        self.F.append([tuple(int(i) + off for i in f) for f in faces])
        self.M.append(np.full(len(faces), self.slot(mat), np.int32))
        col = np.asarray(color, float)
        if col.ndim == 1: col = np.tile(col, (n, 1))
        self.C.append(col)
        self.UV.append(np.zeros((n, 2)) if uv is None else np.asarray(uv, float))
        self.nv += n
    def merge(self):
        V = np.concatenate(self.V); F = [f for fs in self.F for f in fs]; M = np.concatenate(self.M)
        C = np.concatenate(self.C); UV = np.concatenate(self.UV)
        return V, F, M, C, UV

def frames(path):
    """Parallel-transport frames along a polyline."""
    path = np.asarray(path, float); n = len(path)
    T = np.zeros((n, 3))
    T[1:-1] = path[2:] - path[:-2]; T[0] = path[1] - path[0]; T[-1] = path[-1] - path[-2]
    T = norm(T)
    N = np.zeros((n, 3)); B = np.zeros((n, 3))
    up = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0, 0])
    N[0] = norm(np.cross(np.cross(T[0], up), T[0]))
    for i in range(1, n):
        v = np.cross(T[i - 1], T[i]); s = np.linalg.norm(v)
        if s < 1e-8: N[i] = N[i - 1]
        else:
            ax = v / s; ang = math.asin(min(1, s))
            if np.dot(T[i - 1], T[i]) < 0: ang = math.pi - ang
            N[i] = rot(N[i - 1], ax, ang)
        N[i] = norm(N[i] - T[i] * np.dot(N[i], T[i]))
    B = np.cross(T, N)
    return T, N, B

def rot(v, axis, ang):
    axis = norm(axis); c, s = math.cos(ang), math.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1 - c)

def tube(mesh, path, radii, seg=8, mat='bark', color=(1, 1, 1, 1), uscale=1.0, vscale=1.0, cap=False,
         radial=None, v0=0.0):
    """Tube along path. radial(i, theta)->multiplier lets us flute/buttress. UV: u around (0..uscale), v = arclength*vscale."""
    path = np.asarray(path, float); n = len(path)
    T, N, B = frames(path)
    th = np.linspace(0, 2 * math.pi, seg + 1)
    verts = []; uv = []
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    for i in range(n):
        for j, t in enumerate(th):
            r = radii[i] * (radial(i, t) if radial else 1.0)
            verts.append(path[i] + (N[i] * math.cos(t) + B[i] * math.sin(t)) * r)
            uv.append((j / seg * uscale, v0 + L[i] * vscale))
    faces = []
    for i in range(n - 1):
        for j in range(seg):
            a = i * (seg + 1) + j; b = a + 1; c = a + seg + 1; d = c + 1
            faces.append((a, b, d, c))
    if cap:
        verts.append(path[-1]); uv.append((0.5, L[-1] * vscale)); ci = len(verts) - 1
        for j in range(seg):
            a = (n - 1) * (seg + 1) + j
            faces.append((a, a + 1, ci))
    mesh.add(verts, faces, uv, color, mat)
    return L[-1]

def blade(mesh, base, d, side, length, width, prof, k=6, fold=0.25, curl=0.0, droop=0.0, twist=0.0,
          mat='leaf', color=(1, 1, 1, 1), up=None):
    """A leaf/leaflet strip: midrib along direction d, lamina toward +/-side.
    prof(t)-> half width factor (0..1). fold: V-fold height factor (midrib raised relative to edges).
    droop: bends the leaf along its length toward -Z (gravity) in radians at tip. curl: bends toward normal.
    Returns tip position."""
    d = norm(d); side = norm(side - d * np.dot(side, d)); nrm = np.cross(d, side)
    if up is not None and np.dot(nrm, up) < 0: nrm = -nrm
    pts = []; p = np.array(base, float); dirv = d.copy(); seglen = length / k
    for i in range(k + 1):
        pts.append(p.copy())
        t = (i + 1) / k
        # gravity droop
        g = np.array([0, 0, -1.0]); g = g - dirv * np.dot(g, dirv)
        dirv = norm(dirv + g * (droop / k) * 1.0 + nrm * (curl / k))
        if twist: side = rot(side, dirv, twist / k)
        p = p + dirv * seglen
    pts = np.array(pts)
    verts = []; uv = []; faces = []; cols = []
    for i, q in enumerate(pts):
        t = i / k; w = width * prof(t)
        s = side - (pts[min(i + 1, k)] - pts[max(i - 1, 0)]) * 0  # keep side
        n_ = np.cross(norm(pts[min(i + 1, k)] - pts[max(i - 1, 0)]), side)
        if up is not None and np.dot(n_, up) < 0: n_ = -n_
        verts += [q - side * w - n_ * w * fold, q + n_ * w * fold * 0.4, q + side * w - n_ * w * fold]
        uv += [(0.0, t), (0.5, t), (1.0, t)]
        if callable(color): cols += [color(t)] * 3
    for i in range(k):
        a = i * 3
        faces += [(a, a + 3, a + 4, a + 1), (a + 1, a + 4, a + 5, a + 2)]
    mesh.add(verts, faces, uv, cols if callable(color) else color, mat)
    return pts[-1]

def ellipsoid(mesh, c, r, axis=(0, 0, 1), nu=10, nv=7, mat='fruit', color=(1, 1, 1, 1)):
    axis = norm(axis); a = norm(np.cross(axis, [0.3, 0.2, 0.9])); b = np.cross(axis, a)
    verts = []; uv = []; faces = []
    for i in range(nv + 1):
        ph = math.pi * i / nv
        for j in range(nu + 1):
            th = 2 * math.pi * j / nu
            verts.append(np.asarray(c) + axis * math.cos(ph) * r[2] + (a * math.cos(th) * r[0] + b * math.sin(th) * r[1]) * math.sin(ph))
            uv.append((j / nu, i / nv))
    for i in range(nv):
        for j in range(nu):
            p = i * (nu + 1) + j; faces.append((p, p + 1, p + nu + 2, p + nu + 1))
    mesh.add(verts, faces, uv, color, mat)
