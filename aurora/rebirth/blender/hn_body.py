"""PROJECT HUMAN REBIRTH · body builder.
Builds the HM08 (MakeHuman, CC0 1.0) body surface with weighted CC0 targets, the CC0 default
skeleton and CC0 weights, inside Blender. All character design decisions (target weights,
clothing, hair, materials) are the project's own. No MakeHuman program code is used."""
import bpy, bmesh, json, math, os
from mathutils import Vector, Matrix

S = 0.1  # MakeHuman base units are decimetres

def mh2bl(x, y, z):
    return Vector((x * S, -z * S, y * S))

def load_obj(path):
    V, VT, F = [], [], []
    group = None
    with open(path) as fh:
        for line in fh:
            if line.startswith('v '):
                V.append(tuple(map(float, line.split()[1:4])))
            elif line.startswith('vt '):
                VT.append(tuple(map(float, line.split()[1:3])))
            elif line.startswith('g '):
                group = line.split()[1]
            elif line.startswith('f '):
                vi, ti = [], []
                for tok in line.split()[1:]:
                    a = tok.split('/')
                    vi.append(int(a[0]) - 1); ti.append(int(a[1]) - 1 if len(a) > 1 and a[1] else -1)
                F.append((vi, ti, group))
    return V, VT, F

def load_target(path):
    d = {}
    with open(path) as fh:
        for line in fh:
            if not line.strip() or line[0] == '#':
                continue
            p = line.split()
            d[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    return d

def apply_targets(V, targets):
    out = [list(v) for v in V]
    for path, w in targets:
        if abs(w) < 1e-6:
            continue
        for i, (dx, dy, dz) in load_target(path).items():
            o = out[i]; o[0] += dx * w; o[1] += dy * w; o[2] += dz * w
    return out

def build_body(vendor, targets, name='Asheng_Body', keep_groups=('body',)):
    V, VT, F = load_obj(os.path.join(vendor, 'base.obj'))
    V = apply_targets(V, targets)
    P = [mh2bl(*v) for v in V]
    # groups we need later (eyes, hair cap, eyelash bands)
    helper = {}
    for vi, ti, g in F:
        if g and g.startswith('helper'):
            helper.setdefault(g, set()).update(vi)
    faces = [f for f in F if f[2] in keep_groups]
    used = sorted({i for f in faces for i in f[0]})
    remap = {o: n for n, o in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata([P[i] for i in used], [], [[remap[i] for i in f[0]] for f in faces])
    uvl = me.uv_layers.new(name='UVMap')
    li = 0
    for f in faces:
        for t in f[1]:
            uvl.data[li].uv = VT[t] if t >= 0 else (0, 0)
            li += 1
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    zmin = min(P[i].z for i in used)
    return ob, P, helper, remap, zmin

def joint_positions(vendor, P):
    sk = json.load(open(os.path.join(vendor, 'default.mhskel')))
    J = {}
    for k, idx in sk['joints'].items():
        c = Vector()
        for i in idx: c += P[i]
        J[k] = c / len(idx)
    return sk, J

def build_armature(vendor, P, body, remap, zmin, name='HN_Rig_MH'):
    sk, J = joint_positions(vendor, P)
    arm = bpy.data.armatures.new(name)
    ao = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    for bn, d in sk['bones'].items():
        b = arm.edit_bones.new(bn)
        b.head = J[d['head']]; b.tail = J[d['tail']]
        if (b.tail - b.head).length < 1e-4:
            b.tail = b.head + Vector((0, 0, 0.01))
        eb[bn] = b
    for bn, d in sk['bones'].items():
        if d['parent']:
            eb[bn].parent = eb[d['parent']]
        pl = sk['planes'].get(d.get('rotation_plane') or '', None)
        if pl:
            a, b_, c = (J[x] for x in pl)
            n = (b_ - a).cross(c - b_)
            if n.length > 1e-8:
                eb[bn].align_roll(n.normalized())
    bpy.ops.object.mode_set(mode='OBJECT')
    # weights
    W = json.load(open(os.path.join(vendor, 'default_weights.mhw')))['weights']
    for bn, pairs in W.items():
        vg = body.vertex_groups.new(name=bn)
        for i, w in pairs:
            if i in remap:
                vg.add([remap[i]], w, 'REPLACE')
    mod = body.modifiers.new('Armature', 'ARMATURE'); mod.object = ao
    body.parent = ao
    return ao, J

def ground(objs, zmin):
    for o in objs:
        if o.parent is None:
            o.location.z -= zmin
