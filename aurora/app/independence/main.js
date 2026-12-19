import * as T from 'three'
import { mountCityLandmarks } from '../../engine/world/cityLandmarks.js'
import { AuroraRenderer } from '../../engine/core/renderer.js'
import { AuroraAtmosphere } from '../../engine/core/atmosphere.js'
import { AuroraOcean } from '../../engine/core/ocean.js'
import { AuroraWeather } from '../../engine/core/weather.js'
import { AuroraCollisionWorld } from '../../engine/world/collisionWorld.js'
import { TileStreamManager } from '../../engine/world/tileStreamManager.js'
import { INPCSystem } from '../../engine/interfaces/contracts.js'
import { DistrictAssets } from './district.js'
import { catalog, load } from './library.js'
import { Actor } from './pose.js'
import { Driver, initPhysics, yaw, street } from './drive.js'

const $ = (s) => document.querySelector(s),
  params = new URLSearchParams(location.search)
const cityPreview = params.get('world') === 'city'
if (cityPreview) {
  const credit=document.createElement('div');
  credit.style.cssText='position:fixed;bottom:4px;right:8px;z-index:10000;background:rgba(15,23,31,.82);color:white;padding:4px 7px;font:10px/1.3 sans-serif;max-width:75vw;pointer-events:auto';
  credit.innerHTML='<a style="color:inherit" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors (ODbL)</a> · <a style="color:inherit" href="https://doi.org/10.6084/m9.figshare.28904453.v4" target="_blank" rel="noopener">3D-GloBFP, CC BY 4.0</a> · produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.';
  document.body.append(credit);
}

const v = (a) => new T.Vector3(...a),
  up = v([0, 1, 0])
const smooth = (t) => T.MathUtils.smoothstep(t, 0, 1)
const renderer = new AuroraRenderer($('main'))
await Promise.all([
  initPhysics(),
  renderer.init({
    preferredBackend: 'webgl',
    enableAO: params.get('ao') !== '0',
  }),
])
const { scene, camera } = renderer
const atmosphere = new AuroraAtmosphere(scene, renderer.renderer,{authorizedEnvironment:cityPreview})
atmosphere.onChange(() => renderer.syncAtmosphere(atmosphere))
const weather = new AuroraWeather(scene, atmosphere),
  ocean = new AuroraOcean(scene, atmosphere)
const ground = new AuroraCollisionWorld(),
  library = await catalog(cityPreview)
const assets = new DistrictAssets(renderer, atmosphere, weather)
assets.library = library
const car = new Driver(scene, ground, library)
const tiles = new TileStreamManager(
  renderer,
  weather,
  ground,
  assets,
  car,
  new INPCSystem(),
)
// Long road ribbons interpolate between remote vertices. Their actual surface can
// deviate from the terrain grid. Query the streamed road, not a constant lift.
const down = new T.Raycaster(new T.Vector3(), new T.Vector3(0, -1, 0), 0, cityPreview ? 700 : 50)
const roads = new Set(
  ['asphaltMain', 'asphaltMinor', 'sidewalk', 'brickRoad'].map(
    (key) => tiles.mats[key],
  ),
)
const groundAt = (p) => {
  down.ray.origin.set(p.x, cityPreview ? 350 : 30, p.z)
  const hits = []
  for (const { group, bounds: b } of tiles.loadedTiles.values()) {
    if (
      p.x < b.minX - 16 ||
      p.x > b.maxX + 16 ||
      p.z < b.minZ - 16 ||
      p.z > b.maxZ + 16
    )
      continue
    for (const mesh of group.children)
      if (roads.has(mesh.material)) mesh.raycast(down, hits)
  }
  return p.setY(
    0.006 +
      Math.max(ground.sampleGroundY(p.x, p.z), ...hits.map((h) => h.point.y)),
  )
}
car.groundAt = groundAt
const [world, ...people] = await Promise.all([
  tiles.initWorld(cityPreview ? '/assets/scenes/haikou-city/world.aurora.json' : '/assets/scenes/haikou-1km/world.aurora.json', street(0)),
  ...['chen', 'lin', 'wu'].map(
    async (id) => new Actor(await load(library['adult_' + id])),
  ),
])
if (cityPreview) { ocean.mesh.position.set(0, world.waterLevelY, 0); ocean.mesh.scale.set(15, 1, 30); }
const cityLandmarks = cityPreview ? await mountCityLandmarks(scene, world) : null
let [driver, guest, local] = people
for (const actor of people) {
  scene.add(actor.root)
  actor.shade = new T.Mesh(assets.contactMesh.geometry, assets.contactMat)
  actor.shade.scale.set(0.63, 1, 0.56)
  scene.add(actor.shade)
}
const chassisShade = new T.Mesh(assets.contactMesh.geometry, assets.contactMat)
scene.add(chassisShade)
atmosphere.applyMoodPreset('noon')
atmosphere.setTimeOfDay(15.6)
renderer.syncAtmosphere(atmosphere)
weather.syncFromAtmosphere()
if(cityPreview){
  const picker=document.createElement('select')
  picker.setAttribute('aria-label','天气环境')
  for(const [id,label] of [['auto','自动昼夜天气'],['clear','晴朗'],['cloudy','多云'],['scales','鳞状云'],['rain','降雨'],['storm','雷雨'],['fog','雾天'],['flood','积水天气'],['rainstorm','暴雨']])picker.add(new Option(label,id))
  $('aside').append(picker)
  picker.onchange=()=>{atmosphere.enableAuthorizedCycle(picker.value==='auto');if(picker.value!=='auto')atmosphere.setAuthorizedWeather(picker.value)}
  atmosphere.enableAuthorizedCycle(true)
}
for (const [id, m] of Object.entries(library))
  if (m.category === 'vehicle' && (!cityPreview || /^fleet_m\d{2}_/.test(id))) $('select').add(new Option(m.title, id))
for (const [key, d, offset] of [
  ['areca', 14, 8],
  ['shophouse', 19, 9],
  ['booth', 19, 7.55],
  ['market', 21, 7.3],
  ['bollards', 27, 7],
  ['areca', 96, 8],
  ['booth', 101, 8],
]) {
  const p = groundAt(street(d, offset))
  assets.addInstance({
    id: key + d,
    tileId: 'street-demo',
    assetId: 'street_' + key,
    ...p,
    yaw: yaw + Math.PI / 2,
    scale: 1,
    radius: 4,
  })
}
const marker = new T.Mesh(
  new T.RingGeometry(2.35, 2.54, 72),
  new T.MeshBasicMaterial({ color: 0xffb530, side: T.DoubleSide }),
)
marker.rotation.x = -Math.PI / 2
scene.add(marker)
const beacon = new T.Mesh(
  new T.OctahedronGeometry(0.37),
  new T.MeshBasicMaterial({ color: 0xffab23 }),
)
scene.add(beacon)
const keys = new Set()
let busy = false,
  view = 0,
  time = 0,
  onFoot = false,
  swap = null,
  stage = 'free',
  progress = 0
let money = Number(localStorage.getItem('hn.iv.fares')) || 0
let stops = [18, 100],
  stop = 0
const seated = (anchor) => v(anchor).add(v([0, -0.865, 0]))
const worldPoint = (p) =>
  p.clone().applyQuaternion(car.root.quaternion).add(car.root.position)
const zone = () => groundAt(street(stops[stop]))
const gap = () => car.root.position.distanceTo(zone())
const career = () =>
  (cityPreview ? ['m03_rickshaw','m07_taxi','m09_mpv','m11_bus','m12_van'] : ['haifu', 'foluo', 'liangpeng', 'jade', 'wancheng', 'trike']).includes(car.key) && !!car.passenger
function reset() {
  car.reset()
  car.enterVehicle('fleet_' + car.key)
  stage = 'free'
  stops = [18, 100]
  progress = 0
  onFoot = false
  swap = null
  stop = 0
  guest.root.visible = false
  view = 0
}
async function choose(id) {
  busy = true
  try {
    await car.select(id)
    $('select').value = id
    reset()
  } finally {
    busy = false
  }
}
await choose(cityPreview ? 'fleet_m06_sedan' : 'fleet_haifu')
$('select').onchange = async (e) => {
  e.target.blur()
  if (!busy && ['free', 'paid'].includes(stage)) await choose(e.target.value)
}
function entry() {
  const a = car.spec.anchors
  if ((cityPreview && a.Entry) || car.key === 'shuttle') return v(a.Entry)
  return v([car.spec.bounds[0][0] - 0.39, 0, a.Seat[2]])
}
function press(k) {
  if (busy) return
  if (k === 'KeyN' && !swap && !onFoot && ['free', 'paid'].includes(stage)) {
    ;[driver, guest, local] = [local, driver, guest]
    driver.root.visible = local.root.visible = true
    guest.root.visible = false
  }
  if (k === 'KeyC') view = (view + 1) % 4
  if (k === 'KeyL') car.lights = !car.lights
  if (k === 'KeyR') reset()
  if (
    k === 'KeyF' &&
    career() &&
    !onFoot &&
    !swap &&
    ['free', 'paid'].includes(stage)
  ) {
    stops =
      stage === 'paid' ? stops.map((x) => (x === 18 ? 100 : 18)) : [18, 100]
    stop = 0
    stage = 'pickup'
    guest.root.visible = true
    guest.root.position.copy(groundAt(street(stops[0], 2.8)))
    guest.root.rotation.y = yaw + 1.57
  }
  if (
    k === 'KeyE' &&
    !swap &&
    ['free', 'paid'].includes(stage) &&
    Math.abs(car.speed) < 0.18
  ) {
    if (onFoot && driver.root.position.distanceTo(worldPoint(entry())) > 2.6)
      return
    if(cityPreview){
      onFoot=!onFoot;car.door=0;
      if(onFoot){driver.root.position.copy(groundAt(worldPoint(entry())));driver.root.rotation.y=car.heading;car.exitVehicle()}
      else car.enterVehicle('fleet_'+car.key)
      return
    }
    swap = {
      t: 0,
      from: onFoot ? driver.root.position.clone() : worldPoint(entry()),
    }
  }
}
addEventListener('keydown', (e) => {
  if (e.target.tagName === 'SELECT') return
  if (!e.repeat) press(e.code)
  keys.add(e.code)
})
addEventListener('keyup', (e) => keys.delete(e.code))
addEventListener('blur', () => keys.clear())
function peopleStep(dt, drive, turn) {
  const a = car.spec.anchors,
    chair = worldPoint(seated(a.Seat))
  let amount = 1,
    walk = 0,
    handle = 0
  if (swap) {
    swap.t = Math.min(1, swap.t + dt / (car.key === 'shuttle' ? 2.6 : 1.55))
    const t = onFoot ? swap.t : 1 - swap.t
    handle = Math.sin(Math.PI * t)
    car.door = smooth(t * 4) * smooth((1 - t) * 4)
    amount = smooth((t - 0.24) / 0.54)
    const lowDoor = !!car.parts.DoorL
    const step = worldPoint(
      v(
        car.key === 'shuttle'
          ? [0.44, 0.43, -3.32]
          : lowDoor
            ? [
                car.spec.pivots.DoorL[0] - 0.19,
                a.Seat[1] - 0.83,
                a.Seat[2] + 0.15,
              ]
            : [a.Seat[0] - 0.32, Math.max(0, a.Seat[1] - 0.77), a.Seat[2]],
      ),
    )
    driver.root.position
      .copy(swap.from)
      .lerp(step, smooth((t - 0.18) / 0.43))
      .lerp(chair, smooth((t - 0.51) / 0.31))
    driver.root.rotation.y =
      car.heading + handle * (car.key === 'shuttle' ? 1.4 : -0.92)
    if (swap.t === 1) {
      swap = null
      onFoot = !onFoot
      if (onFoot) car.exitVehicle()
      else car.enterVehicle('fleet_' + car.key)
    }
  } else if (onFoot) {
    amount = 0
    walk = drive * (keys.has('ShiftLeft') ? 4.4 : 1.55)
    driver.root.rotation.y += turn * dt * 2.3
    const p = driver.root.position
      .clone()
      .addScaledVector(
        driver.root.getWorldDirection(new T.Vector3()),
        -walk * dt,
      )
    const c = ground.resolveCapsule(p, 0.26)
    const localPoint = car.root.worldToLocal(new T.Vector3(c.x, c.y, c.z))
    if (
      car.spec.collision.circlesXZ.some(
        ([x, z, r]) =>
          Math.hypot(localPoint.x - x, localPoint.z - z) < r + 0.15,
      )
    ) {
      c.x = driver.root.position.x
      c.z = driver.root.position.z
    }
    driver.root.position.copy(groundAt(v([c.x, 0, c.z])))
  } else {
    driver.root.position.copy(chair)
    driver.root.rotation.y = car.heading
  }
  driver.pose(dt, time, walk, onFoot ? turn : 0, car, amount, false, handle)
  local.root.position.copy(
    groundAt(street(22 + 4 * Math.sin(time * 0.35), 6.4)),
  )
  local.root.rotation.y = yaw + (Math.cos(time * 0.35) < 0 ? Math.PI : 0)
  local.pose(dt, time, 1.4 * Math.abs(Math.cos(time * 0.35)), 0, car)
  marker.visible = beacon.visible = ['pickup', 'ride'].includes(stage)
  marker.position.copy(zone())
  marker.position.y += 0.05
  beacon.position.copy(marker.position)
  beacon.position.y += 2.55 + 0.17 * Math.sin(time * 3)
  beacon.rotation.y = time
  if (marker.visible && gap() < 2.55 && Math.abs(car.speed) < 0.22) {
    if(cityPreview){
      if(stage==='pickup'){stage='ride';stop=1;}else{stage='paid';money+=12;localStorage.setItem('hn.iv.fares',String(money));guest.root.visible=false;}
    }else{stage = stage === 'pickup' ? 'boarding' : 'leaving'}
    progress = 0
  }
  if (!guest.root.visible) return
  let seatedAmount = 0
  if (stage === 'boarding' || stage === 'leaving') {
    const entry = worldPoint(v(a.Entry || [1.25, 0, 0.42]))
    const curb = groundAt(street(stops[stop], 2.8))
    progress = Math.min(1, progress + dt / (1.8 + curb.distanceTo(entry) / 1.6))
    const t = stage === 'boarding' ? progress : 1 - progress
    const step = worldPoint(v(a.Step || [0.78, 0.23, 0.38]))
    step.y -= 0.16
    seatedAmount = smooth((t - 0.61) / 0.36)
    guest.root.position
      .copy(curb)
      .lerp(entry, smooth(t / 0.51))
      .lerp(step, smooth((t - 0.5) / 0.23))
      .lerp(worldPoint(seated(car.passenger)), smooth((t - 0.69) / 0.3))
    guest.root.rotation.y = car.heading + ((1 - seatedAmount) * Math.PI) / 2
    if (progress === 1) {
      if (stage === 'boarding') {
        stage = 'ride'
        stop = 1
      } else {
        stage = 'paid'
        money += 12
        localStorage.setItem('hn.iv.fares', String(money))
        guest.root.visible = false
      }
    }
  } else if (stage === 'ride') {
    seatedAmount = 1
    guest.root.position.copy(worldPoint(seated(car.passenger)))
    guest.root.rotation.y = car.heading
  }
  guest.pose(
    dt,
    time,
    stage === 'pickup' || stage === 'ride' ? 0 : 1.15,
    0,
    car,
    seatedAmount,
    true,
  )
}
let lastStream = new T.Vector3()
function tick(dt) {
  if (busy) return
  time += dt
  const drive = +keys.has('KeyW') - keys.has('KeyS'),
    turn = +keys.has('KeyA') - keys.has('KeyD')
  const lock = onFoot || swap || stage === 'boarding' || stage === 'leaving'
  car.traffic(assets.instances)
  car.update(dt, {
    drive: lock ? 0 : drive,
    turn: lock ? 0 : turn,
    stop: lock || keys.has('Space'),
  })
  peopleStep(dt, drive, turn)
  for (const actor of people) {
    actor.shade.visible =
      actor === local ||
      (actor === driver && onFoot) ||
      (actor === guest && stage === 'pickup')
    actor.shade.position.copy(actor.root.position)
    actor.shade.position.y += 0.012
  }
  const [lo, hi] = car.spec.bounds
  chassisShade.position.copy(worldPoint(v([(lo[0] + hi[0]) / 2, 0.013, 0])))
  chassisShade.scale.set((hi[0] - lo[0]) * 1.42, 1, (hi[2] - lo[2]) * 1.32)
  chassisShade.rotation.y = car.heading
  const follow = onFoot ? driver.root : car.root
  const size = onFoot ? 1 : Math.max(1, car.base / 2.3)
  const offset = [
    v([0.8, 2.36, 5.5]),
    v([3.65, 1.56, -3.45]),
    v([3.5, 1.28, 0.35]),
    v([0, 5, 9]),
  ][view]
  camera.position
    .copy(follow.position)
    .add(offset.multiplyScalar(size).applyQuaternion(follow.quaternion))
  if (view === 1 && car.parts.DoorL)
    camera.position
      .copy(follow.position)
      .add(v([-3.8, 1.68, -3.6]).applyQuaternion(follow.quaternion))
  const look = follow.position
    .clone()
    .add(
      v([
        onFoot ? 0 : car.passenger?.[0] * 0.35 || 0,
        0.97 * size,
        view === 0 ? -1.6 : 0,
      ]).applyQuaternion(follow.quaternion),
    )
  // Shorten a side camera if an ambient bus passes through its position.
  if (view === 1 || view === 2) {
    for (const rec of assets.instances.values()) {
      if (!rec.assetId.startsWith('fleet_')) continue
      const [lo, hi] = library[rec.assetId].bounds
      const delta = camera.position
        .clone()
        .sub(rec)
        .applyAxisAngle(up, -rec.yaw)
      if (
        delta.x > lo[0] - 0.35 &&
        delta.x < hi[0] + 0.35 &&
        delta.z > lo[2] - 0.35 &&
        delta.z < hi[2] + 0.35
      ) {
        camera.position.lerp(look, 0.4)
        camera.position.y += 1.3
        break
      }
    }
  }
  camera.lookAt(look)
  if (follow.position.distanceTo(lastStream) > 65) {
    lastStream.copy(follow.position)
    tiles.streamAround(lastStream.x, lastStream.z)
  }
  $('select').disabled = !['free', 'paid'].includes(stage) || !!swap
  $('#speed').textContent = Math.round(Math.abs(car.speed) * 3.6)
  $('#cash').textContent = '¥' + money
  $('#job').textContent = onFoot
    ? '步行探索'
    : {
        free: career() ? '三脚猫 · 等候接单' : '长堤路 · 自由试驾',
        pickup: '前往接客点',
        boarding: '乘客正在上车',
        ride: '送客至目的地',
        leaving: '乘客正在下车',
        paid: '已送达　+ ¥12',
      }[stage]
  const aim = zone().sub(car.root.position).applyAxisAngle(up, -car.heading)
  const direction =
    aim.z > 1 ? '后方' : aim.x > 2 ? '右前方' : aim.x < -2 ? '左前方' : '前方'
  $('#status').textContent = onFoot
    ? '靠近驾驶位按 E 上车'
    : marker.visible
      ? direction + '停车点 ' + gap().toFixed(1) + ' m　·　圈内刹停'
      : stage === 'boarding' || stage === 'leaving'
        ? '请保持停车'
        : career()
          ? '按 F 接单　·　单程 82 m'
          : '按 E 下车　·　C 切换视角'
  assets.update(dt, camera, ground)
  atmosphere.update(dt, camera)
  ocean.update(dt)
  weather.update(dt, camera)
}
function frame(dt) {
  tick(dt)
  cityLandmarks?.update(camera)
  renderer.render()
}
if (params.has('test'))
  window.lab = {
    renderer,
    atmosphere,
    car,
    people,
    ground,
    assets,
    tiles,
    library,
    keys,
    press,
    choose,
    frame,
    tick,
    street,
    state: () => ({
      stage,
      money,
      onFoot,
      view,
      gap: gap(),
      progress,
      speed: car.speed,
      distance: car.distance,
    }),
  }
const timer = new T.Clock()
if (!params.has('manual'))
  renderer.renderer.setAnimationLoop(() =>
    frame(Math.min(0.095, timer.getDelta())),
  )
else frame(0)
