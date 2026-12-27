"""Apply MOTOR to the pinned citizen export without changing world or traffic data."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLOTS = {
    'scooter': ('m01_ebike', '轻巧的通勤电动车，适合穿行海口小巷。'),
    'ganju': ('m02_scooter', '电动踏板摩托，适合沿海边慢行。'),
    'milu-e1': ('m06_sedan', '四轮家用轿车，适合沿滨海大道出行。'),
    'mini-ev': ('m05_micro', '紧凑的微型电动车，在老街停车更轻松。'),
    'guangxi-sanmazi': ('m03_rickshaw', '有遮阳棚的海南载客三轮，转弯前请减速。'),
}


def replace(file, old, new):
    src = file.read_text()
    if src.count(old) != 1:
        raise ValueError(f'MOTOR: unexpected host in {file.name}: {old[:52]}')
    file.write_text(src.replace(old, new))


def apply(site: Path):
    dest = site / 'iv/motor'
    dest.mkdir(parents=True, exist_ok=True)
    fleet = {}
    for slot, (key, blurb) in SLOTS.items():
        folder = ROOT / '8815/motor' / key
        v = json.loads((folder / 'vehicle.json').read_text())
        if v['id'] != key or not v['license'].startswith('Original work, PROJECT MOTOR'):
            raise ValueError('Unverified MOTOR asset ' + key)
        file = 'm02_scooter_lod1.glb' if key.startswith('m02') else key[:3]+'.glb'
        src = folder / (key+'_lod1.glb')
        out = site / 'native' / file
        if out.exists() and out.read_bytes() != src.read_bytes():
            raise ValueError('Different MOTOR asset ' + file)
        if not out.exists():
            shutil.copyfile(src, out)
        fleet[slot] = dict(id=key, file=file, anchors=v['anchors'], name=v['title'],
                           make=v['brand'], blurb=blurb, license=v['license'])
    (dest / 'fleet.mjs').write_text('export default '+json.dumps(fleet, ensure_ascii=False, indent=2)+'\n')

    # Use native local starter slots, keeping online account checks unchanged.
    main = site / 'assets/main-DiIRlPxv.js'
    replace(main, 'jC=["mustang",', 'jC=[' + ''.join(json.dumps(k)+',' for k in fleet) + '"mustang",')
    replace(main, 'nu=ru.map(e=>({...e,kind:VA(e.id)}))',
            'nu=ru.map(e=>({...e,...globalThis.__ivMotor?.label(e.id),kind:VA(e.id)}))')
    replace(main, 'return+!!A.kind-+!!e.kind||i.stars-t.stars',
            'return(globalThis.__ivMotor?.order(e.id,A.id)??0)||+!!A.kind-+!!e.kind||i.stars-t.stars')
    garage = site / 'assets/gamepadPanelActions-DDfX6OQp.js'
    replace(garage, 'pictureSrc(t){return this.waterById.get(t.id)?.thumbnail??',
            'pictureSrc(t){return this.waterById.get(t.id)?.thumbnail??globalThis.__ivMotor?.picture(t.id)??')
    adapter = site / 'native/adapter.js'
    replace(adapter, '  const model = globalThis.__hoBridge?.state.explorer?.scooter?.model',
            '  if (globalThis.__ivMotor) return globalThis.__ivMotor.frame(bridge?.explorer ?? globalThis.__ivContext?.explore, api, wetPaint)\n'
            '  const model = globalThis.__hoBridge?.state.explorer?.scooter?.model')
    actors = site / 'native/actors.js'
    replace(actors, "if(on&&state.car==='waiting')mount(ex,'car')",
            "if(on&&!globalThis.__ivMotor&&state.car==='waiting')mount(ex,'car')")
    # Connect render poses only on local models assigned a MOTOR rig.
    view = site / 'assets/NameTag-DDSvvhw-.js'
    replace(view, 't.setSteer(o.steer),t.setLights(o.lights,o.blinkOn)',
            't.setSteer(o.steer),t.setLights(o.lights,o.blinkOn),t.ivPresent?.(o)')
    replace(view, 'a.setHeadlights(h.headlights),a.setStand?.(h.stand)',
            'a.setHeadlights(h.headlights),a.setStand?.(h.stand),a.ivPresent?.(h)')
    # The optional flattened driving mesh batches all descendants irrespective
    # of their render layers. Our prebuilt LOD1 already includes the cabin.
    replace(site / 'assets/GMDebugOverlay-ni4c78E4.js',
            'const t=i.car.group.visible?i.car:void 0',
            'const t=i.car.group.visible&&!i.car.model.ivPresent?i.car:void 0')
    replace(view, 'name:this.spec.name,hasRoof:this.spec.hasRoof',
            'name:this.model?.ivName??this.spec.name,hasRoof:this.spec.hasRoof')
