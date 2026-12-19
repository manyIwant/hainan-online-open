"""REBIRTH concept blockout: 陈海生 (阿生). Offline Cycles CPU renders, not game captures."""
import bpy, sys, os, math, random
sys.path.insert(0, os.path.dirname(__file__))
import hn_body as hb
from mathutils import Vector, Matrix, Euler
ARGS = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
OUT = ARGS[0] if ARGS else os.path.abspath('out/concept')
STAGE = ARGS[1] if len(ARGS) > 1 else 'all'
os.makedirs(OUT, exist_ok=True)
V = os.environ.get('HN_VENDOR', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vendor')); T = V + '/targets/'
def tg(k): return T+k+'.target'
TARGETS=[
 (tg('macrodetails_universal-male-young-averagemuscle-averageweight'),0.72),
 (tg('macrodetails_universal-male-young-maxmuscle-averageweight'),0.28),
 (V+'/asian-male-young.target',0.88),(V+'/asian-male-old.target',0.12),
 (tg('macrodetails_height_male-young-averagemuscle-averageweight-maxheight'),0.156),
 (tg('macrodetails_proportions_male-young-averagemuscle-averageweight-idealproportions'),0.8),
 (tg('measure_measure-shoulder-dist-incr'),0.35),(tg('torso_torso-vshape-incr'),0.25),
 (tg('measure_measure-neck-circ-incr'),0.3),(tg('measure_measure-upperarm-circ-incr'),0.25),
 (tg('head_head-square'),0.25),(tg('chin_chin-prominent-incr'),0.2),
 (tg('cheek_l-cheek-bones-incr'),0.3),(tg('cheek_r-cheek-bones-incr'),0.3),
 (tg('head_head-age-decr'),-0.15),
 (tg('forehead_forehead-nubian-incr'),0.25),(tg('eyebrows_eyebrows-trans-forward'),0.35),(tg('eyebrows_eyebrows-angle-down'),0.2),
 (tg('nose_nose-scale-vert-incr'),0.2),(tg('nose_nose-hump-incr'),0.15),(tg('nose_nose-point-width-decr'),0.2),(tg('nose_nose-nostrils-width-incr'),0.15),
 (tg('mouth_mouth-scale-horiz-incr'),0.15),(tg('mouth_mouth-upperlip-volume-decr'),0.2),(tg('mouth_mouth-cupidsbow-incr'),0.3),
 (tg('chin_chin-width-incr'),0.25),(tg('chin_chin-bones-incr'),0.3),(tg('chin_chin-height-incr'),0.15),
 (tg('cheek_l-cheek-inner-decr'),0.35),(tg('cheek_r-cheek-inner-decr'),0.35),(tg('cheek_l-cheek-volume-decr'),0.3),(tg('cheek_r-cheek-volume-decr'),0.3),
 (tg('eyes_l-eye-bag-decr'),0.2),(tg('eyes_r-eye-bag-decr'),0.2),(tg('head_head-fat-decr'),0.3),(tg('neck_neck-scale-depth-incr'),0.2)]

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
body, P, helper, remap, zmin = hb.build_body(V, TARGETS)
rig, J = hb.build_armature(V, P, body, remap, zmin)
rig.location.z -= zmin
H = max(v.co.z for v in body.data.vertices) - zmin
print('BODY_HEIGHT', round(H, 4))

# ---------- pose: relaxed stand ----------
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
def rot(bn, axis, deg):
    pb = rig.pose.bones[bn]; pb.rotation_mode = 'XYZ'
    e = list(pb.rotation_euler); e['XYZ'.index(axis)] += math.radians(deg); pb.rotation_euler = e
def world_rot(bn, axis_vec, deg):
    """rotate a pose bone about a world axis through its head"""
    pb = rig.pose.bones[bn]; pb.rotation_mode = 'QUATERNION'
    bpy.context.view_layer.update()
    M = rig.matrix_world @ pb.matrix
    R = Matrix.Rotation(math.radians(deg), 4, axis_vec)
    loc = M.to_translation()
    Mn = Matrix.Translation(loc) @ R @ Matrix.Translation(-loc) @ M
    pb.matrix = rig.matrix_world.inverted() @ Mn
    bpy.context.view_layer.update()
# measure arm angle to horizontal
def arm_drop(side):
    a = J['upperarm01.%s____head' % side]; b = J['lowerarm01.%s____head' % side]
    d = b - a; return math.degrees(math.atan2(-d.z, abs(d.x)))
for s, sg in (('L', 1), ('R', -1)):
    drop = arm_drop(s)
    # bring upper arm to ~ 80 deg below horizontal, slight forward
    sgn = 1 if J['upperarm01.%s____head'%s].x > 0 else -1
    world_rot('upperarm01.' + s, Vector((0, 1, 0)), sgn * (64 - drop))
    world_rot('upperarm01.' + s, Vector((1, 0, 0)), -6)
    world_rot('lowerarm01.' + s, Vector((1, 0, 0)), -8)
    world_rot('clavicle.' + s, Vector((0, 1, 0)), (4 if J['clavicle.%s____head'%s].x > 0 else -4))
for s in 'LR':
    sgn = 1 if J['upperleg01.%s____head'%s].x > 0 else -1
    world_rot('upperleg01.' + s, Vector((0, 1, 0)), sgn * 4.0)
    world_rot('foot.' + s, Vector((0, 1, 0)), -sgn * 4.0)
print('ARM_DROP', round(arm_drop('L'), 1), round(arm_drop('R'), 1))
# relaxed fingers
for s in 'LR':
    for f in range(1, 6):
        for n in (1, 2, 3):
            bn = 'finger%d-%d.%s' % (f, n, s)
            if bn in rig.pose.bones:
                pb = rig.pose.bones[bn]; pb.rotation_mode = 'XYZ'
                pb.rotation_euler.x += math.radians((6 if f == 1 else 10 + 4 * f) * (1.0 if n == 1 else 0.8))
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()

# ---------- materials ----------
def nodes_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; return m, nt, nt.nodes['Principled BSDF']
def skin_mat():
    m, nt, bs = nodes_mat('Skin · Hainan sun-warm tan')
    N = nt.nodes; L = nt.links
    tex = N.new('ShaderNodeTexCoord')
    n1 = N.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 180; n1.inputs['Detail'].default_value = 8
    n2 = N.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 9; n2.inputs['Detail'].default_value = 3
    L.new(tex.outputs['Object'], n1.inputs['Vector']); L.new(tex.outputs['Object'], n2.inputs['Vector'])
    ramp = N.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = (0.20, 0.105, 0.055, 1); ramp.color_ramp.elements[1].color = (0.30, 0.16, 0.088, 1)
    L.new(n2.outputs['Fac'], ramp.inputs['Fac'])
    mixc = N.new('ShaderNodeMix'); mixc.data_type = 'RGBA'; mixc.inputs['Factor'].default_value = 0.12
    L.new(ramp.outputs['Color'], mixc.inputs['A']); mixc.inputs['B'].default_value = (0.5, 0.22, 0.17, 1)
    L.new(n1.outputs['Fac'], mixc.inputs['Factor'])
    attr = N.new('ShaderNodeAttribute'); attr.attribute_name = 'scalp'
    mixs = N.new('ShaderNodeMix'); mixs.data_type = 'RGBA'
    L.new(attr.outputs['Fac'], mixs.inputs['Factor']); L.new(mixc.outputs['Result'], mixs.inputs['A'])
    mixs.inputs['B'].default_value = (0.035, 0.028, 0.024, 1)
    fpa = N.new('ShaderNodeAttribute'); fpa.attribute_name = 'facepaint'
    sep = N.new('ShaderNodeSeparateColor'); L.new(fpa.outputs['Color'], sep.inputs['Color'])
    ml = N.new('ShaderNodeMix'); ml.data_type = 'RGBA'; ml.inputs['B'].default_value = (0.20, 0.075, 0.06, 1)
    L.new(mixs.outputs['Result'], ml.inputs['A']); L.new(sep.outputs['Red'], ml.inputs['Factor'])
    spk = N.new('ShaderNodeTexNoise'); spk.inputs['Scale'].default_value = 900; L.new(tex.outputs['Object'], spk.inputs['Vector'])
    spm = N.new('ShaderNodeMath'); spm.operation = 'MULTIPLY'; L.new(sep.outputs['Green'], spm.inputs[0]); L.new(spk.outputs['Fac'], spm.inputs[1])
    ms = N.new('ShaderNodeMix'); ms.data_type = 'RGBA'; ms.blend_type = 'MULTIPLY'; ms.inputs['B'].default_value = (0.35, 0.33, 0.33, 1)
    L.new(ml.outputs['Result'], ms.inputs['A']); L.new(spm.outputs[0], ms.inputs['Factor'])
    mlash = N.new('ShaderNodeMix'); mlash.data_type = 'RGBA'; mlash.inputs['B'].default_value = (0.012, 0.009, 0.007, 1)
    L.new(ms.outputs['Result'], mlash.inputs['A']); L.new(sep.outputs['Blue'], mlash.inputs['Factor'])
    L.new(mlash.outputs['Result'], bs.inputs['Base Color'])
    bs.inputs['Subsurface Weight'].default_value = 0.22
    bs.inputs['Subsurface Radius'].default_value = (0.7, 0.32, 0.2)
    bs.inputs['Subsurface Scale'].default_value = 0.004
    rr = N.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.42; rr.inputs['To Max'].default_value = 0.6
    L.new(n1.outputs['Fac'], rr.inputs['Value']); L.new(rr.outputs['Result'], bs.inputs['Roughness'])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.08; bump.inputs['Distance'].default_value = 0.0005
    L.new(n1.outputs['Fac'], bump.inputs['Height']); L.new(bump.outputs['Normal'], bs.inputs['Normal'])
    return m
body.data.materials.append(skin_mat())
sub = body.modifiers.new('Subsurf', 'SUBSURF'); sub.levels = 1; sub.render_levels = 2
# keep armature before subsurf
bpy.context.view_layer.objects.active = body
while body.modifiers[0].name != 'Armature':
    bpy.ops.object.modifier_move_up(modifier='Armature')

# ---------- eyes ----------
def eye_center(g):
    vs = [P[i] for i in helper[g]]; c = sum(vs, Vector()) / len(vs)
    r = max((v - c).length for v in vs)
    return c, r
def eye_mat():
    m, nt, bs = nodes_mat('Eye · dark brown iris'); N = nt.nodes; L = nt.links
    tc = N.new('ShaderNodeTexCoord'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0])
    # object local: iris faces -Y
    ramp = N.new('ShaderNodeValToRGB'); e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.005, 0.004, 0.003, 1)
    e[1].position = 0.93; e[1].color = (0.80, 0.76, 0.70, 1)
    mid = e.new(0.55); mid.color = (0.075, 0.035, 0.015, 1)
    mid2 = e.new(0.86); mid2.color = (0.025, 0.015, 0.01, 1)
    pupil = e.new(0.12); pupil.color = (0.03, 0.016, 0.008, 1)
    neg = N.new('ShaderNodeMath'); neg.operation = 'MULTIPLY'; neg.inputs[1].default_value = -1
    L.new(sep.outputs['Y'], neg.inputs[0])
    mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 1.0; mr.inputs['From Max'].default_value = 0.85
    L.new(neg.outputs[0], mr.inputs['Value']); L.new(mr.outputs['Result'], ramp.inputs['Fac'])
    L.new(ramp.outputs['Color'], bs.inputs['Base Color']); bs.inputs['Roughness'].default_value = 0.05
    bs.inputs['Coat Weight'].default_value = 1.0; bs.inputs['Coat Roughness'].default_value = 0.02
    return m
em = eye_mat()
for g in ('helper-l-eye', 'helper-r-eye'):
    c, r = eye_center(g)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=c, segments=32, ring_count=16); bpy.context.object.scale=(r*0.97,)*3; bpy.ops.object.transform_apply(scale=False)
    e = bpy.context.object; e.name = 'Eye_' + g[-5]; e.data.materials.append(em)
    for p in e.data.polygons: p.use_smooth = True
    e.location.z -= zmin
    vg = e.vertex_groups.new(name='head'); vg.add(list(range(len(e.data.vertices))), 1.0, 'REPLACE')
    mm = e.modifiers.new('Armature', 'ARMATURE'); mm.object = rig
    e.parent = rig; e.matrix_parent_inverse = rig.matrix_world.inverted()
bpy.context.view_layer.update()

# ---------- face paint (lips, stubble, lash line) ----------
def ss2(a, b, x):
    t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
cL, rl = eye_center('helper-l-eye'); cR, rr_ = eye_center('helper-r-eye'); em0 = (cL + cR) / 2
fp = body.data.color_attributes.new('facepaint', 'FLOAT_COLOR', 'POINT')
for v in body.data.vertices:
    d = v.co - em0
    front = ss2(0.02, -0.01, d.y)
    lips = 0.0
    if abs(d.x) < 0.03 and -0.092 < d.z < -0.060 and d.y < -0.012:
        ex = (d.x / 0.026) ** 2 + ((d.z + 0.0755) / 0.0135) ** 2
        lips = ss2(1.15, 0.75, ex)
    stub = 0.0
    if d.z < -0.05 and d.z > -0.165 and abs(d.x) < 0.078 and d.y < 0.03:
        stub = ss2(-0.05, -0.068, d.z) * ss2(0.078, 0.05, abs(d.x)) * ss2(0.03, 0.0, d.y)
        stub *= (1 - lips)
        stub *= 1 - 0.6 * ss2(-0.12, -0.165, d.z)
    lash = 0.0
    for c, r in ((cL, rl), (cR, rr_)):
        dd = (v.co - c).length
        if dd < r * 1.6 and v.co.z > c.z - 0.002 and v.co.y < c.y:
            lash = max(lash, ss2(r * 1.5, r * 1.08, dd) * ss2(c.z - 0.002, c.z + 0.004, v.co.z))
    fp.data[v.index].color = (lips, stub * 0.85, lash, 1)

# ---------- hair & brows ----------
import hn_hair as hh
eL, rL = eye_center('helper-l-eye'); eR, rR = eye_center('helper-r-eye')
eL = eL - Vector((0, 0, zmin)); eR = eR - Vector((0, 0, zmin))
eye_mid = (eL + eR) / 2
head_c = Vector((eye_mid.x, eye_mid.y + 0.088, eye_mid.z + 0.028))
hm = hh.hair_material('Hair · sun-browned black', 0.97, 0.12, 0.28)
scalp = hh.make_curves('Hair · textured side-part crop', hh.groom_scalp(body, head_c, eye_mid.z, eye_mid.y, count=90000), 0.00016, 0.00005, hm)
bm = hh.hair_material('Brows', 0.96, 0.1, 0.35)
brows = hh.make_curves('Brows', hh.groom_brows(body, eL, eR), 0.00009, 0.00003, bm)
for o in (scalp, brows):
    o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted()
print('HAIR_OK', len(scalp.data.curves))
# darken scalp under hair
mask = hh.groom_scalp.mask
ca = body.data.color_attributes.new('scalp', 'FLOAT_COLOR', 'POINT')
dg0 = bpy.context.evaluated_depsgraph_get()
for v in body.data.vertices:
    p = (rig.matrix_world @ v.co)  # rest ~ posed for head region
    m = mask(p)
    ca.data[v.index].color = (m, m, m, 1)



# ---------- render helpers ----------
def setup_render(samples=48):
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -0.55
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.36, 0.37, 0.39, 1); bg.inputs[1].default_value = 0.35
def light(name, loc, energy, size, color=(1, 1, 1), target=(0, 0, 1.0)):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.size = size; l.color = color
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
CAM = None
def camera():
    global CAM
    if CAM: return CAM
    c = bpy.data.cameras.new('cam'); CAM = bpy.data.objects.new('cam', c); sc.collection.objects.link(CAM); sc.camera = CAM; return CAM
def shoot(path, eye, target, lens=85, res=(800, 1200), ortho=None):
    c = camera(); c.location = eye; c.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    if ortho: c.data.type = 'ORTHO'; c.data.ortho_scale = ortho
    else: c.data.type = 'PERSP'; c.data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
def studio():
    setup_render()
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0)); g = bpy.context.object
    gm = bpy.data.materials.new('floor'); gm.use_nodes = True
    gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.25, 0.26, 1)
    gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.9; g.data.materials.append(gm)
    light('key', (2.4, -3.6, 3.0), 380, 2.2, (1, 0.95, 0.88))
    light('fill', (-3.0, -2.6, 1.6), 110, 3.0, (0.9, 0.94, 1.0))
    light('rim', (0.8, 3.4, 2.6), 320, 2.0, (1, 1, 1))
if STAGE == 'body':
    studio()
    shoot(OUT + '/body-front.png', (0, -6.5, 0.9), (0, 0, 0.88), lens=70, res=(600, 900))
    shoot(OUT + '/body-face.png', (0.18, -0.95, 1.62), (0, 0, 1.61), lens=85, res=(600, 600))
    bpy.ops.wm.save_as_mainfile(filepath=OUT + '/body.blend')

# ---------- landmarks (posed, world) ----------
import hn_cloth as hc
def bh(bn, tail=False):
    pb = rig.pose.bones[bn]; return rig.matrix_world @ (pb.tail if tail else pb.head)
SOLE = 0.024
LM = dict(neck=bh('neck01'), shL=bh('upperarm01.L'), shR=bh('upperarm01.R'), hipL=bh('upperleg01.L'), hipR=bh('upperleg01.R'),
          kneeL=bh('lowerleg01.L'), ankL=bh('foot.L'), ankR=bh('foot.R'), chest=bh('spine02'), wristL=bh('wrist.L'))
for k, v in LM.items(): print('LM', k, tuple(round(x, 3) for x in v))
def ss(a, b, x):
    t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def mat(name, rgb, rough, bump_scale=0, bump_strength=0, sheen=0, coord='Object'):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bs = nt.nodes['Principled BSDF']; N = nt.nodes; L = nt.links
    bs.inputs['Base Color'].default_value = (*rgb, 1); bs.inputs['Roughness'].default_value = rough
    if sheen: bs.inputs['Sheen Weight'].default_value = sheen
    if bump_scale:
        tc = N.new('ShaderNodeTexCoord'); wv = N.new('ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'DIAGONAL'
        wv.inputs['Scale'].default_value = bump_scale; wv.inputs['Distortion'].default_value = 1.5
        L.new(tc.outputs[coord], wv.inputs['Vector'])
        nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 40; L.new(tc.outputs[coord], nz.inputs['Vector'])
        mx = N.new('ShaderNodeMath'); mx.operation = 'ADD'; L.new(wv.outputs['Fac'], mx.inputs[0]); L.new(nz.outputs['Fac'], mx.inputs[1])
        bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump_strength; bp.inputs['Distance'].default_value = 0.0006
        L.new(mx.outputs[0], bp.inputs['Height']); L.new(bp.outputs['Normal'], bs.inputs['Normal'])
        # subtle colour variation (sun-fade on shoulders, wash on knees) through noise
        nz2 = N.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 3; L.new(tc.outputs[coord], nz2.inputs['Vector'])
        mc = N.new('ShaderNodeMix'); mc.data_type = 'RGBA'; mc.inputs['Factor'].default_value = 0.0
        L.new(nz2.outputs['Fac'], mc.inputs['Factor']); mc.inputs['A'].default_value = (*[c * 0.88 for c in rgb], 1); mc.inputs['B'].default_value = (*[min(1, c * 1.12) for c in rgb], 1)
        L.new(mc.outputs['Result'], bs.inputs['Base Color'])
    return m

if STAGE in ('all', 'cloth'):
    # lift the whole character onto the shoe soles
    rig.location.z += SOLE; bpy.context.view_layer.update()
    for k in LM: LM[k] = LM[k] + Vector((0, 0, SOLE))
    src = hc.eval_copy(body, 'BodyCollider'); W = hc.weights_of(body)
    hc.collider(src, 0.003)
    src.hide_render = True
    armw = lambda vs: sum(hc.bone_sum(W[v.index], ('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for v in vs) / len(vs)
    legw = lambda vs: sum(hc.bone_sum(W[v.index], ('upperleg', 'lowerleg', 'foot', 'toe')) for v in vs) / len(vs)
    headw = lambda vs: sum(hc.bone_sum(W[v.index], ('head', 'neck', 'jaw', 'special', 'oris', 'levator', 'oculi', 'orbicularis', 'temporalis', 'risorius', 'eye', 'tongue')) for v in vs) / len(vs)
    hipZ = (LM['hipL'].z + LM['hipR'].z) / 2
    # ---- trousers ----
    waist = hipZ + 0.085; them = LM['ankL'].z + 0.045
    def keep_tr(f):
        c = f.calc_center_median(); vs = f.verts
        return them < c.z < waist and armw(vs) < 0.3 and headw(vs) < 0.3
    tr = hc.extract(src, keep_tr, 'Trousers · charcoal straight work trousers'); hc.keep_largest(tr)
    hc.relax_and_offset(tr, lambda p: 0.010 + 0.010 * ss(LM['kneeL'].z + 0.05, them, p.z) + 0.006 * ss(hipZ - 0.05, hipZ - 0.15, p.z), smooth_iter=10, subdiv=1)
    pin = hc.pin_group(tr, lambda p: ss(waist - 0.05, waist - 0.01, p.z))
    hc.simulate(tr, frames=36, pin=pin, mass=0.35, tension=30, bending=0.6, air=2)
    hc.collider(tr, 0.003)
    print('TROUSERS', len(tr.data.vertices))
    # ---- shirt ----
    hem = hipZ - 0.035; neckZ = LM['neck'].z
    shl, shr = LM['shL'], LM['shR']
    def sleeve_t(c):
        best = 9
        for sh, el in ((shl, bh('lowerarm01.L')), (shr, bh('lowerarm01.R'))):
            ax = (el - sh); Lr = ax.length; ax.normalize(); t = (c - sh).dot(ax)
            if (c - (sh + ax * t)).length < 0.09: best = min(best, t)
        return best
    vbot = neckZ - 0.15
    def keep_sh(f):
        c = f.calc_center_median(); vs = f.verts
        if headw(vs) > 0.45: return False
        if c.z > neckZ - 0.01 and abs(c.x) < 0.07: return False
        if c.y < LM['chest'].y - 0.03 and abs(c.x) < 0.42 * max(0, c.z - vbot) and c.z > vbot: return False
        a = armw(vs)
        if a > 0.5:
            return sleeve_t(c) < 0.215
        return c.z > hem
    sh = hc.extract(src, keep_sh, 'Shirt · rust twill work shirt'); hc.keep_largest(sh)
    def off_sh(p):
        st = sleeve_t(p)
        if st < 0.4 and abs(p.x) > abs(shl.x) - 0.02:
            return 0.012 + 0.022 * ss(0.02, 0.21, st)
        return 0.012 + 0.030 * ss(LM['chest'].z, hem, p.z)
    hc.relax_and_offset(sh, off_sh, smooth_iter=14, subdiv=1)
    pin = hc.pin_group(sh, lambda p: ss(neckZ - 0.09, neckZ - 0.03, p.z) * (1 if abs(p.x) < abs(shl.x) + 0.03 else 0))
    hc.simulate(sh, frames=40, pin=pin, mass=0.22, tension=22, bending=0.25, air=2)
    print('SHIRT', len(sh.data.vertices))
    # collar: extrude the neckline outward and down
    loops, co = hc.boundary_loops(sh)
    neckloop = max(loops, key=lambda lp: sum(co[i].z for i in lp) / len(lp))
    nc = sum((co[i] for i in neckloop), Vector()) / len(neckloop)
    def cdir(p):
        d = p - nc; d.z = 0
        if d.length < 1e-6: return Vector((0, 0, -0.03))
        d.normalize(); return d * 0.042 + Vector((0, 0, -0.018 if p.y > nc.y - 0.02 else -0.03))
    collar = hc.extrude_band(sh, neckloop, cdir, 'Shirt collar · camp collar')
    # sleeve cuffs (rolled twice)
    cuffs = []
    for lp in loops:
        if lp is neckloop: continue
        cen = sum((co[i] for i in lp), Vector()) / len(lp)
        if abs(cen.x) > abs(shl.x) and cen.z > hem + 0.1:
            ax = (cen - (shl if cen.x > 0 else shr)).normalized()
            band = hc.extrude_band(sh, lp, lambda p, ax=ax, cen=cen: -ax * 0.038 + (p - cen).normalized() * 0.005, 'Sleeve cuff · rolled')
            cuffs.append(band)
    shirt_m = mat('Twill · rust orange work shirt', (0.34, 0.085, 0.03), 0.82, 900, 0.25, sheen=0.15)
    for o in [sh, collar] + cuffs:
        o.data.materials.append(shirt_m); hc.solidify(o, 0.0022)
    tr.data.materials.append(mat('Twill · washed charcoal trousers', (0.040, 0.043, 0.046), 0.86, 700, 0.3, sheen=0.1)); hc.solidify(tr, 0.0025)
    # buttons down the placket
    for i in range(5):
        z = vbot - 0.005 - i * 0.085
        if z < hem + 0.04: break
        # find shirt surface point at x=0 front
        best = min(sh.data.vertices, key=lambda v: (v.co.x) ** 2 + (v.co.z - z) ** 2 + (0 if v.co.y < LM['chest'].y else 1))
        bpy.ops.mesh.primitive_cylinder_add(radius=0.0055, depth=0.002, location=best.co + Vector((0, -0.0035, 0)), rotation=(math.pi / 2, 0, 0), vertices=16)
        b = bpy.context.object; b.name = 'Button'; b.data.materials.append(mat('Horn button', (0.06, 0.04, 0.03), 0.35))
    # ---- shoes: lofted canvas plimsolls ----
    import hn_shoe
    canvas = mat('Canvas · off-white plimsoll', (0.55, 0.52, 0.45), 0.92, 1400, 0.25)
    gum = mat('Rubber · warm gum sole', (0.20, 0.14, 0.09), 0.65)
    for sd, s_ in ((1, 'L'), (-1, 'R')):
        ank = bh('foot.' + s_); tt = bh('toe3-1.' + s_, tail=True)
        heel = ank + (ank - tt).normalized() * 0.075; heel.z = 0
        toe = tt + (tt - ank).normalized() * 0.022; toe.z = 0
        heel.x += 0.0; hn_shoe.plimsoll('Shoe ' + s_ + ' · canvas plimsoll', heel, toe, sd, SOLE, canvas, gum)
    hide = body.vertex_groups.new(name='inside_shoe')
    for v in body.data.vertices:
        if (rig.matrix_world @ v.co).z < LM['ankL'].z + 0.012 and abs(v.co.x) > 0.06: hide.add([v.index], 1.0, 'REPLACE')
    mk = body.modifiers.new('HideFeet', 'MASK'); mk.vertex_group = 'inside_shoe'; mk.invert_vertex_group = True
    print('SHOES OK')
    # ---- towel over the left shoulder ----
    shL = LM['shL']; top = shL.z + 0.075
    nx, ny = 12, 50; Wd, Ln = 0.17, 0.70
    vs = []; fs = []
    for j in range(ny + 1):
        s_ = -0.30 + Ln * j / ny   # front (-y) to back (+y)
        for i in range(nx + 1):
            x = 0.165 + Wd * (i / nx - 0.5)
            y = LM['chest'].y + s_ if abs(s_) < 0.09 else LM['chest'].y + math.copysign(0.09, s_)
            z = top + 0.05 - max(0, abs(s_) - 0.09)
            y += math.copysign(0.11, s_) if abs(s_) > 0.09 else 0
            vs.append((x, y, z))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i; fs.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new('Towel'); me.from_pydata(vs, [], fs)
    tw = bpy.data.objects.new('Towel · terry, one yellowed end', me); bpy.context.scene.collection.objects.link(tw)
    for p in me.polygons: p.use_smooth = True
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(o, dg) for o in (sh, collar, src)]
    def cast(o, d):
        best = None
        for t in trees:
            hh_ = t.ray_cast(o, d)
            if hh_[0] is not None and (best is None or hh_[3] < best[3]): best = hh_
        return best
    import math as _m
    newco = {}
    for i in range(nx + 1):
        xi = 0.165 + Wd * (i / nx - 0.5)
        Cc = Vector((xi, LM['chest'].y + 0.01, shL.z - 0.15))
        cont = []
        for k in range(61):
            th = _m.radians(-95 + 190 * k / 60)
            d = Vector((0, _m.sin(th), _m.cos(th)))
            hit = cast(Cc + d * 0.6, -d)
            if hit and hit[0].z < shL.z + 0.11: cont.append(hit[0] + hit[1].normalized() * 0.013)
        # arc length
        acc = [0.0]
        for p0, p1 in zip(cont, cont[1:]): acc.append(acc[-1] + (p1 - p0).length)
        # top of the towel sits slightly behind the shoulder crest (theta ~ +8 deg)
        mid = acc[int(len(acc) * 0.54)]
        for j in range(ny + 1):
            s_ = -0.30 + Ln * j / ny  # arc offset from the crest; negative = front
            target = mid + s_
            if target <= 0:
                p = cont[0] + Vector((0, -0.004, target))
            elif target >= acc[-1]:
                p = cont[-1] + Vector((0, 0.004, -(target - acc[-1])))
            else:
                k = max(n for n in range(len(acc)) if acc[n] <= target)
                k = min(k, len(cont) - 2); f = (target - acc[k]) / max(1e-6, acc[k + 1] - acc[k])
                p = cont[k].lerp(cont[k + 1], f)
            p += Vector((0, 0, 0.002 * _m.sin(j * 0.9 + i * 0.4)))
            newco[j * (nx + 1) + i] = p
    for idx, p in newco.items(): tw.data.vertices[idx].co = p
    sm = tw.modifiers.new('Smooth', 'SMOOTH'); sm.factor = 0.6; sm.iterations = 4
    tw.data.materials.append(mat('Terry · off-white towel', (0.70, 0.66, 0.56), 0.95, 2600, 0.6, sheen=0.5)); hc.solidify(tw, 0.004)
    print('TOWEL OK')
    # ---- father's mechanical watch on the left wrist ----
    wr = bh('wrist.L'); la = (wr - bh('lowerarm02.L')).normalized()
    pos = wr - la * 0.035
    bpy.ops.mesh.primitive_torus_add(major_radius=0.031, minor_radius=0.0055, location=pos)
    band = bpy.context.object; band.rotation_euler = la.to_track_quat('Z', 'Y').to_euler(); band.scale = (1, 0.78, 1)
    band.data.materials.append(mat('Leather · dark brown strap', (0.06, 0.03, 0.015), 0.55))
    out = Vector((1, 0, 0)) - la * la.x; out.normalize()
    bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.008, location=pos + out * 0.03, vertices=32)
    case = bpy.context.object; case.rotation_euler = out.to_track_quat('Z', 'Y').to_euler()
    case.data.materials.append(mat('Steel · worn watch case', (0.55, 0.5, 0.42), 0.35)); case.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1
    print('WATCH OK')
    bpy.ops.wm.save_as_mainfile(filepath=OUT + '/asheng-concept.blend')
    # ---------- concept sheet renders ----------
    studio()
    sc.cycles.samples = 64
    c = Vector((0, 0, 0.9))
    for nm, eye in (('front', (0, -8, 0.9)), ('side', (8, 0, 0.9)), ('back', (0, 8, 0.9))):
        shoot(OUT + '/turn-%s.png' % nm, eye, c, res=(700, 1100), ortho=2.05)
    shoot(OUT + '/turn-34.png', (3.9, -5.6, 1.45), (0, 0, 0.92), lens=75, res=(700, 1100))
    shoot(OUT + '/face-front.png', (0.0, -0.9, 1.69), (0, -0.03, 1.665), lens=90, res=(800, 800))
    shoot(OUT + '/face-34.png', (0.55, -0.72, 1.70), (0.0, -0.02, 1.66), lens=90, res=(800, 800))
    shoot(OUT + '/detail-towel-watch.png', (0.95, -1.05, 1.25), (0.25, -0.05, 1.12), lens=60, res=(800, 800))
    shoot(OUT + '/detail-trousers-shoes.png', (0.6, -1.6, 0.35), (0.05, 0, 0.2), lens=55, res=(800, 800))
    # silhouette: everything black on white
    blk = bpy.data.materials.new('sil'); blk.use_nodes = True
    nt = blk.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF']); em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (0, 0, 0, 1)
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    for o in bpy.data.objects:
        if o.type in ('MESH', 'CURVES') and o.name != 'Plane' and not o.hide_render:
            for i in range(len(o.data.materials)): o.data.materials[i] = blk
        if o.name == 'Plane': o.hide_render = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); sc.world.node_tree.nodes['Background'].inputs[1].default_value = 1
    sc.view_settings.view_transform = 'Standard'; sc.cycles.samples = 8
    for nm, eye in (('front', (0, -8, 0.9)), ('side', (8, 0, 0.9))):
        shoot(OUT + '/sil-%s.png' % nm, eye, c, res=(350, 550), ortho=2.05)
