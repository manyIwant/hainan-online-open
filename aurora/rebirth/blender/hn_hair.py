"""Original procedural hair grooming for 阿生 (short textured side-part crop). Project code, no third-party assets."""
import bpy, math, random
import numpy as np
from mathutils import Vector

def smoothstep(a, b, x):
    t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def lerp_table(tab, x):
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x0 <= x <= x1:
            t = (x - x0) / (x1 - x0); return y0 + (y1 - y0) * t
    return tab[-1][1]

def sample_surface(obj, mask_fn, count, seed=7):
    """area-weighted random samples on obj (evaluated, world space) where mask_fn(p)>0; returns (p, n, mask)."""
    dg = bpy.context.evaluated_depsgraph_get(); e = obj.evaluated_get(dg); me = e.to_mesh()
    me.calc_loop_triangles(); M = obj.matrix_world; N3 = M.to_3x3().inverted().transposed()
    tris = []
    for t in me.loop_triangles:
        a, b, c = (M @ me.vertices[i].co for i in t.vertices)
        cen = (a + b + c) / 3
        m = mask_fn(cen)
        if m <= 0: continue
        area = ((b - a).cross(c - a)).length / 2
        tris.append((a, b, c, (N3 @ t.normal).normalized(), area * m))
    e.to_mesh_clear()
    w = np.array([t[4] for t in tris]); w /= w.sum()
    rng = np.random.default_rng(seed); idx = rng.choice(len(tris), size=count, p=w)
    out = []
    for i in idx:
        a, b, c, n, _ = tris[i]; r1, r2 = rng.random(), rng.random()
        if r1 + r2 > 1: r1, r2 = 1 - r1, 1 - r2
        out.append((a + (b - a) * r1 + (c - a) * r2, n))
    return out

def make_curves(name, strands, radius_root, radius_tip, material):
    hc = bpy.data.hair_curves.new(name)
    sizes = [len(s) for s in strands]; hc.add_curves(sizes)
    flat = [c for s in strands for p in s for c in p]
    hc.position_data.foreach_set('vector', flat)
    rad = hc.attributes.new('radius', 'FLOAT', 'POINT')
    rr = []
    for s in strands:
        n = len(s)
        for k in range(n):
            t = k / (n - 1); rr.append(radius_root * (1 - t) + radius_tip * t)
    rad.data.foreach_set('value', rr)
    ob = bpy.data.objects.new(name, hc); bpy.context.scene.collection.objects.link(ob)
    hc.materials.append(material)
    return ob

def hair_material(name, melanin=0.88, redness=0.3, rough=0.32):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF'])
    h = nt.nodes.new('ShaderNodeBsdfHairPrincipled')
    try: h.parametrization = 'MELANIN'
    except Exception: pass
    h.inputs['Melanin'].default_value = melanin; h.inputs['Melanin Redness'].default_value = redness
    h.inputs['Roughness'].default_value = rough; h.inputs['Radial Roughness'].default_value = 0.4
    h.inputs['Random Roughness'].default_value = 0.2
    if 'Random Color' in h.inputs: h.inputs['Random Color'].default_value = 0.15
    nt.links.new(h.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m

def groom_scalp(body, head_c, eye_z, front_y, count=26000, seed=11):
    """head_c: head centre (world), eye_z: eye-centre height, front_y: y of forehead (character faces -Y)."""
    rng = random.Random(seed)
    def theta(p):  # 0 front, +-pi back
        return math.atan2(p.x - head_c.x, -(p.y - head_c.y))
    def hairline(th):
        a = abs(math.degrees(th))
        return eye_z + lerp_table([(0, .084), (30, .082), (48, .070), (62, .056), (74, .030), (84, .005), (92, .010), (100, .030), (122, .030), (140, -.01), (160, -.055), (180, -.075)], a)
    def mask(p):
        if p.y > head_c.y + 0.16: return 0
        dz = p.z - hairline(theta(p))
        if dz < 0 or (p - head_c).length > 0.16: return 0
        return smoothstep(0.0, 0.008, dz)
    groom_scalp.mask = mask
    roots = sample_surface(body, mask, count, seed)
    strands = []
    part_x = head_c.x - 0.028  # side part on the character's right? (x<0 is character right when facing -Y)
    for p, n in roots:
        th = theta(p); a = abs(math.degrees(th)); rel_z = p.z - eye_z
        top = smoothstep(0.075, 0.115, rel_z)
        front = smoothstep(70, 10, a) * top
        back = smoothstep(110, 160, a)
        L = (0.014 + 0.036 * top + 0.012 * front - 0.012 * back * top) * rng.uniform(0.8, 1.2)
        L = max(L, 0.006 + 0.004 * rng.random())
        # combing direction
        side = 1 if p.x > part_x else -1
        d = Vector((0, 0.55, 0))                       # back
        d += Vector((side * 0.65, 0, 0)) * top * (1 - front * 0.5)
        d += Vector((0, 0, -1.0)) * (1 - top)        # sides/back down
        d += Vector((0, 0.35, 0.65)) * front          # fringe lifts up/back
        d += Vector((rng.gauss(0, .18), rng.gauss(0, .18), rng.gauss(0, .12)))
        d -= n * d.dot(n)
        if d.length < 1e-5: d = Vector((0, 1, 0))
        d.normalize()
        vol = 0.0035 + 0.011 * top + 0.007 * front
        r0 = (p - head_c).length
        pts = []
        K = 7
        for k in range(K):
            t = k / (K - 1)
            q = p + d * L * t
            q = head_c + (q - head_c).normalized() * (r0 + vol * (t ** 0.7) + 0.0004)
            if k == 0: q = p - n * 0.0015
            pts.append((q.x, q.y, q.z))
        strands.append(pts)
    return strands

def groom_brows(body, eye_l, eye_r, count=1600, seed=5):
    rng = random.Random(seed); strands = []
    for c in (eye_l, eye_r):
        sgn = 1 if c.x > 0 else -1
        def mask(p):
            dx = (p.x - c.x) * sgn  # outward positive
            if p.y > c.y + 0.0: return 0
            zc = c.z + 0.021 + 0.004 * math.sin(max(-1, min(1, (dx + 0.006) / 0.028)) * 1.4) - 0.002 * max(0, dx - 0.01) / 0.01
            w = 0.0058 - 0.0025 * smoothstep(0.0, 0.03, dx)
            if dx < -0.022 or dx > 0.03: return 0
            return max(0, 1 - abs(p.z - zc) / w) * (1 - 0.6 * smoothstep(0.015, 0.03, dx))
        for p, n in sample_surface(body, mask, count // 2, seed + (1 if sgn > 0 else 2)):
            dx = (p.x - c.x) * sgn
            d = Vector((sgn, 0, 0.6 if dx < -0.012 else 0.12)) ; d -= n * d.dot(n); d.normalize()
            L = rng.uniform(0.005, 0.009); pts = []
            for k in range(4):
                t = k / 3; q = p + d * L * t + n * (0.0006 + 0.0008 * t) - n * (0.0007 if k == 0 else 0)
                pts.append(tuple(q))
            strands.append(pts)
    return strands
