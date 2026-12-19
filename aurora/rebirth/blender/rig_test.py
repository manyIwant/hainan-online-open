import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ['x', '--', '/tmp/rigtest', 'none']
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'concept.py')).read()
src = src[:src.index('# ---------- pose')]
exec(compile(src, 'concept', 'exec'))
import hn_rig
ro, place = hn_rig.build(rig, [body])
print('HN_BONES', len(ro.data.bones))
missing = [b.name for b in ro.data.bones]
print(sorted(missing))
mx = max(len(v.groups) for v in body.data.vertices)
print('MAX_INFLUENCE', mx)
bad = [b.name for b in ro.data.bones if b.parent is None]
print('ROOTS', bad)
for b in ('upperarm_L', 'hand_L', 'thumb_01_L', 'ball_L', 'jaw', 'eye_L', 'scapula_L', 'chest'):
    bb = ro.data.bones[b]; print(b, '<-', place.get(b), 'parent', bb.parent.name if bb.parent else None)
bpy.data.objects.remove(rig)
os.makedirs('/tmp/rigtest', exist_ok=True)
bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); ro.select_set(True)
bpy.ops.export_scene.gltf(filepath='/tmp/rigtest/body_hnrig.glb', use_selection=True, export_skins=True, export_animations=False)
print('GLB', os.path.getsize('/tmp/rigtest/body_hnrig.glb'))
