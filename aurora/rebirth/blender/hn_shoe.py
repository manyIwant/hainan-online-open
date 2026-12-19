"""Original lofted canvas plimsoll for 阿生 (concept/master). Project code."""
import bpy, bmesh, math
from mathutils import Vector

def lerp_tab(tab, x):
    for (a, va), (b, vb) in zip(tab, tab[1:]):
        if a <= x <= b: return va + (vb - va) * (x - a) / (b - a)
    return tab[-1][1] if x > tab[-1][0] else tab[0][1]

def plimsoll(name, heel, toe, side, sole_h=0.024, mat_upper=None, mat_sole=None, mat_lace=None):
    """heel/toe: ground-level points (z ignored) at back of heel and tip of toe; side: +1 left foot, -1 right."""
    fwd = (toe - heel); fwd.z = 0; Lf = fwd.length; fwd.normalize()
    lat = Vector((fwd.y, -fwd.x, 0)) * -1  # points to the foot's medial/lateral: +x side for left foot
    if lat.x * side < 0: lat = -lat
    NS, NR = 28, 20
    # width profile (half width) and upper top height along the foot (t: 0 heel -> 1 toe)
    W = [(0, .033), (.12, .042), (.35, .045), (.62, .053), (.80, .052), (.92, .044), (1, .016)]
    Hh = [(0, .080), (.18, .085), (.30, .084), (.45, .080), (.62, .066), (.78, .054), (.92, .042), (1, .022)]
    # medial side slightly straighter: offset centre line laterally
    verts = []; faces = []
    for i in range(NS + 1):
        t = i / NS; t2 = 0.5 - 0.5 * math.cos(t * math.pi)
        c = heel + fwd * (Lf * t2)
        w = lerp_tab(W, t2); h = lerp_tab(Hh, t2)
        bulge = 0.004 * side * math.sin(t2 * math.pi)
        for j in range(NR + 1):
            a = math.pi * j / NR       # 0 = one side at sole, pi = other side at sole
            x = -math.cos(a) * w
            z = math.sin(a) ** 0.8 * h
            # collar opening: carve top between t 0.05..0.55
            p = c + lat * (x + bulge) + Vector((0, 0, sole_h + z))
            verts.append(p)
    for i in range(NS):
        for j in range(NR):
            a = i * (NR + 1) + j
            faces.append((a, a + 1, a + NR + 2, a + NR + 1))
    faces.append(tuple(range(NR, -1, -1)))                       # heel cap
    faces.append(tuple(NS * (NR + 1) + j for j in range(NR + 1)))  # toe cap
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    up = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(up)
    # remove the top faces in the collar opening
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    kill = []
    for f in bm.faces:
        cc = f.calc_center_median(); t = (cc - heel).dot(fwd) / Lf
        if 0.04 < t < 0.52 and cc.z > sole_h + lerp_tab(Hh, t) * 0.86: kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    s = up.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 0.0025; s.offset = 1
    sub = up.modifiers.new('sub', 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
    if mat_upper: me.materials.append(mat_upper)
    # sole: outline extruded
    outline = []
    for i in range(48):
        u = i / 48 * 2 * math.pi
        t = 0.5 - 0.5 * math.cos(u); sgn = 1 if u < math.pi else -1
        t2 = t
        w = lerp_tab(W, t2) + 0.005
        c = heel + fwd * (Lf * t2 - 0.004 + 0.008 * t2)
        outline.append(c + lat * (sgn * w + 0.004 * side * math.sin(t2 * math.pi)))
    bm = bmesh.new()
    vb = [bm.verts.new((p.x, p.y, 0.0)) for p in outline]
    bm.faces.new(vb)
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]: v.co.z = sole_h + 0.004
    sm = bpy.data.meshes.new(name + ' sole'); bm.to_mesh(sm); bm.free()
    so = bpy.data.objects.new(name + ' · gum rubber sole', sm); bpy.context.scene.collection.objects.link(so)
    bv = so.modifiers.new('bev', 'BEVEL'); bv.width = 0.004; bv.segments = 3; bv.limit_method = 'ANGLE'
    if mat_sole: sm.materials.append(mat_sole)
    # toe cap band
    return up, so
