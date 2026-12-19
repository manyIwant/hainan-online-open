"""Original garment generation for REBIRTH concept/master: extract a body region, relax it,
add ease, then drape with Blender cloth simulation against the body. Project code."""
import bpy, bmesh, math
from mathutils import Vector, kdtree

def eval_copy(obj, name, drop_subsurf=True):
    """Freeze the posed body (armature applied, no subsurf) into a new mesh object."""
    mods = []
    if drop_subsurf:
        for m in obj.modifiers:
            if m.type == 'SUBSURF': mods.append((m, m.show_viewport)); m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); e = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(e)
    for m, v in mods: m.show_viewport = v
    me.transform(obj.matrix_world)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    # copy vertex group weights as a dict per bone name for region selection
    return ob

def weights_of(body):
    names = {g.index: g.name for g in body.vertex_groups}
    W = []
    for v in body.data.vertices:
        W.append({names[g.group]: g.weight for g in v.groups})
    return W

def bone_sum(w, prefixes):
    return sum(val for k, val in w.items() if any(k.startswith(p) for p in prefixes))

def extract(src, keep_face, name):
    """new object from faces of src where keep_face(poly, verts) is True"""
    bm = bmesh.new(); bm.from_mesh(src.data)
    bm.faces.ensure_lookup_table()
    kill = [f for f in bm.faces if not keep_face(f)]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def keep_largest(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table()
    seen = set(); islands = []
    for f in bm.faces:
        if f.index in seen: continue
        stack = [f]; isl = []; seen.add(f.index)
        while stack:
            g = stack.pop(); isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen: seen.add(h.index); stack.append(h)
        islands.append(isl)
    islands.sort(key=len, reverse=True)
    for isl in islands[1:]:
        bmesh.ops.delete(bm, geom=isl, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(ob.data); bm.free()

def relax_and_offset(ob, offset_fn, smooth_iter=12, subdiv=1):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    if subdiv:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=subdiv, use_grid_fill=True)
    bm.normal_update()
    # offset first along original normals (keeps volume), then laplacian relax to remove anatomy
    for v in bm.verts:
        v.co += v.normal * offset_fn(v.co)
    for _ in range(smooth_iter):
        new = {}
        for v in bm.verts:
            if v.is_boundary:
                nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            else:
                nb = [e.other_vert(v) for e in v.link_edges]
            if nb:
                c = sum((n.co for n in nb), Vector()) / len(nb)
                new[v] = v.co.lerp(c, 0.5)
        for v, c in new.items(): v.co = c
        bm.normal_update()
        for v in bm.verts:  # restore lost volume a little
            v.co += v.normal * 0.0004
    bm.to_mesh(ob.data); bm.free()
    for p in ob.data.polygons: p.use_smooth = True

def pin_group(ob, fn, name='pin'):
    vg = ob.vertex_groups.new(name=name)
    for v in ob.data.vertices:
        w = fn(v.co)
        if w > 0: vg.add([v.index], min(1, w), 'REPLACE')
    return name

def collider(ob, thick=0.004, friction=5.0):
    m = ob.modifiers.new('Collision', 'COLLISION')
    ob.collision.thickness_outer = thick; ob.collision.thickness_inner = 0.002
    ob.collision.cloth_friction = friction; ob.collision.damping = 0.6

def simulate(ob, frames=40, guard=0.12, pin=None, mass=0.25, tension=25, bending=0.3, shrink=0.0, self_col=False, air=1.5, quality=8, gravity=1.0):
    cm = ob.modifiers.new('Cloth', 'CLOTH'); s = cm.settings
    s.quality = quality; s.mass = mass; s.tension_stiffness = tension; s.compression_stiffness = tension
    s.shear_stiffness = tension * 0.6; s.bending_stiffness = bending; s.air_damping = air
    s.shrink_min = shrink; s.effector_weights.gravity = gravity
    if pin: s.vertex_group_mass = pin; s.pin_stiffness = 1.0
    cm.collision_settings.distance_min = 0.004; cm.collision_settings.collision_quality = 3
    cm.collision_settings.use_self_collision = self_col; cm.collision_settings.self_distance_min = 0.003
    cm.point_cache.frame_start = 1; cm.point_cache.frame_end = frames
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = frames
    start = [v.co.copy() for v in ob.data.vertices]
    for f in range(1, frames + 1):
        sc.frame_set(f)
    # freeze
    dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(e)
    # stray-vertex guard: anything that flew away is put back where it started
    bad = 0
    for v, s0 in zip(me.vertices, start):
        if (v.co - s0).length > guard: v.co = s0; bad += 1
    print('SIM', ob.name, 'stray reset', bad)
    old = ob.data; ob.modifiers.clear(); ob.data = me
    sc.frame_set(1)
    return ob

def solidify(ob, t=0.0025, offset=1.0):
    m = ob.modifiers.new('Solidify', 'SOLIDIFY'); m.thickness = t; m.offset = offset; m.use_even_offset = False; m.use_quality_normals = True
    m.use_rim = True; return m

def boundary_loops(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    edges = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in edges:
        a, b = e.verts; adj.setdefault(a.index, []).append(b.index); adj.setdefault(b.index, []).append(a.index)
    co = {v.index: v.co.copy() for v in bm.verts}; bm.free()
    loops = []; seen = set()
    for s in adj:
        if s in seen: continue
        loop = [s]; seen.add(s); prev = None; cur = s
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt: break
            prev, cur = cur, nxt[0]; loop.append(cur); seen.add(cur)
        if len(loop) > 2 and loop[0] in adj.get(loop[-1], []):
            loops.append(loop)
    return loops, co

def extrude_band(ob, loop, dir_fn, name):
    """create a separate strip mesh from a boundary loop: second row = v + dir_fn(v)"""
    me = ob.data
    pts = [me.vertices[i].co.copy() for i in loop]
    n = len(pts)
    verts = pts + [p + dir_fn(p) for p in pts]
    el = sorted((pts[i] - pts[(i + 1) % n]).length for i in range(n)); med = el[len(el) // 2]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n) if (pts[i] - pts[(i + 1) % n]).length < 3.5 * med]
    m2 = bpy.data.meshes.new(name); m2.from_pydata(verts, [], faces)
    o2 = bpy.data.objects.new(name, m2); bpy.context.scene.collection.objects.link(o2)
    for p in m2.polygons: p.use_smooth = True
    return o2
