"""Deterministic asset audit across hainan-online-open and reference worktree assets.

Run via:
  blender --background --python landmarks-regenesis/pipeline/audit_existing_assets.py -- \
    --repo /Users/a11/manyiwant/hainan-online-regenesis-landmarks \
    --open-docs /Users/a11/manyiwant/hainan-online-open/docs \
    --out /Users/a11/manyiwant/hainan-online-regenesis-landmarks/landmarks-regenesis/audit.json
"""
import argparse
import json
import os
import sys
import bpy
import bmesh
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--repo', required=True)
    p.add_argument('--open-docs', default='')
    p.add_argument('--out', required=True)
    return p.parse_args(argv)


def inspect_scene(path, kind):
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    verts_raw = 0
    verts_welded = 0
    faces = 0
    tris = 0
    uv_meshes = 0
    nm_before = 0
    nm_after = 0
    zero_area = 0
    mins = [1e12, 1e12, 1e12]
    maxs = [-1e12, -1e12, -1e12]
    for o in meshes:
        me = o.data
        verts_raw += len(me.vertices)
        faces += len(me.polygons)
        tris += sum(max(1, len(p.vertices) - 2) for p in me.polygons)
        if len(me.uv_layers) > 0:
            uv_meshes += 1
        for corner in o.bound_box:
            w = o.matrix_world @ Vector(corner)
            for k in range(3):
                mins[k] = min(mins[k], w[k])
                maxs[k] = max(maxs[k], w[k])
        bm = bmesh.new()
        bm.from_mesh(me)
        nm_before += sum(1 for e in bm.edges if not e.is_manifold)
        zero_area += sum(1 for f in bm.faces if f.calc_area() < 1e-8)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        verts_welded += len(bm.verts)
        nm_after += sum(1 for e in bm.edges if not e.is_manifold)
        bm.free()

    dims = [round(maxs[k] - mins[k], 2) for k in range(3)] if meshes else [0, 0, 0]
    mats = [m.name for m in bpy.data.materials]
    imgs = [
        {'name': img.name, 'w': img.size[0], 'h': img.size[1], 'packed': img.packed_file is not None}
        for img in bpy.data.images
        if img.name not in ('Render Result', 'Viewer Node')
    ]
    return {
        'path': path,
        'kind': kind,
        'size_kb': round(os.path.getsize(path) / 1024, 1),
        'objects': len(meshes),
        'verts_raw': verts_raw,
        'verts_welded': verts_welded,
        'weld_savings_pct': round((1 - verts_welded / verts_raw) * 100, 1) if verts_raw else 0.0,
        'faces': faces,
        'tris': tris,
        'dims_m': dims,
        'bbox_min': [round(x, 2) for x in mins] if meshes else [0, 0, 0],
        'bbox_max': [round(x, 2) for x in maxs] if meshes else [0, 0, 0],
        'uv_meshes': uv_meshes,
        'uv_total': len(meshes),
        'non_manifold_before_weld': nm_before,
        'non_manifold_after_weld': nm_after,
        'zero_area_faces': zero_area,
        'materials_count': len(mats),
        'images_count': len(imgs),
        'images_sample': imgs[:8],
    }


def main():
    args = parse_args()
    targets = []

    def add(rel_or_abs, group, category):
        p = rel_or_abs if os.path.isabs(rel_or_abs) else os.path.join(args.repo, rel_or_abs)
        if os.path.exists(p):
            targets.append((p, group, category))

    # PROJECT ICONS applied .blend and .glb
    for lm, prefix in [('bridge', 'century-bridge'), ('clock', 'clock'), ('sky', 'sky-mountain')]:
        add(f'project-icons-claude/materials/applied/{lm}/source/{prefix}-materials.blend', f'icons_applied_{lm}', 'blend')
        for g in sorted(os.listdir(os.path.join(args.repo, f'project-icons-claude/materials/applied/{lm}/game'))):
            if g.endswith('.glb'):
                add(f'project-icons-claude/materials/applied/{lm}/game/{g}', f'icons_applied_{lm}', 'glb')

    # 8815 native bundle GLBs
    for lm in ('bridge', 'clock', 'sky'):
        d = os.path.join(args.repo, '8815/bundle', lm)
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.endswith('.glb'):
                    add(os.path.join(d, f), f'8815_bundle_{lm}', 'glb')

    # 8815 MOTOR fleet (LOD1 representative + count LOD0/LOD2 sizes)
    motor_dir = os.path.join(args.repo, '8815/motor')
    if os.path.isdir(motor_dir):
        for entry in sorted(os.listdir(motor_dir)):
            sub = os.path.join(motor_dir, entry)
            if os.path.isdir(sub):
                for f in sorted(os.listdir(sub)):
                    if f.endswith('_lod1.glb'):
                        add(os.path.join(sub, f), f'motor_{entry}', 'glb')

    # Docs draft hero (flagged check)
    if args.open_docs:
        add(os.path.join(args.open_docs, 'haikou_bay_hero.blend'), 'docs_draft_bay_hero', 'blend')
        add(os.path.join(args.open_docs, 'haikou-bay-hero.glb'), 'docs_draft_bay_hero', 'glb')

    # Human reference if extracted
    add('landmarks-regenesis/shared/human/asheng-rebirth.glb', 'shared_human', 'glb')

    results = []
    for path, group, kind in targets:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        try:
            if kind == 'blend':
                bpy.ops.wm.open_mainfile(filepath=path)
            else:
                bpy.ops.import_scene.gltf(filepath=path)
            rec = inspect_scene(path, kind)
            rec['group'] = group
            rec['name'] = os.path.basename(path)
            results.append(rec)
            print(f"[audit] {group:24s} {rec['name']:36s} tris={rec['tris']:7d} v={rec['verts_raw']:7d}->{rec['verts_welded']:7d} uv={rec['uv_meshes']}/{rec['uv_total']} nm={rec['non_manifold_after_weld']:6d}", flush=True)
        except Exception as e:
            results.append({'group': group, 'name': os.path.basename(path), 'path': path, 'error': str(e)})
            print(f"[audit] ERROR {path}: {e}", flush=True)

    # Poly Haven texture sets summary
    ph_dir = os.path.join(args.repo, 'assets/polyhaven-icons')
    ph_sets = []
    if os.path.isdir(ph_dir):
        for s in sorted(os.listdir(ph_dir)):
            sub = os.path.join(ph_dir, s)
            if os.path.isdir(sub):
                maps = sorted(os.listdir(sub))
                ph_sets.append({'name': s, 'maps': len(maps), 'files': maps})

    payload = {
        'blender_version': bpy.app.version_string,
        'assets': results,
        'polyhaven_sets': ph_sets,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    print(f"[audit] wrote {args.out} ({len(results)} assets, {len(ph_sets)} PBR sets)", flush=True)


if __name__ == '__main__':
    main()
