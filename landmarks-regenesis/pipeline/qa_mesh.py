"""Automated geometry, UV, normal, scale, and PBR texture QA for .blend or .glb files.

Usage:
  blender --background --python landmarks-regenesis/pipeline/qa_mesh.py -- \
    --input path/to/asset.glb --out path/to/qa_report.json [--strict] [--max-draw-calls 200]
"""
import argparse
import json
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--strict', action='store_true')
    p.add_argument('--require-full-uv', action='store_true')
    p.add_argument('--max-draw-calls', type=int, default=400)
    p.add_argument('--expected-dims', nargs=3, type=float, default=None,
                   help='Expected bbox dims (dx dy dz) in metres; checks within +/-25%%')
    return p.parse_args(argv)


def is_color_socket_link(mat, img):
    if not mat or not mat.use_nodes:
        return None
    for node in mat.node_tree.nodes:
        if node.type == 'TEX_IMAGE' and node.image == img:
            for out in node.outputs:
                for link in out.links:
                    if link.to_node.type == 'BSDF_PRINCIPLED' and link.to_socket.name == 'Base Color':
                        return 'color'
                    if link.to_node.type == 'NORMAL_MAP':
                        return 'non_color'
                    if link.to_node.type == 'BSDF_PRINCIPLED' and link.to_socket.name in ('Roughness', 'Metallic', 'Alpha'):
                        return 'non_color'
                    if link.to_node.type == 'SEPARATE_COLOR':
                        return 'non_color'
    return None


def main():
    args = parse_args()
    path = os.path.abspath(args.input)
    if not os.path.exists(path):
        print(f'[qa] ERROR missing file: {path}', file=sys.stderr)
        sys.exit(2)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.lower().endswith('.blend'):
        bpy.ops.wm.open_mainfile(filepath=path)
    elif path.lower().endswith(('.glb', '.gltf')):
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        print(f'[qa] ERROR unsupported format: {path}', file=sys.stderr)
        sys.exit(2)

    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    total_verts = 0
    total_faces = 0
    total_tris = 0
    total_nm = 0
    total_zero_area = 0
    total_dup_faces = 0
    total_loose_verts = 0
    total_nan_verts = 0
    uv_present = 0
    draw_calls = 0
    unique_mesh_data = set()
    instanced_objects = 0

    mins = [1e12, 1e12, 1e12]
    maxs = [-1e12, -1e12, -1e12]
    missing_uv_objects = []
    worst_nm = []

    for o in meshes:
        me = o.data
        if me.name in unique_mesh_data:
            instanced_objects += 1
        else:
            unique_mesh_data.add(me.name)

        total_verts += len(me.vertices)
        total_faces += len(me.polygons)
        total_tris += sum(max(1, len(p.vertices) - 2) for p in me.polygons)
        mat_slots = max(1, len(o.material_slots))
        used_mats = len({p.material_index for p in me.polygons}) if len(me.polygons) else 0
        draw_calls += max(1, used_mats or mat_slots)

        has_uv = len(me.uv_layers) > 0
        if has_uv:
            uv_present += 1
        else:
            missing_uv_objects.append(o.name)

        for corner in o.bound_box:
            w = o.matrix_world @ Vector(corner)
            for k in range(3):
                mins[k] = min(mins[k], w[k])
                maxs[k] = max(maxs[k], w[k])

        for v in me.vertices:
            if not (math.isfinite(v.co.x) and math.isfinite(v.co.y) and math.isfinite(v.co.z)):
                total_nan_verts += 1

        bm = bmesh.new()
        bm.from_mesh(me)
        nm = sum(1 for e in bm.edges if not e.is_manifold)
        za = sum(1 for f in bm.faces if f.calc_area() < 1e-8)
        lv = sum(1 for v in bm.verts if len(v.link_edges) == 0)
        # Duplicate face check by rounded centroid + sorted vertex indices
        seen = set()
        dup = 0
        for f in bm.faces:
            key = tuple(sorted((round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4)) for v in f.verts))
            if key in seen:
                dup += 1
            else:
                seen.add(key)
        bm.free()

        total_nm += nm
        total_zero_area += za
        total_dup_faces += dup
        total_loose_verts += lv
        if nm > 0:
            worst_nm.append((nm, o.name))

    worst_nm.sort(reverse=True)
    dims = [round(maxs[k] - mins[k], 3) for k in range(3)] if meshes else [0, 0, 0]

    # Texture & colorspace audit
    tex_report = []
    broken_links = []
    colorspace_warnings = []
    for img in bpy.data.images:
        if img.name in ('Render Result', 'Viewer Node'):
            continue
        ok = img.packed_file is not None or os.path.exists(bpy.path.abspath(img.filepath))
        if not ok:
            broken_links.append(img.name)
        cs = img.colorspace_settings.name if hasattr(img, 'colorspace_settings') else 'unknown'
        usage = None
        for m in bpy.data.materials:
            u = is_color_socket_link(m, img)
            if u:
                usage = u
                break
        if usage == 'non_color' and 'sRGB' in cs:
            colorspace_warnings.append(f'{img.name}: used as {usage} but colorspace={cs}')
        tex_report.append({
            'name': img.name,
            'size': [int(img.size[0]), int(img.size[1])],
            'packed': img.packed_file is not None,
            'colorspace': cs,
            'usage': usage,
        })

    hard_failures = []
    warnings = []
    if total_nan_verts > 0:
        hard_failures.append(f'NaN vertices detected: {total_nan_verts}')
    if broken_links:
        hard_failures.append(f'Broken external image links: {broken_links}')
    if total_zero_area > 0:
        msg = f'Zero-area faces: {total_zero_area}'
        (hard_failures if args.strict else warnings).append(msg)
    if args.require_full_uv and missing_uv_objects:
        hard_failures.append(f'Missing UVs on {len(missing_uv_objects)} meshes: {missing_uv_objects[:10]}')
    elif missing_uv_objects:
        warnings.append(f'Missing UVs on {len(missing_uv_objects)}/{len(meshes)} meshes')
    if total_dup_faces > 0:
        warnings.append(f'Duplicate co-located faces: {total_dup_faces}')
    if total_loose_verts > 0:
        warnings.append(f'Loose vertices: {total_loose_verts}')
    if draw_calls > args.max_draw_calls:
        warnings.append(f'Estimated draw calls {draw_calls} > budget {args.max_draw_calls}')
    if colorspace_warnings:
        warnings.extend(colorspace_warnings)
    if args.expected_dims:
        for axis, (got, exp) in enumerate(zip(dims, args.expected_dims)):
            if exp > 0 and abs(got - exp) / exp > 0.25:
                warnings.append(f'Axis {axis} dim {got}m deviates >25% from expected {exp}m')

    report = {
        'file': path,
        'size_bytes': os.path.getsize(path),
        'size_mb': round(os.path.getsize(path) / (1024 * 1024), 3),
        'objects': len(meshes),
        'unique_meshes': len(unique_mesh_data),
        'instanced_objects': instanced_objects,
        'verts': total_verts,
        'faces': total_faces,
        'tris': total_tris,
        'materials': len(bpy.data.materials),
        'est_draw_calls': draw_calls,
        'uv_coverage': f'{uv_present}/{len(meshes)}',
        'uv_coverage_pct': round((uv_present / len(meshes)) * 100, 1) if meshes else 0.0,
        'missing_uv_objects': missing_uv_objects[:30],
        'non_manifold_edges': total_nm,
        'top_non_manifold': [{'object': n, 'edges': c} for c, n in worst_nm[:10]],
        'zero_area_faces': total_zero_area,
        'duplicate_faces': total_dup_faces,
        'loose_verts': total_loose_verts,
        'nan_verts': total_nan_verts,
        'bbox_min': [round(x, 3) for x in mins] if meshes else [0, 0, 0],
        'bbox_max': [round(x, 3) for x in maxs] if meshes else [0, 0, 0],
        'dims_m': dims,
        'textures': tex_report,
        'broken_links': broken_links,
        'hard_failures': hard_failures,
        'warnings': warnings,
        'passed': len(hard_failures) == 0,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)

    status = 'PASS' if report['passed'] else 'FAIL'
    print(f'[qa] {status} {os.path.basename(path)} | objs={len(meshes)} (inst={instanced_objects}) | '
          f'verts={total_verts} tris={total_tris} | dc~{draw_calls} | uv={uv_present}/{len(meshes)} | '
          f'nm={total_nm} zero={total_zero_area} dup={total_dup_faces} | dims={dims}m', flush=True)
    if hard_failures:
        for hf in hard_failures:
            print(f'[qa]   HARD FAIL: {hf}', file=sys.stderr)
    if warnings:
        for w in warnings:
            print(f'[qa]   WARN: {w}', flush=True)
    sys.exit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
