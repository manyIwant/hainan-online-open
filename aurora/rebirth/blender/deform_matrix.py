"""Extreme-pose deformation matrix for the Hainan Character Rig (clay render, offline)."""
import bpy, sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
DEFORM_OUT = sys.argv[sys.argv.index('--') + 1]; os.makedirs(DEFORM_OUT, exist_ok=True)
sys.argv = ['x', '--', '/tmp/dm', 'none']
src = open(os.path.join(HERE, 'concept.py')).read(); src = src[:src.index('# ---------- pose')]
exec(compile(src, 'concept', 'exec'))
import hn_rig
from mathutils import Vector, Matrix
ro, place = hn_rig.build(rig, [body]); bpy.data.objects.remove(rig)
clay = bpy.data.materials.new('clay'); clay.use_nodes = True
b = clay.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.55, 0.5, 0.46, 1); b.inputs['Roughness'].default_value = 0.6
body.data.materials.clear(); body.data.materials.append(clay)
for o in list(bpy.data.objects):
    if o.name.startswith('Eye_'): bpy.data.objects.remove(o)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[1].default_value = 0.4
def light(loc, e):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = 2; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0, 0, 1)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
light((2, -3, 3), 500); light((-3, -2, 2), 200); light((0, 3, 3), 300)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
def reset():
    for pb in ro.pose.bones: pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)
def wrot(bn, axis, deg):
    pb = ro.pose.bones[bn]; bpy.context.view_layer.update()
    M = ro.matrix_world @ pb.matrix; loc = M.to_translation()
    pb.matrix = ro.matrix_world.inverted() @ (Matrix.Translation(loc) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-loc) @ M)
    bpy.context.view_layer.update()
def head(bn): bpy.context.view_layer.update(); return ro.matrix_world @ ro.pose.bones[bn].head
def shot(name, target, eye_off, lens=60):
    t = head(target) if isinstance(target, str) else target
    cam.location = t + Vector(eye_off); cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
    sc.render.resolution_x = sc.render.resolution_y = 520; sc.render.filepath = os.path.join(DEFORM_OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
Y, X = Vector((0, 1, 0)), Vector((1, 0, 0))
POSES = [
 ('arm-down', lambda: wrot('upperarm_L', Y, 40), 'upperarm_L', (0.25, -0.75, 0.05)),
 ('arm-raise-90', lambda: wrot('upperarm_L', Y, -40), 'upperarm_L', (0.25, -0.75, 0.1)),
 ('arm-raise-160', lambda: (wrot('clavicle_L', Y, -12), wrot('upperarm_L', Y, -100)), 'upperarm_L', (0.25, -0.75, 0.15)),
 ('elbow-140', lambda: (wrot('upperarm_L', Y, 40), wrot('lowerarm_L', X, -140)), 'lowerarm_L', (0.3, -0.6, 0.0)),
 ('wrist-flex-60', lambda: (wrot('upperarm_L', Y, 40), wrot('hand_L', X, 60)), 'hand_L', (0.25, -0.4, 0.0)),
 ('forearm-twist-90', lambda: (wrot('upperarm_L', Y, 40), wrot('lowerarm_twist_L', (head('hand_L') - head('lowerarm_L')).normalized(), 90)), 'lowerarm_L', (0.25, -0.5, 0.0)),
 ('knee-120', lambda: (wrot('thigh_L', X, -70), wrot('calf_L', X, 120)), 'calf_L', (0.6, -0.4, 0.1)),
 ('sit-hip-90', lambda: (wrot('thigh_L', X, -90), wrot('thigh_R', X, -90), wrot('calf_L', X, 90), wrot('calf_R', X, 90)), 'pelvis', (0.75, -0.55, 0.1)),
]
for name, fn, tgt, off in POSES:
    reset(); bpy.context.view_layer.update(); fn(); shot(name, tgt, off)
print('DEFORM_DONE')
