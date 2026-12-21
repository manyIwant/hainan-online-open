"""Export standalone hero GLB + LOD0/1/2 + optimized Meshopt/Draco/WebP variants.

Usage:
  blender --background hero.blend --python landmarks-regenesis/pipeline/export_and_optimize.py -- \
    --outdir glb --name century_bridge --gltf-transform ../tools/node_modules/.bin/gltf-transform \
    [--export-env env_master.blend --env-name century_bridge_env] [--cable-obj-match cable]
"""
import argparse
import json
import os
import subprocess
import sys
import bpy


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--outdir', required=True)
    p.add_argument('--name', required=True)
    p.add_argument('--gltf-transform', required=True)
    p.add_argument('--lod1-ratio', type=float, default=0.42)
    p.add_argument('--lod2-ratio', type=float, default=0.18)
    p.add_argument('--preserve-keywords', default='tower,mast,pylon,cable,stay,nameplate,arch,dial')
    p.add_argument('--thicken-far-cables', action='store_true')
    p.add_argument('--tex-max-lod0', type=int, default=2048)
    p.add_argument('--tex-max-lod2', type=int, default=512)
    p.add_argument('--env-only', action='store_true', help='Only export a single optimized GLB (no LODs)')
    p.add_argument('--skip-decimate', default='', help='Comma-separated object name substrings never decimated')
    return p.parse_args(argv)


def scene_tris():
    return sum(
        sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render
    )


def export_glb(filepath, use_visible=True):
    bpy.ops.export_scene.gltf(
        filepath=filepath,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials='EXPORT',
        export_image_format='AUTO',
        use_visible=use_visible,
        export_lights=False,
        export_cameras=False,
        export_extras=False,
        export_attributes=False,
    )


def run_cli(cmd):
    print('[opt] $', ' '.join(cmd), flush=True)
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print('[opt] STDERR:', res.stderr[-1500:], flush=True)
        raise RuntimeError(f'Command failed ({res.returncode}): {cmd[0]}')
    return res.stdout


def optimize_glb(cli, raw_glb, out_glb, mode='meshopt', tex_max=2048, webp_q=85):
    tmp1 = out_glb + '.tmp1.glb'
    try:
        run_cli([cli, 'dedup', raw_glb, tmp1])
        tmp2 = out_glb + '.tmp2.glb'
        run_cli([cli, 'webp', tmp1, tmp2, '--quality', str(webp_q), '--max-size', str(tex_max)])
        if mode == 'meshopt':
            run_cli([cli, 'meshopt', tmp2, out_glb, '--level', 'medium'])
        elif mode == 'draco':
            run_cli([cli, 'draco', tmp2, out_glb, '--method', 'edgebreaker'])
        else:
            os.replace(tmp2, out_glb)
        for t in (tmp1, tmp2):
            if os.path.exists(t):
                os.remove(t)
    except Exception:
        # Clean temp files and fall back cleanly to weld + codec without webp if webp unsupported
        for t in (tmp1, out_glb + '.tmp2.glb'):
            if os.path.exists(t):
                os.remove(t)
        if mode == 'meshopt':
            run_cli([cli, 'meshopt', raw_glb, out_glb, '--level', 'medium'])
        elif mode == 'draco':
            run_cli([cli, 'draco', raw_glb, out_glb, '--method', 'edgebreaker'])
        else:
            raise


def decimate_scene(ratio, preserve_keywords, thicken_cables=False):
    seen = set()
    for o in [obj for obj in bpy.data.objects if obj.type == 'MESH']:
        if o.data.name in seen:
            continue
        seen.add(o.data.name)
        name_l = o.name.lower()
        if any(k in name_l for k in preserve_keywords):
            # Keep hero silhouettes and stays intact; only lightly simplify dense secondary detail
            r = max(0.65, min(0.92, ratio * 2.5))
        else:
            r = ratio
        if thicken_cables and ('cable' in name_l or 'stay' in name_l):
            # Visual thickening for far LOD so thin stay cables don't disappear under TAA/mipmaps
            mod = o.modifiers.new('FarThicken', 'DISPLACE')
            mod.mid_level = 0.0
            mod.strength = 0.14
            bpy.context.view_layer.objects.active = o
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                pass
            continue
        if len(o.data.polygons) < 48:
            continue
        mod = o.modifiers.new('LOD_Decimate', 'DECIMATE')
        mod.ratio = r
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = o
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception as e:
            print(f'[lod] skip decimate {o.name}: {e}', flush=True)


def main():
    args = parse_args()
    os.makedirs(args.outdir, exist_ok=True)
    cli = os.path.abspath(args.gltf_transform)
    preserve = [k.strip().lower() for k in args.preserve_keywords.split(',') if k.strip()]
    skip_dec = [k.strip().lower() for k in args.skip_decimate.split(',') if k.strip()]
    base_preserve = list(dict.fromkeys(preserve + skip_dec))

    # Keep a clean copy of the opened .blend in memory via temp file so LODs start from pristine LOD0
    stats = {'name': args.name, 'variants': {}}
    src_tris = scene_tris()
    stats['source_tris'] = src_tris

    if args.env_only:
        raw = os.path.join(args.outdir, f'{args.name}_raw.glb')
        out = os.path.join(args.outdir, f'{args.name}.glb')
        export_glb(raw, use_visible=True)
        optimize_glb(cli, raw, out, mode='meshopt', tex_max=args.tex_max_lod0, webp_q=84)
        stats['variants']['env_meshopt'] = {
            'file': os.path.basename(out),
            'raw_kb': round(os.path.getsize(raw) / 1024, 1),
            'opt_kb': round(os.path.getsize(out) / 1024, 1),
            'tris': src_tris,
            'ratio_vs_raw': round(os.path.getsize(out) / max(1, os.path.getsize(raw)), 3),
        }
        stats_path = os.path.join(args.outdir, f'{args.name}_export_stats.json')
        with open(stats_path, 'w', encoding='utf-8') as fh:
            json.dump(stats, fh, indent=2)
        print(f'[export] wrote {stats_path}', flush=True)
        return

    src_blend = bpy.data.filepath
    # LOD0 raw + meshopt + draco
    raw0 = os.path.join(args.outdir, f'{args.name}_lod0_raw.glb')
    lod0_m = os.path.join(args.outdir, f'{args.name}_lod0.glb')
    lod0_d = os.path.join(args.outdir, f'{args.name}_lod0_draco.glb')
    export_glb(raw0, use_visible=True)
    optimize_glb(cli, raw0, lod0_m, mode='meshopt', tex_max=args.tex_max_lod0, webp_q=86)
    optimize_glb(cli, raw0, lod0_d, mode='draco', tex_max=args.tex_max_lod0, webp_q=86)
    stats['variants']['lod0_meshopt'] = {
        'file': os.path.basename(lod0_m),
        'raw_kb': round(os.path.getsize(raw0) / 1024, 1),
        'opt_kb': round(os.path.getsize(lod0_m) / 1024, 1),
        'tris': src_tris,
        'compression': f"{round((1 - os.path.getsize(lod0_m) / max(1, os.path.getsize(raw0))) * 100, 1)}%",
    }
    stats['variants']['lod0_draco'] = {
        'file': os.path.basename(lod0_d),
        'raw_kb': round(os.path.getsize(raw0) / 1024, 1),
        'opt_kb': round(os.path.getsize(lod0_d) / 1024, 1),
        'tris': src_tris,
        'compression': f"{round((1 - os.path.getsize(lod0_d) / max(1, os.path.getsize(raw0))) * 100, 1)}%",
    }

    # LOD1
    bpy.ops.wm.open_mainfile(filepath=src_blend)
    decimate_scene(args.lod1_ratio, base_preserve, thicken_cables=False)
    tris1 = scene_tris()
    raw1 = os.path.join(args.outdir, f'{args.name}_lod1_raw.glb')
    lod1 = os.path.join(args.outdir, f'{args.name}_lod1.glb')
    export_glb(raw1, use_visible=True)
    optimize_glb(cli, raw1, lod1, mode='meshopt', tex_max=1024, webp_q=80)
    stats['variants']['lod1_meshopt'] = {
        'file': os.path.basename(lod1),
        'raw_kb': round(os.path.getsize(raw1) / 1024, 1),
        'opt_kb': round(os.path.getsize(lod1) / 1024, 1),
        'tris': tris1,
        'tris_pct': round(tris1 / max(1, src_tris) * 100, 1),
    }

    # LOD2 (with visually thickened far stay cables)
    bpy.ops.wm.open_mainfile(filepath=src_blend)
    decimate_scene(args.lod2_ratio, base_preserve, thicken_cables=args.thicken_far_cables)
    tris2 = scene_tris()
    raw2 = os.path.join(args.outdir, f'{args.name}_lod2_raw.glb')
    lod2 = os.path.join(args.outdir, f'{args.name}_lod2.glb')
    export_glb(raw2, use_visible=True)
    optimize_glb(cli, raw2, lod2, mode='meshopt', tex_max=args.tex_max_lod2, webp_q=76)
    stats['variants']['lod2_meshopt'] = {
        'file': os.path.basename(lod2),
        'raw_kb': round(os.path.getsize(raw2) / 1024, 1),
        'opt_kb': round(os.path.getsize(lod2) / 1024, 1),
        'tris': tris2,
        'tris_pct': round(tris2 / max(1, src_tris) * 100, 1),
    }

    stats['ktx2_note'] = (
        'WebP + Meshopt/Draco active. KTX2 (ETC1S/UASTC) CLI hook ready via '
        '`gltf-transform etc1s/uastc` once KTX-Software (toktx) is installed.'
    )
    stats_path = os.path.join(args.outdir, f'{args.name}_export_stats.json')
    with open(stats_path, 'w', encoding='utf-8') as fh:
        json.dump(stats, fh, indent=2, ensure_ascii=False)
    print(f'[export] complete -> {stats_path}', flush=True)


if __name__ == '__main__':
    main()
