# Audit renders: same cameras/lights for every character. Offline Cycles CPU render, not a game capture.
import bpy, sys, math, os, mathutils
args=sys.argv[sys.argv.index('--')+1:]
glb, outdir, tag = args[0], args[1], args[2]
views = args[3].split(',') if len(args)>3 else ['front','side','back','top','face','hand']
os.makedirs(outdir, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
for o in list(bpy.data.objects):
    if o.type=='MESH' and (o.name.startswith('Icosphere') or len(o.data.vertices)<50):
        bpy.data.objects.remove(o)
meshes=[o for o in bpy.data.objects if o.type=='MESH']
dg=bpy.context.evaluated_depsgraph_get()
pts=[]
for o in meshes:
    e=o.evaluated_get(dg); m=e.to_mesh()
    pts+= [o.matrix_world@v.co for v in m.vertices]; e.to_mesh_clear()
mn=mathutils.Vector((min(p.x for p in pts),min(p.y for p in pts),min(p.z for p in pts)))
mx=mathutils.Vector((max(p.x for p in pts),max(p.y for p in pts),max(p.z for p in pts)))
H=mx.z-mn.z; cx=(mn.x+mx.x)/2; cy=(mn.y+mx.y)/2
print('BBOX',tuple(round(x,3) for x in mn),tuple(round(x,3) for x in mx))
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=40
sc.cycles.use_denoising=True
try: sc.cycles.denoiser='OPENIMAGEDENOISE'
except Exception: pass
sc.view_settings.view_transform='AgX'; sc.view_settings.look='None'
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True
w.node_tree.nodes['Background'].inputs[0].default_value=(0.32,0.34,0.37,1); w.node_tree.nodes['Background'].inputs[1].default_value=0.6
# ground plane
bpy.ops.mesh.primitive_plane_add(size=12, location=(cx,cy,mn.z-0.0005))
g=bpy.context.object; gm=bpy.data.materials.new('ground'); gm.use_nodes=True
gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.08,0.08,0.085,1)
gm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=0.8; g.data.materials.append(gm)
def area(name,loc,energy,size,color=(1,1,1)):
    l=bpy.data.lights.new(name,'AREA'); l.energy=energy; l.size=size; l.color=color
    o=bpy.data.objects.new(name,l); sc.collection.objects.link(o); o.location=loc
    d=mathutils.Vector((cx,cy,mn.z+H*0.55))-o.location
    o.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
# glTF: forward is -Z in GLB => Blender +Y? glTF -Z forward maps to Blender +Y. Character faces -Y in Blender after import if it faced +Z in glTF.
# Determine facing from nose: assume glTF forward -Z -> Blender +Y. Detect via eye mesh y.
eyes=[o for o in meshes if 'Eye' in o.name or 'eye' in o.name]
facing=1.0
if eyes:
    ey=[o.matrix_world@v.co for v in eyes[0].data.vertices]
    facing = 1.0 if sum(p.y for p in ey)/len(ey) > cy else -1.0
print('FACING', facing)
F=mathutils.Vector((0,facing,0))
key=mathutils.Vector((cx,cy,0))+F*4+mathutils.Vector((2.6,0,mn.z+H*0.9)); area('key',key,900,2.5,(1,0.96,0.9))
area('fill',mathutils.Vector((cx,cy,0))+F*3.5+mathutils.Vector((-3.2,0,mn.z+H*0.5)),300,3,(0.9,0.95,1))
area('rim',mathutils.Vector((cx,cy,0))-F*3.5+mathutils.Vector((1.5,0,mn.z+H*1.1)),700,2)
cam=bpy.data.cameras.new('cam'); co=bpy.data.objects.new('cam',cam); sc.collection.objects.link(co); sc.camera=co
def shoot(name,eye,target,lens,res):
    co.location=eye; d=target-eye; co.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
    cam.lens=lens; sc.render.resolution_x,sc.render.resolution_y=res
    sc.render.filepath=os.path.join(outdir,f'{tag}-{name}.png'); bpy.ops.render.render(write_still=True)
mid=mathutils.Vector((cx,cy,mn.z+H*0.5)); R=mathutils.Matrix.Rotation
headz=mn.z+H*0.935
for v in views:
    if v=='front': shoot(v,mid+F*5.2,mid,82,(600,900))
    if v=='side': shoot(v,mid+mathutils.Vector((5.2,0,0)),mid,82,(600,900))
    if v=='back': shoot(v,mid-F*5.2,mid,82,(600,900))
    if v=='top': shoot(v,mid+F*3.0+mathutils.Vector((2.2,0,3.6)),mid,50,(700,700))
    if v=='face':
        t=mathutils.Vector((cx,cy,headz)); shoot(v,t+F*0.95+mathutils.Vector((0.25,0,0.03)),t,85,(640,640))
    if v=='hand':
        hz=mn.z+H*0.47; t=mathutils.Vector((mn.x+0.06 if facing>0 else mx.x-0.06,cy,hz)); t=mathutils.Vector((mx.x-0.08,cy,hz))
        shoot(v,t+F*0.55+mathutils.Vector((0.35,0,0.05)),t,85,(640,640))
print('DONE',tag)
