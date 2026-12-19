# Aurora City Open-World Standard (`aurora-city-v1`)

> 版本：`aurora-city-v1`（向后兼容语义化版本，主版本变更才破坏协议）
> 许可：完全自主制定，兼容 OSM (ODbL)、3D-GloBFP (CC BY 4.0)、SRTM/DEM、ESA WorldCover (CC BY 4.0)、Dot 视觉资料及原创 Blender/glTF 2.0 资产。

---

## 1. 世界坐标系与瓦片协议

- **地理参考基准**：输入数据支持 `WGS84 (EPSG:4326)` 与 `UTM Zone 49N (EPSG:32649)`。
- **Aurora 局部公制右手坐标系（单位：米）**：
  - `+X` = 正东（East），`+Y` = 竖直向上（Up，海拔基准 `datumMeters = 0.0`），`+Z` = 正南（South）；
  - 与现有 `haikou-online` 真实壳 `LegacyShellFrame` 原点 `origin = {lon: 110.3919995, lat: 20.0293935}` 完全对齐，可零误差复用所有已清洗的海口 OSM、GloBFP、DEM、WorldCover 与 Dot 资产！
- **分块瓦片协议**：
  - 街区实验级采用 `blockBounds: [minX, minZ, maxX, maxZ]`（如首个 `400 × 300 m` 钟楼—骑楼滨水街区）；
  - 全城扩展采用 `tileSize = 250 m`（或 `500 m`）网格键 `"{ix}_{iz}"`（`ix = floor(x / tileSize), iz = floor(z / tileSize)`），支持异步按需流式装卸载与优先级队列。

## 2. GLB 2.0、PBR 材质与 LOD 规范

- **几何格式**：标准 **glTF 2.0 二进制 `.glb`**（兼容 Blender 4.x 原生导出与自主程序化生成管线）。
- **材质规范**：严格遵循 `KHR_materials_pbrMetallicRoughness`：
  - `baseColorFactor` / `baseColorTexture`（sRGB，非金属明度 ≤ 0.80）；
  - `metallicRoughnessTexture`（线性，`G=Roughness`, `B=Metallic`）；
  - `normalTexture`、`occlusionTexture`、`emissiveFactor`；
  - 可选 Aurora 扩展元数据 `extras.auroraMaterial`：`{ category, weathering, porosity, nightEmissive }`，供雨天湿润着色器与昼夜室内亮灯系统统一驱动。
- **三级 LOD 约定**：
  - `LOD0`（`< 80 m`）：全细节建筑构件（骑楼柱廊、窗框、遮阳棚、空调外机）、完整树冠叶片、完整车辆与街具；
  - `LOD1`（`80–250 m`）：简化立面与中模植被/载具，保留 PBR 纹理与投影；
  - `LOD2`（`> 250 m`）：合并体块/代理剪影（HLOD），单瓦片合批绘制。

## 3. 城市实体数据接口（`scene.aurora.json`）

- **`terrain`**：DEM 规则高程栅格（`nx, nz, cellSize, originX, originZ, heights[]`）+ 地表材质覆盖分类（WorldCover/OSM：`water`, `urban`, `greenery`, `sand`）。
- **`waterBodies[]`**：真实水体多边形（`id, name, waterLevelY, ring[[x,z]]`），驱动物理海洋/河道水面着色器。
- **`roads[]`**：真实 OSM 道路中心线（`id, name, class, width, lanes, oneway, sidewalkWidth, surface, points[[x,z]]`），自动生成带磨损标线、路缘石与排水沟的贴地道路网格，以及人行道铺装。
- **`buildings[]`**：真实 OSM + GloBFP 建筑足迹（`id, source, name, height, floors, roofType, styleCategory, baseColor, trimColor, arcade, heroGlb?, ring[[x,z]]`），支持**原生程序化建筑生成**与**原创 `.glb` 英雄资产无痕替换**。
- **`compounds[]`**：真实院落围合边界与出入口（`id, name, category, wallType, wallHeight, ring[[x,z]], gates[]`）。
- **`props[]` / `vegetation[]` / `vehicles[]` / `streetLights[]`**：统一实例引用 `assetId`（映射到 `assets/glb/*.glb`）+ 世界变换 `{ x, y, z, yaw, scale }`，天然支持 GPU `InstancedMesh` 合批渲染。
- **`cameraPresets[]`**：命名固定机位（用于跨版本回归截图与氛围对比）。

## 4. 引擎运行时扩展接口（`engine/interfaces/contracts.js`）

为后续平滑替换人物控制、物理引擎（Rapier/Jolt）、载具驾驶与 NPC 交通/行人系统，Aurora 在第一天即隔离出 6 组强约束接口：

1. `ISceneLoader`：`loadScene(url)` / `unloadTile(key)` / `getStats()`
2. `ICollisionWorld`：`sampleGroundY(x, z)` / `resolveCapsule(pos, radius, height)` / `raycast(origin, dir, maxDist)`
3. `IPlayerController`：`attach(camera, collisionWorld)` / `update(dt)` / `setMode('fps'|'orbit'|'fixed')` / `setPose(x, y, z, yaw, pitch)`
4. `IVehicleController`：`spawnVehicle(spec)` / `enterVehicle(id)` / `update(dt)`（预留标准悬挂/油门/转向钩子）
5. `INPCSystem`：`registerRoadGraph(roads)` / `update(dt, timeOfDay, weather)`（预留交通流与行人导航钩子）
6. `IWeatherController`：`setTimeOfDay(hours)` / `setRain(intensity)` / `applyMoodPreset(id)`

## 5. 模块化迁移与回滚机制

- **完全隔离**：Project Aurora 位于独立分支 `experiment/project-aurora` 与独立根目录 `aurora/`，绝不修改 `haikou-online/` 与 `research/nanning-online/`。
- **渐进替换路径**：`haikou-online` 现有数据仓库（`build/packs`、`haikou-atlas`）通过无状态适配器 `aurora/pipeline/extract_block.py` 输出 `aurora-city-v1`，未来可逐街区扩展至全海口。
- **一键回滚**：切回 `haikou-online/ang-integration` 或删除 `aurora/` 即可 100% 回到上一阶段可游玩版本，零副作用。
