async (patched) => {
  const {default: T} = await import('/__own/three-host.mjs')
  const renderer = new T.WebGPURenderer({antialias: false})
  await renderer.init()
  const {device} = renderer.backend
  if (!device) throw Error('WebGPU required')
  const scene = new T.Scene()
  const camera = new T.PerspectiveCamera(60, 1, .1, 100)
  camera.position.z = 2
  const result = []
  try {
    for (const kind of ['material', 'geometry']) {
      const geometry = new T.BufferGeometry()
      const triangle = new Float32Array([-1,-1,0, 1,-1,0, 0,1,0])
      geometry.setAttribute('position', new T.BufferAttribute(triangle, 3))
      const mesh = new T.Mesh(geometry, new T.MeshBasicMaterial())
      scene.add(mesh)
      let retired = -1
      mesh.onAfterRender = () => {
        // After encoding the draw but before queue.submit.
        mesh[kind].dispose()
        retired = renderer.backend.hnRetired?.length ?? -1
      }
      device.pushErrorScope('validation')
      renderer.render(scene, camera)
      const error = await device.popErrorScope()
      result.push({kind, error: error?.message ?? null, retired, left: renderer.backend.hnFreeList?.length})
      scene.remove(mesh)
      geometry.dispose()
      mesh.material.dispose()
    }
    await device.queue.onSubmittedWorkDone()
  } finally {
    renderer.dispose()
  }
  if (!patched) return result

  await Promise.all([import('/iv/human/index.mjs'), import('/iv/motor/index.mjs')])
  const actor = () => {
    const group = new T.Group(), body = new T.Group()
    group.add(body)
    return {model: {group, body}, group, spec: {kind:'scooter'}}
  }
  const ex = {scooter: actor(), miniEV: actor()}
  const until = async ready => {
    const deadline = performance.now() + 5000
    while (!ready()) {
      if (performance.now() > deadline) throw Error('Rig warmup timed out')
      await new Promise(resolve => setTimeout(resolve, 10))
    }
  }
  await until(() => __ivHuman.state.status === 'ready' &&
    performance.getEntriesByType('resource').filter(e => e.name.endsWith('.glb')).length === 3)
  if (__ivHuman.state.triangles !== 50978 || __ivHuman.state.joints !== 54) throw Error('Unexpected hero')
  await until(() => {
    __ivMotor.frame(ex, {assets:true, actors:{}}, () => {})
    return __ivMotor.bike?.id === 'm01_ebike' && __ivMotor.car?.id === 'm05_micro'
  })
  if (__ivMotor.errors.length) throw Error(JSON.stringify(__ivMotor.errors))
  return result
}
