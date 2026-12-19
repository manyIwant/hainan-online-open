"""Hainan Character Rig: 74 deform bones derived from the MakeHuman CC0 default skeleton.
Bone placement and weights come from MakeHuman (CC0); the selection, merging, naming,
compatibility map and limits are this project's."""
import bpy
from mathutils import Vector

FACE_TO_JAW = ('jaw', 'tongue', 'oris02', 'oris06', 'oris07', 'special04')
LEGACY = {  # old 15-bone control names -> new bones (runtime compatibility layer)
    'Pelvis': 'pelvis', 'Chest': 'chest', 'Head': 'head',
    'ArmL': 'upperarm_L', 'ArmR': 'upperarm_R', 'ElbowL': 'lowerarm_L', 'ElbowR': 'lowerarm_R',
    'HandL': 'hand_L', 'HandR': 'hand_R', 'ThighL': 'thigh_L', 'ThighR': 'thigh_R',
    'ShinL': 'calf_L', 'ShinR': 'calf_R', 'FootL': 'foot_L', 'FootR': 'foot_R'}

def mh_to_hn(mh):
    """map a MakeHuman bone name to its Hainan rig bone"""
    side = ''
    if mh.endswith('.L'): side = '_L'
    elif mh.endswith('.R'): side = '_R'
    b = mh[:-2] if side else mh
    T = {'spine05': 'spine_01', 'spine04': 'spine_02', 'spine03': 'spine_03', 'spine02': 'spine_04', 'spine01': 'chest',
         'breast': 'chest', 'neck01': 'neck_01', 'neck02': 'neck_02', 'neck03': 'neck_02', 'head': 'head',
         'root': 'pelvis', 'pelvis': 'pelvis', 'clavicle': 'clavicle', 'shoulder01': 'scapula',
         'upperarm01': 'upperarm', 'upperarm02': 'upperarm_twist', 'lowerarm01': 'lowerarm', 'lowerarm02': 'lowerarm_twist',
         'wrist': 'hand', 'upperleg01': 'thigh', 'upperleg02': 'thigh_twist', 'lowerleg01': 'calf', 'lowerleg02': 'calf_twist',
         'foot': 'foot', 'eye': 'eye'}
    if b in T:
        n = T[b]
        if n in ('chest', 'pelvis'): return n
        return n + side
    if b.startswith('metacarpal'): return 'metacarpal_%s%s' % (b[-1], side)
    if b.startswith('finger'):
        f, k = b[6:].split('-'); nm = {'1': 'thumb', '2': 'index', '3': 'middle', '4': 'ring', '5': 'pinky'}[f]
        return '%s_0%s%s' % (nm, k, side)
    if b.startswith('toe'): return 'ball' + side
    if any(b.startswith(p) for p in FACE_TO_JAW): return 'jaw'
    return 'head'  # remaining facial muscle bones

# bone that defines the placement of each HN bone (first MH bone in this list wins)
PLACEMENT = {'pelvis': 'root', 'ball': 'toe3-1'}

def build(mh_rig, meshes, name='HN_Character_Rig'):
    sc = bpy.context.scene
    mharm = mh_rig.data
    # decide placement bones
    place = {}
    for b in mharm.bones:
        hn = mh_to_hn(b.name)
        stem = hn[:-2] if hn.endswith(('_L', '_R')) else hn
        side = hn[-2:] if hn.endswith(('_L', '_R')) else ''
        want = PLACEMENT.get(stem)
        if want:
            if b.name == want + ('.' + side[1] if side else ''): place[hn] = b.name
        elif hn not in place:
            # prefer the MH bone whose own mapping is "primary" (not merged)
            if b.name in ('neck03',) or b.name.startswith('breast') or b.name.startswith('pelvis'): continue
            if hn in ('head', 'jaw') and b.name not in ('head', 'jaw'): continue
            place[hn] = b.name
    arm = bpy.data.armatures.new(name); ro = bpy.data.objects.new(name, arm); sc.collection.objects.link(ro)
    ro.matrix_world = mh_rig.matrix_world.copy()
    bpy.context.view_layer.objects.active = ro
    # read MH rest data
    rest = {b.name: (b.head_local.copy(), b.tail_local.copy(), b.matrix_local.to_3x3()) for b in mharm.bones}
    parent_of = {b.name: (b.parent.name if b.parent else None) for b in mharm.bones}
    bpy.ops.object.mode_set(mode='EDIT')
    eb = {}
    r = arm.edit_bones.new('root'); r.head = Vector((0, 0, -mh_rig.location.z)) * 0; r.tail = r.head + Vector((0, 0.15, 0))
    eb['root'] = r
    for hn, mb in place.items():
        h, t, m3 = rest[mb]
        b = arm.edit_bones.new(hn); b.head = h; b.tail = t
        b.align_roll(m3.col[2])
        eb[hn] = b
    if 'ball_L' in eb:
        for s in ('L', 'R'):
            eb['ball_' + s].tail = rest['toe3-3.' + s][1] if ('toe3-3.' + s) in rest else eb['ball_' + s].tail
    # root sits on the ground under the pelvis (rig object space)
    eb['root'].head = Vector((eb['pelvis'].head.x, eb['pelvis'].head.y, -mh_rig.location.z * 0 + min(e.head.z for e in eb.values() if e.name.startswith('ball'))))
    eb['root'].tail = eb['root'].head + Vector((0, 0.2, 0))
    for hn, mb in place.items():
        p = parent_of[mb]
        while p is not None and mh_to_hn(p) == hn: p = parent_of[p]
        eb[hn].parent = eb[mh_to_hn(p)] if p else eb['root']
    eb['pelvis'].parent = eb['root']
    bpy.ops.object.mode_set(mode='OBJECT')
    # weights
    for me_ob in meshes:
        names = {g.index: g.name for g in me_ob.vertex_groups}
        acc = []
        for v in me_ob.data.vertices:
            d = {}
            for g in v.groups:
                nm = names[g.group]
                if nm in mharm.bones:
                    hn = mh_to_hn(nm); d[hn] = d.get(hn, 0) + g.weight
            top = sorted(d.items(), key=lambda kv: -kv[1])[:4]
            s = sum(w for _, w in top)
            acc.append([(k, w / s) for k, w in top] if s > 0 else [])
        for g in list(me_ob.vertex_groups):
            if g.name in mharm.bones: me_ob.vertex_groups.remove(g)
        groups = {}
        for vi, lst in enumerate(acc):
            for k, w in lst:
                if k not in groups: groups[k] = me_ob.vertex_groups.new(name=k)
                groups[k].add([vi], w, 'REPLACE')
        for m in me_ob.modifiers:
            if m.type == 'ARMATURE': m.object = ro
        me_ob.parent = ro
    return ro, place
