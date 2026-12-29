"""Offline Blender inventory. Run with --background --factory-startup --disable-autoexec."""
from pathlib import Path
import bpy
import hashlib
import json
import math
import sys

ROOT=Path(__file__).resolve().parents[1]
folder=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if folder==ROOT or ROOT in folder.parents:
    raise ValueError('keep review outside Git')
folder.mkdir(parents=True,exist_ok=True)
items=[]
for site in ('clock','bridge','sky'):
    sources=list((ROOT/'project-icons-claude/materials/applied'/site/'source').glob('*.blend'))
    if len(sources)!=1:
        raise ValueError('expected one reviewed source per site')
    src=sources[0]
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    deps=bpy.context.evaluated_depsgraph_get()
    meshes=0
    triangles=0
    bounds=[[math.inf]*3,[-math.inf]*3]
    for obj in scene.objects:
        if obj.type!='MESH':
            continue
        mesh_obj=obj.evaluated_get(deps)
        mesh=mesh_obj.to_mesh()
        try:
            mesh.calc_loop_triangles()
            triangles+=len(mesh.loop_triangles)
            meshes+=1
            for v in mesh.vertices:
                point=mesh_obj.matrix_world@v.co
                if any(not math.isfinite(x) for x in point):
                    raise ValueError('non-finite vertex')
                for i,x in enumerate(point):
                    bounds[0][i]=min(bounds[0][i],x)
                    bounds[1][i]=max(bounds[1][i],x)
        finally:
            mesh_obj.to_mesh_clear()
    if not meshes or not triangles:
        raise ValueError('empty landmark source')
    imgs=[i for i in bpy.data.images if i.source=='FILE']
    missing=[i.name for i in imgs if not i.packed_file and not Path(bpy.path.abspath(i.filepath)).is_file()]
    items.append(dict(id=site,source=str(src.relative_to(ROOT)),sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        meshes=meshes,triangles=triangles,materialSlots=len(bpy.data.materials),images=len(imgs),
        missingImages=missing,boundsBlenderXYZ=bounds,unitScale=scene.unit_settings.scale_length))
with (folder/'blend-receipts.json').open('x') as f:
    json.dump(dict(schema='haikou.source-inventory.v1',tool=bpy.app.version_string,
                   mode='Blender source evaluation only',items=items),f,ensure_ascii=False,indent=2,allow_nan=False)
print('Checked',len(items),'editable sources')
