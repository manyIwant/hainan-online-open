import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync } from 'node:fs'
const { chromium } = await import(process.env.PLAYWRIGHT || 'playwright')
const out = 'evidence'
mkdirSync(out, { recursive: true })
const browser = await chromium.launch({
  executablePath: process.env.CHROME || undefined,
  headless: true,
  args: [
    '--ignore-gpu-blocklist',
    '--use-gl=angle',
    ...(process.platform === 'darwin' ? ['--use-angle=metal'] : []),
    '--enable-precise-memory-info',
  ],
})
try {
  const p = await browser.newPage({ viewport: { width: 1280, height: 720 } })
  const failures = []
  p.on('pageerror', (e) => {
    failures.push(e.message)
    console.error(e)
  })
  p.on('response', (r) => {
    if (!r.ok()) failures.push(r.url())
  })
  const url =
    (process.env.ORIGIN || 'http://127.0.0.1:4785') +
    '/app/independence/index.html?test'
  const run = (f) => p.evaluate(f)
  const shot = async (name) => {
    await p.screenshot({ path: out + '/' + name + '.jpg', quality: 93 })
  }
  await p.goto(url + '&manual')
  await p.waitForFunction(() => window.lab)
  const report = await run(() => {
    const gl = lab.renderer.renderer.getContext()
    return {
      device: gl.getParameter(
        gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL,
      ),
      size: [gl.drawingBufferWidth, gl.drawingBufferHeight],
      backend: lab.renderer.backend,
      ao: lab.renderer.metrics.aoEnabled,
      orders: [],
      vehicles: [],
      load: [],
    }
  })
  console.log(report.device)
  await run(() => {
    lab.press('KeyF')
    lab.frame(0)
  })
  await shot('pickup')
  for (const name of ['boarding', 'leaving']) {
    const before = await run(() => {
      const { keys, tick, state } = lab
      for (let f = 0; f < 1300; f++) {
        const { gap, speed, stage } = state()
        if (['boarding', 'leaving'].includes(stage)) break
        keys.clear()
        keys.add(gap < 1.55 + speed ** 2 / 22 ? 'Space' : 'KeyW')
        tick(1 / 60)
      }
      keys.clear()
      return state()
    })
    assert.equal(before.stage, name)
    await run(() => {
      if (lab.state().view === 0) lab.press('KeyC')
      lab.press('KeyC')
      for (let j = 0; j < 108; j++) lab.tick(1 / 60)
      lab.frame(0)
    })
    await shot(name)
    await run(() => {
      lab.press('KeyC')
      lab.press('KeyC')
      lab.press('KeyC')
      for (let j = 0; j < 380; j++) lab.tick(1 / 60)
      lab.frame(0)
    })
    const after = await run(() => lab.state())
    assert.equal(after.stage, name === 'boarding' ? 'ride' : 'paid')
    assert.equal(after.money, name === 'boarding' ? 0 : 12)
    report.orders.push({ before, after })
    await shot(after.stage)
  }
  await run(() => {
    lab.press('KeyN')
    lab.frame(0)
  })
  await shot('elder')
  await run(() => {
    lab.press('KeyN')
    lab.press('KeyN')
    lab.frame(0)
  })
  const list = await run(() =>
    Object.keys(lab.library).filter((k) => k.startsWith('fleet_')),
  )
  assert.equal(list.length, 13)
  for (const id of list) {
    await p.evaluate(async (id) => {
      const { choose, press, frame } = lab
      await choose(id)
      press('KeyC')
      press('KeyL')
      frame(1 / 60)
    }, id)
    if (
      [
        'fleet_cycle',
        'fleet_scooter',
        'fleet_liangpeng',
        'fleet_shuttle',
      ].includes(id)
    )
      await shot(id)
    const doors = await run(() => {
      const { car, tick, press, frame } = lab
      press('KeyE')
      for (let i = 0; i < (car.key === 'shuttle' ? 78 : 46); i++) tick(1 / 60)
      frame(0)
      return [
        car.door,
        car.parts.DoorL?.rotation.y,
        car.parts.ShuttleDoor0?.position.z,
      ]
    })
    assert(doors[0] > 0.9)
    if (id === 'fleet_family' || id === 'fleet_taxi') assert(doors[1] < -0.7)
    if (id === 'fleet_shuttle') assert(doors[2] < -3.7)
    if (id === 'fleet_family') await shot('door')
    const result = await run(() => {
      const { car, people, keys, tick, frame, state, press } = lab
      const steps = (n) => {
        for (let i = 0; i < n; i++) tick(1 / 60)
      }
      steps(120)
      if (!state().onFoot) throw Error('exit')
      keys.add('KeyW')
      steps(9)
      keys.add('KeyA')
      keys.add('ShiftLeft')
      steps(8)
      keys.clear()
      press('KeyE')
      steps(172)
      if (state().onFoot || !car.activeVehicleId) throw Error('enter')
      keys.add('KeyW')
      keys.add('KeyA')
      steps(52)
      keys.clear()
      frame(0)
      return {
        key: car.key,
        distance: car.distance,
        turn: car.parts.Wheel0.rotation.y,
        spin: car.parts.Wheel0.rotation.x,
        lights: car.beam.intensity,
        ankle: people[0].b.FootR.matrixWorld.elements.every(Number.isFinite),
        shapes: car.body.numColliders(),
      }
    })
    console.log(id, result.distance)
    assert(
      result.distance > 0.5 &&
        result.turn > 0 &&
        result.spin < 0 &&
        result.lights > 0 &&
        result.ankle,
    )
    report.vehicles.push(result)
  }
  report.barrier = await run(async () => {
    await lab.choose('fleet_haifu')
    const { car, assets, street, tick, keys, state } = lab
    const p = street(5, 1.3)
    assets.addInstance({
      id: 'barrier',
      assetId: 'fleet_scooter',
      tileId: 'test',
      ...p,
      yaw: car.heading,
      scale: 1,
      radius: 2,
    })
    keys.add('KeyW')
    for (let n = 0; n < 180; n++) tick(1 / 60)
    keys.clear()
    assets.instances.delete('barrier')
    return state().distance
  })
  assert(report.barrier > 2 && report.barrier < 5)
  await run(async () => {
    await lab.choose('fleet_haifu')
    lab.press('KeyE')
    for (let i = 0; i < 110; i++) lab.tick(1 / 60)
    lab.keys.add('ShiftLeft')
    lab.keys.add('KeyW')
    for (let i = 0; i < 44; i++) lab.tick(1 / 60)
    lab.press('KeyC')
    lab.frame(0)
    lab.keys.clear()
  })
  await shot('run')
  await run(async () => {
    await lab.choose('fleet_haifu')
    await lab.tiles.loadAllTiles()
    lab.frame(0)
    for (const [id, v] of lab.assets.instances)
      if (v.assetId.startsWith('fleet_')) lab.assets.instances.delete(id)
  })
  report.physics = await run(() => {
    const { car } = lab
    const ms = []
    for (let i = 0; i < 15; i++) {
      const t = performance.now()
      for (let n = 0; n < 120; n++) car.step({ drive: 0, turn: 0, stop: true })
      ms.push((performance.now() - t) / 120)
    }
    return {
      idlePlayerMedianMs: ms.sort((a, b) => a - b)[7],
      nearbyProxies: car.obstacles.size,
    }
  })
  const cdp = await p.context().newCDPSession(p)
  for (const count of [10, 50, 100]) {
    await cdp.send('HeapProfiler.collectGarbage')
    const row = await p.evaluate(async (count) => {
      const { renderer: r, assets, street, ground, car, library } = lab
      const ids = Object.keys(library).filter(
        (id) =>
          library[id].traffic && id !== 'fleet_bus' && id !== 'fleet_shuttle',
      )
      for (let i = 0; i < count - 1; i++) {
        const pt = car.groundAt(
          street(8 + Math.floor(i / 6) * 7, [3, 0, -3, -10, -13, -16][i % 6]),
        )
        const id = 'stress' + i
        assets.addInstance({
          id,
          tileId: 'stress',
          assetId: ids[i % ids.length],
          ...pt,
          yaw: car.heading,
          scale: 1,
          radius: 3,
          contactRadius: 1,
        })
      }
      // Advance the rows along both carriageways. The player stays at the camera origin.
      const fleet = [...assets.instances.values()].filter(
        (v) => v.tileId === 'stress',
      )
      const times = [],
        stepCosts = []
      let prev
      for (let i = 0; i <= 140; i++) {
        const t = await new Promise(requestAnimationFrame)
        if (i > 40) times.push(t - prev)
        prev = t
        for (const [n, vehicle] of fleet.entries()) {
          const dir = n % 6 < 3 ? 1 : -1
          vehicle.x += dir * 0.027
          vehicle.z -= dir * 0.00524
          vehicle.yaw = car.heading + (dir < 0 ? Math.PI : 0)
        }
        const t0 = performance.now()
        lab.tick(1 / 60)
        if (i > 40) stepCosts.push(performance.now() - t0)
        r.camera.position.copy(street(-21, -4)).setY(22)
        r.camera.lookAt(street(38, -4).setY(4))
        assets.update(0, r.camera, ground)
        r.render()
      }
      const visible = [...assets.templates]
        .filter(([id]) => id.startsWith('fleet_'))
        .reduce(
          (sum, [, tpl]) =>
            sum + tpl.lods.reduce((a, l) => a + l.buckets[0].instMesh.count, 0),
          1,
        )
      const m = r.metrics
      return {
        count,
        visible,
        meanUpdateMs: stepCosts.reduce((a, b) => a + b) / stepCosts.length,
        fps: (1000 * times.length) / times.reduce((a, b) => a + b),
        p95ms: times.sort((a, b) => a - b)[94],
        heapMiB: performance.memory.usedJSHeapSize / 1048576,
        estimatedVRAM: m.estimatedVramMb,
        calls: m.drawCalls,
        triangles: m.triangles,
        geometries: m.geometries,
        tiles: lab.tiles.loadedTiles.size,
      }
    }, count)
    console.log(row)
    assert.equal(row.visible, count)
    report.load.push(row)
    if (count === 100) await shot('traffic')
  }
  await p.goto(url)
  await p.waitForFunction(() => window.lab)
  await p.keyboard.press('f')
  await p.keyboard.down('w')
  await p.waitForFunction(() => lab.state().distance > 1)
  await p.keyboard.up('w')
  report.live = await run(() => lab.state())
  assert.equal(report.live.stage, 'pickup')
  assert.equal(report.live.money, 12)
  assert.deepEqual(failures, [])
  writeFileSync(out + '/report.json', JSON.stringify(report, null, 2) + '\n')
} finally {
  await browser.close()
}
