import { InstancedAssetManager } from '../../engine/world/instancedAssetManager.js'

export class DistrictAssets extends InstancedAssetManager {
  async preloadCatalog(city) {
    const merged = { ...city }
    for (const [id, d] of Object.entries(this.library)) {
      if (d.category === 'person' || d.traffic === false) delete merged[id]
      else merged[id] = d
    }
    await super.preloadCatalog(merged)
  }
  addInstance(rec) {
    if (this.library[rec.assetId]?.traffic === false)
      rec.assetId = 'fleet_delivery'
    super.addInstance(rec)
  }
}
