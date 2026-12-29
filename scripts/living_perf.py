"""Patch the reviewed Three.js backend and prepare the first three actor rigs."""
import json
from pathlib import Path

if __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from v_streets import once

SOURCE = Path(__file__).resolve().parents[1] / 'streets/perf'
RENDERER = 'assets/three.webgpu-CrbQmvQj.js'
HUMAN = 'iv/human/index.mjs'
MOTOR = 'iv/motor/index.mjs'


def renderer(src):
    # The scoped wrapper relies on this build submitting within _renderScene.
    for required in ('this.backend.finishRender(m)', 'function We(f,e){si[0]=e,f.queue.submit(si)',
                     'this.isWebGPUBackend=!0'):
        if src.count(required) != 1:
            raise ValueError('Unexpected WebGPU backend: ' + required)
    method = '_renderScene(e,t,s=!0){'
    src = once(src, method, method + 'return hnRender(this,e,t,s)}hnRenderScene(e,t,s){')
    src = once(src, 't.get(s).buffer.destroy(),t.delete(s)',
               'hnRetireBuffer(t,t.get(s).buffer),t.delete(s)')
    src = once(src, 'destroyUniformBuffer(e){this.get(e).buffer.destroy(),this.delete(e)}',
               'destroyUniformBuffer(e){hnRetireBuffer(this,this.get(e).buffer),this.delete(e)}')
    # The bind-group layout's reference count is released first. Invalidate
    # the same object's cached texture-keyed groups with their old uniforms.
    src = once(src, 'deleteBindGroupData(e){this.bindingUtils.deleteBindGroupData(e)}',
               'deleteBindGroupData(e){this.bindingUtils.deleteBindGroupData(e),this.delete(e)}')
    return src + '\n' + (SOURCE / 'render.js').read_text()


def human(src):
    return once(src, 'globalThis.__ivHuman = {frame,state}', '''globalThis.__ivHuman = {frame,state}
// Start during boot. The usual frame path still owns attach, pose and retries.
if (enabled) load().catch(fail)''')


def motor(src):
    src = once(src, 'if (!ex) return\n    const bike', 'if (!ex) return\n    started = true\n    const bike')
    src = once(src, """  const {GLTFLoader}=await import('../../assets/GLTFLoader-6nDolQch.js')
  const url=new URL('../../native/'+spec.file,import.meta.url)
  const {scene}=await new GLTFLoader().loadAsync(url.href)""", """  const task = prepared.get(spec)
  prepared.delete(spec)
  const scene = await (task || loadScene(spec))""")
    return src + '\n' + (SOURCE / 'motor.js').read_text()


def apply(site: Path):
    files = {name: patch((site / name).read_text()) for name, patch in
             ((RENDERER, renderer), (HUMAN, human), (MOTOR, motor))}
    packs = json.loads((site / 'sw.js').read_text().splitlines()[1].split(' = ', 1)[1])
    if packs.keys() & files.keys():
        raise ValueError('Patched runtime requires fresh transport bundles')
    for name, content in files.items():
        (site / name).write_text(content)
    return set(files)
