import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'
const base = new URL('./library/', import.meta.url)
const href = (file) => new URL(file, base).href
const json = async (path) => {
  const response = await fetch(href(path))
  if (!response.ok) throw Error(path)
  return response.json()
}
export async function catalog(useMotor = false) {
  const [core, added] = await Promise.all(
    ['catalog.json', 'additions.json'].map(json),
  )
  if (core.schema !== 'hn.library/1') throw Error('Unsupported library')
  const assets = { ...core.assets, ...added }
  if (useMotor) {
    const motor = await json('../../../assets/motor/catalog.runtime.json')
    Object.assign(assets, motor.assets)
    const aliases = {bus:'m11_bus',cycle:'m01_ebike',delivery:'m12_van',family:'m09_mpv',foluo:'m08_suv',haifu:'m06_sedan',jade:'m05_micro',liangpeng:'m03_rickshaw',scooter:'m02_scooter',shuttle:'m11_bus',taxi:'m07_taxi',trike:'m04_cargo',wancheng:'m10_sports'}
    for(const [old,id] of Object.entries(aliases)) assets['fleet_'+old] = {...structuredClone(motor.assets['fleet_'+id]),vehicleAlias:true}
  }
  for (const asset of Object.values(assets)) {
    Object.assign(asset, {
      license: asset.license || core.license,
      version: core.version,
      castShadow: true,
    })
    if (asset.lods) {
      for (const l of asset.lods) {
        l.url = href(l.url)
        l.plain = href(l.plain)
      }
      asset.url = asset.lods[0].url
      asset.lodDistances = [0, 32, 90, 360]
    } else asset.url = href(asset.url)
    if (asset.blend) asset.blend = href(asset.blend)
  }
  return assets
}
export async function load(asset, level = 0, plain = false) {
  const lod = asset.lods?.[level]
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
  const { scene } = await loader.loadAsync(
    lod ? (plain ? lod.plain : lod.url) : asset.url,
  )
  scene.traverse((n) => {
    if (n.isMesh) {
      n.castShadow = true
      n.receiveShadow = true
      n.frustumCulled = !n.isSkinnedMesh
    }
  })
  return scene
}
export function release(root) {
  root.removeFromParent()
  const resources = new Set()
  root.traverse((n) => {
    if (n.isMesh) {
      resources.add(n.geometry)
      resources.add(n.material)
      if (n.skeleton) resources.add(n.skeleton)
    }
  })
  resources.forEach((r) => r.dispose())
}
