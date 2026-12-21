"""Multi-camera Cycles Metal GPU renderer with Nishita physical sky & Haikou lighting presets.

Usage:
  blender --background scene.blend --python landmarks-regenesis/pipeline/render_multicam.py -- \
    --cameras cameras.json --outdir renders/cycles [--width 1920 --height 1080 --samples 64] [--only id1,id2]
"""
import argparse
import json
import math
import os
import sys
import time
import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument('--cameras', required=True)
    p.add_argument('--outdir', required=True)
    p.add_argument('--width', type=int, default=1920)
    p.add_argument('--height', type=int, default=1080)
    p.add_argument('--samples', type=int, default=64)
    p.add_argument('--only', default='', help='Comma-separated shot IDs to render')
    p.add_argument('--cpu', action='store_true', help='Force CPU rendering')
    return p.parse_args(argv)


def setup_cycles(width, height, samples, force_cpu=False):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    use_gpu = False
    if not force_cpu:
        try:
            prefs = bpy.context.preferences.addons['cycles'].preferences
            prefs.compute_device_type = 'METAL'
            prefs.get_devices()
            for d in prefs.devices:
                if d.type == 'METAL':
                    d.use = True
                    use_gpu = True
                else:
                    d.use = False
        except Exception as e:
            print(f'[render] Metal probe fallback to CPU: {e}', flush=True)
    sc.cycles.device = 'GPU' if use_gpu else 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.015
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 4
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.transmission_bounces = 6
    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'

    sc.view_settings.view_transform = 'AgX'
    for look_name in ('AgX - Punchy', 'AgX - High Contrast', 'AgX - Medium High Contrast'):
        try:
            sc.view_settings.look = look_name
            break
        except TypeError:
            continue
    print(f'[render] Cycles device={sc.cycles.device} {width}x{height} samples={samples} look={sc.view_settings.look}', flush=True)


def set_lighting(preset_name, custom=None):
    """Configure Nishita physical sky + optional crisp Haikou coastal sun."""
    presets = {
        'morning': dict(sun_elev=32.0, sun_az=118.0, sun_intensity=0.85, air=1.15, dust=1.35, ozone=1.35, bg_strength=0.65, exposure=-2.2),
        'midday': dict(sun_elev=54.0, sun_az=155.0, sun_intensity=0.95, air=1.05, dust=1.15, ozone=1.25, bg_strength=0.60, exposure=-2.35),
        'golden': dict(sun_elev=11.5, sun_az=256.0, sun_intensity=1.05, air=1.35, dust=2.10, ozone=1.80, bg_strength=0.72, exposure=-1.75),
        'bluehour': dict(sun_elev=3.0, sun_az=268.0, sun_intensity=0.6, air=1.4, dust=1.8, ozone=3.0, bg_strength=0.85, exposure=-1.1),
    }
    cfg = dict(presets.get(preset_name, presets['morning']))
    if custom:
        cfg.update(custom)

    sc = bpy.context.scene
    w = sc.world
    if w is None:
        w = bpy.data.worlds.new('World')
        sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    N.clear()

    out = N.new('ShaderNodeOutputWorld')
    bg = N.new('ShaderNodeBackground')
    sky = N.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'NISHITA'
    except Exception:
        pass
    sky.sun_disc = True
    sky.sun_size = math.radians(0.65)
    sky.sun_intensity = cfg['sun_intensity']
    sky.sun_elevation = math.radians(cfg['sun_elev'])
    # Blender Nishita: sun_rotation=0 points south (-Y); map compass az (0=N, 90=E, 180=S, 270=W)
    az_rad = math.radians(cfg['sun_az'])
    d = Vector((math.sin(az_rad) * math.cos(math.radians(cfg['sun_elev'])),
                math.cos(az_rad) * math.cos(math.radians(cfg['sun_elev'])),
                math.sin(math.radians(cfg['sun_elev']))))
    sky.sun_rotation = math.atan2(d.y, d.x) - math.pi / 2.0
    for attr, key in [('air_density', 'air'), ('dust_density', 'dust'), ('aerosol_density', 'dust'), ('ozone_density', 'ozone')]:
        if hasattr(sky, attr):
            try:
                setattr(sky, attr, cfg[key])
            except Exception:
                pass
    bg.inputs['Strength'].default_value = cfg['bg_strength']
    L.new(sky.outputs['Color'], bg.inputs['Color'])
    L.new(bg.outputs['Background'], out.inputs['Surface'])

    # Hide duplicate sun lamps so Nishita sun_disc is the single physically consistent sun
    for o in list(bpy.data.objects):
        if o.type == 'LIGHT' and o.data.type == 'SUN':
            o.hide_render = True

    sc.view_settings.exposure = cfg['exposure']


def ensure_camera(name, loc, target, lens=28.0, clip_start=0.1, clip_end=15000.0):
    cam_obj = bpy.data.objects.get(name)
    if cam_obj is None or cam_obj.type != 'CAMERA':
        cam_data = bpy.data.cameras.new(name)
        cam_obj = bpy.data.objects.new(name, cam_data)
        bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.data.lens = lens
    cam_obj.data.sensor_width = 36.0
    cam_obj.data.sensor_fit = 'HORIZONTAL'
    cam_obj.data.clip_start = clip_start
    cam_obj.data.clip_end = clip_end
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam_obj
    return cam_obj


def main():
    args = parse_args()
    with open(args.cameras, 'r', encoding='utf-8') as fh:
        spec = json.load(fh)
    shots = spec['shots']
    only = {s.strip() for s in args.only.split(',') if s.strip()} if args.only else None

    os.makedirs(args.outdir, exist_ok=True)
    setup_cycles(args.width, args.height, args.samples, force_cpu=args.cpu)

    manifest = []
    for s in shots:
        sid = s['id']
        if only and sid not in only:
            continue
        t0 = time.time()
        set_lighting(s.get('lighting', 'morning'), s.get('lighting_override'))
        ensure_camera('RegenesisCam', s['eye'], s['target'], lens=float(s.get('lens', 28.0)))
        out_path = os.path.join(args.outdir, f"{sid}.png")
        bpy.context.scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        dt = round(time.time() - t0, 1)
        manifest.append({
            'id': sid,
            'label': s.get('label', sid),
            'file': f'{sid}.png',
            'eye': s['eye'],
            'target': s['target'],
            'lens': s.get('lens', 28.0),
            'lighting': s.get('lighting', 'morning'),
            'render_sec': dt,
        })
        print(f'[render] {sid} -> {out_path} ({dt}s)', flush=True)

    with open(os.path.join(args.outdir, 'renders_manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    main()
