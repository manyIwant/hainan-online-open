"""Blender side: mesh objects, materials, Haikou light, street ground, cameras, render. Offline Cycles CPU."""
import bpy, math, numpy as np, os, mathutils
TEX = os.environ.get('ECO_TEX', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'tex'))

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def to_object(mesh, name, mats):
    V, F, M, C, UV = mesh.merge()
    me = bpy.data.meshes.new(name)
    # faces may be tris or quads: build loops
    me.from_pydata(V.tolist(), [], F)
    me.update()
    # per-loop UVs & colours from per-vertex arrays
    li = np.zeros(len(me.loops), np.int64); me.loops.foreach_get('vertex_index', li)
    uvl = me.uv_layers.new(name='UVMap'); uvl.data.foreach_set('uv', UV[li].ravel())
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set('color', C.ravel())
    me.polygons.foreach_set('material_index', M)
    names = sorted(mesh.slots, key=lambda k: mesh.slots[k])
    for nm in names: me.materials.append(mats[nm])
    me.shade_smooth() if hasattr(me, 'shade_smooth') else None
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

def img(name, path, noncolor=False):
    im = bpy.data.images.load(path, check_existing=True)
    if noncolor: im.colorspace_settings.name = 'Non-Color'
    return im

def _nodes(m):
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return nt, nt.nodes, nt.links

def bark(name, tex, tint=(1, 1, 1), rough=0.85, bump=0.6):
    m = bpy.data.materials.new(name); nt, N, L = _nodes(m)
    out = N.new('ShaderNodeOutputMaterial'); bs = N.new('ShaderNodeBsdfPrincipled')
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    tc = N.new('ShaderNodeTexImage'); tc.image = img(tex, f'{TEX}/{tex}_c.png')
    th = N.new('ShaderNodeTexImage'); th.image = img(tex + 'h', f'{TEX}/{tex}_h.png', True)
    vc = N.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    mul = N.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1
    tnt = N.new('ShaderNodeMixRGB'); tnt.blend_type = 'MULTIPLY'; tnt.inputs[0].default_value = 1
    tnt.inputs[2].default_value = (*tint, 1)
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.02
    for t in (tc, th): L.new(uv.outputs[0], t.inputs[0])
    L.new(tc.outputs[0], mul.inputs[1]); L.new(vc.outputs[0], mul.inputs[2])
    L.new(mul.outputs[0], tnt.inputs[1]); L.new(tnt.outputs[0], bs.inputs['Base Color'])
    L.new(th.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = rough
    L.new(bs.outputs[0], out.inputs[0]); return m

def foliage(name, tex, rough=0.45, spec=0.5, trans=0.35, trans_tint=(1.0, 1.05, 0.55), sheen=0.0, coat=0.0):
    """Two-sided leaf: principled (vertex colour x detail map) mixed with translucency (backlit glow)."""
    m = bpy.data.materials.new(name); nt, N, L = _nodes(m)
    out = N.new('ShaderNodeOutputMaterial'); bs = N.new('ShaderNodeBsdfPrincipled')
    uv = N.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    td = N.new('ShaderNodeTexImage'); td.image = img(tex, f'{TEX}/{tex}.png'); L.new(uv.outputs[0], td.inputs[0])
    vc = N.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    mul = N.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1
    L.new(vc.outputs[0], mul.inputs[1]); L.new(td.outputs[0], mul.inputs[2])
    k = N.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = 1.2
    L.new(mul.outputs[0], bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rough
    try: bs.inputs['Specular IOR Level'].default_value = spec
    except KeyError: pass
    if coat:
        bs.inputs['Coat Weight'].default_value = coat; bs.inputs['Coat Roughness'].default_value = 0.25
    tr = N.new('ShaderNodeBsdfTranslucent')
    tt = N.new('ShaderNodeMixRGB'); tt.blend_type = 'MULTIPLY'; tt.inputs[0].default_value = 1
    tt.inputs[2].default_value = (*trans_tint, 1); L.new(mul.outputs[0], tt.inputs[1]); L.new(tt.outputs[0], tr.inputs[0])
    mix = N.new('ShaderNodeMixShader'); mix.inputs[0].default_value = trans
    L.new(bs.outputs[0], mix.inputs[1]); L.new(tr.outputs[0], mix.inputs[2]); L.new(mix.outputs[0], out.inputs[0])
    return m

def plain(name, color, rough=0.6, metal=0.0, vcol=True, coat=0.0):
    m = bpy.data.materials.new(name); nt, N, L = _nodes(m)
    out = N.new('ShaderNodeOutputMaterial'); bs = N.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (*color, 1); bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if coat: bs.inputs['Coat Weight'].default_value = coat
    if vcol:
        vc = N.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
        mul = N.new('ShaderNodeMixRGB'); mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1
        mul.inputs[1].default_value = (*color, 1); L.new(vc.outputs[0], mul.inputs[2]); L.new(mul.outputs[0], bs.inputs['Base Color'])
    L.new(bs.outputs[0], out.inputs[0]); return m

def haikou_light(sun_elev=58, sun_az=135, haze=2.2, strength=1.0, toward=None):
    """Hazy subtropical daylight: Sky texture (humid, dusty) + sun. Haikou 20N, winter noon ~47deg, summer ~87deg."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree
    sky = nt.nodes.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'NISHITA' if 'NISHITA' in [i.identifier for i in sky.bl_rna.properties['sky_type'].enum_items] else sky.sky_type
    except Exception: pass
    for attr, val in (('sun_elevation', math.radians(sun_elev)), ('sun_rotation', math.radians(sun_az)),
                      ('air_density', 1.0), ('aerosol_density', haze), ('ozone_density', 1.0), ('sun_disc', False)):
        if hasattr(sky, attr): setattr(sky, attr, val)
    bg = nt.nodes['Background']; bg.inputs[1].default_value = 0.16 * strength
    nt.links.new(sky.outputs[0], bg.inputs[0])
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
    sun.data.energy = 3.6 * strength; sun.data.angle = math.radians(0.6)
    sun.data.color = (1.0, 0.96, 0.9)
    if toward is not None:   # horizontal direction (x,y) from the scene toward the sun
        v = mathutils.Vector((toward[0], toward[1], 0)).normalized() * math.cos(math.radians(sun_elev)); v.z = math.sin(math.radians(sun_elev))
        sun.rotation_euler = v.to_track_quat('Z', 'Y').to_euler()
        if hasattr(sky, 'sun_rotation'): sky.sun_rotation = math.atan2(v.y, v.x) - math.pi / 2
    else:
        sun.rotation_euler = (math.radians(90 - sun_elev), 0, math.radians(sun_az + 180))
    return sun

def street_ground(size=400, kind='street'):
    """Pavers + curb + asphalt strip + tree pit, or lawn. Simple, for scale and colour context."""
    def mat(n, c, r):
        return plain(n, c, r, vcol=False)
    if kind == 'lawn':
        bpy.ops.mesh.primitive_plane_add(size=size); g = bpy.context.object
        g.data.materials.append(mat('lawn', (0.16, 0.22, 0.08), 0.95)); return
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, size / 2 + 2.5, 0)); a = bpy.context.object
    a.data.materials.append(mat('asphalt', (0.05, 0.05, 0.055), 0.9))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -size / 4 + 2.5, 0.15)); p = bpy.context.object
    p.scale = (size, size / 2, 1); p.data.materials.append(mat('pavers', (0.30, 0.29, 0.27), 0.8))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.5, 0.075)); c = bpy.context.object
    c.scale = (size, 0.15, 0.15); c.data.materials.append(mat('curb', (0.42, 0.41, 0.39), 0.7))
    bpy.ops.mesh.primitive_plane_add(size=1.5, location=(0, 0, 0.16)); t = bpy.context.object
    t.data.materials.append(mat('soil', (0.10, 0.08, 0.06), 1.0))

def human(x, y, h=1.7):
    """Neutral scale figure (grey), not a character."""
    m = plain('figure', (0.35, 0.35, 0.37), 0.7, vcol=False)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.13, depth=h * 0.78, location=(x, y, 0.16 + h * 0.39)); b = bpy.context.object
    b.scale = (1, 0.6, 1); b.data.materials.append(m)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.11, location=(x, y, 0.16 + h * 0.88)); s = bpy.context.object; s.data.materials.append(m)

def camera(loc, target, lens=35):
    sc = bpy.context.scene
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = lens; cam.location = loc
    d = mathutils.Vector(target) - mathutils.Vector(loc); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    cam.data.clip_end = 2000
    return cam

def render(path, w=1280, h=960, samples=64, exposure=0.0, look='AgX - Medium High Contrast'):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x = w; sc.render.resolution_y = h
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = look
    except TypeError: pass
    sc.view_settings.exposure = exposure
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

def instance_points(name, points, variants):
    """points: list of (pos, dir, scale). variants: list of objects (hidden templates). Uses Geometry Nodes instancing."""
    import random
    col = None
    for c in variants[0].users_collection:
        if c.name.endswith('_variants'): col = c
    if col is None:
        col = bpy.data.collections.new(name + '_variants'); bpy.context.scene.collection.children.link(col)
        for v in variants:
            for c in v.users_collection: c.objects.unlink(v)
            col.objects.link(v)
        lc = bpy.context.view_layer.layer_collection.children[col.name]; lc.exclude = True
    me = bpy.data.meshes.new(name + '_pts'); me.from_pydata([tuple(p) for p, d, s in points], [], [])
    rot = []; 
    for p, d, s in points:
        q = mathutils.Vector(tuple(d)).to_track_quat('Z', 'Y').to_euler(); rot += [q.x, q.y, q.z + random.uniform(0, 6.28) * 0]
    a = me.attributes.new('rot', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', rot)
    sc = me.attributes.new('scl', 'FLOAT', 'POINT'); sc.data.foreach_set('value', [s for p, d, s in points])
    vi = me.attributes.new('vi', 'INT', 'POINT'); vi.data.foreach_set('value', [random.randrange(len(variants)) for _ in points])
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('inst', 'NODES'); ng = bpy.data.node_groups.new(name + '_gn', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes; L = ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    ci = N.new('GeometryNodeCollectionInfo'); ci.inputs['Collection'].default_value = col
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    io = N.new('GeometryNodeInstanceOnPoints')
    def named(n, t):
        x = N.new('GeometryNodeInputNamedAttribute'); x.data_type = t; x.inputs['Name'].default_value = n; return x
    r = named('rot', 'FLOAT_VECTOR'); s_ = named('scl', 'FLOAT'); v_ = named('vi', 'INT')
    e2r = N.new('FunctionNodeEulerToRotation')
    L.new(gi.outputs[0], io.inputs['Points']); L.new(ci.outputs[0], io.inputs['Instance'])
    io.inputs['Pick Instance'].default_value = True
    L.new(v_.outputs['Attribute'], io.inputs['Instance Index'])
    L.new(r.outputs['Attribute'], e2r.inputs[0]); L.new(e2r.outputs[0], io.inputs['Rotation'])
    L.new(s_.outputs['Attribute'], io.inputs['Scale'])
    L.new(io.outputs[0], go.inputs[0]); mod.node_group = ng
    return ob
