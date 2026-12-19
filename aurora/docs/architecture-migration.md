# Project Aurora · 工程隔离、开源许可清单、迁移架构与回滚方案

> **适用范围**：`manyIwant/hainan-online` 仓库 `experiment/project-aurora` 分支  
> **核心原则**：零污染现有生产/集成版本，100% 自主渲染源码、原创资产与许可清晰的开源技术栈。

---

## 1. 工程隔离机制

| 维度 | 隔离规则 |
| --- | --- |
| Git 分支隔离 | 所有 Project Aurora 研发均位于独立分支 `experiment/project-aurora`（切自 `haikou-online/ang-integration` `0a85281`），不直接修改 `haikou-online/develop` 或 `haikou-online/ang-integration`。 |
| 目录物理隔离 | Aurora 全部源码、规格、原创 `.glb` 资产、管线脚本、测试与文档严格收口于仓库顶层 `aurora/` 目录；`haikou-online/` 与 `research/` 目录在本次分支上保持 **0 修改**。 |
| 运行时零耦合 | 自动化测试 `aurora/tests/test_aurora.py` 中的 `test_zero_nanning_coupling_in_aurora_runtime` 持续静态扫描 `aurora/engine/`、`aurora/app/`、`aurora/tools/`，禁止出现任何对旧版学习包路径、Shader、纹理或模型的引用。 |
| 本地预览隔离 | `aurora/tools/serve_aurora.mjs` 仅暴露 `aurora/` 自身静态文件与 `aurora/node_modules/three/`，不挂载旧版任何目录。 |

---

## 2. 技术栈与数据开源许可清查

| 组件 / 数据源 | 许可协议 | 用途 | 自主 / 合规状态 |
| --- | --- | --- | --- |
| `three` (`r172`) | **MIT** | WebGPU (`three/webgpu`) / WebGL2 底层渲染接口、CSM 阴影、GLTFLoader、EffectComposer | 清晰开源许可 |
| `aurora/engine/**`（天空/海洋/雨天积水 Shader、PBR 纹理合成、世界加载与漫游） | **MIT（本项目原创）** | 海南写实视觉管线、昼夜/天气系统与开放世界接口实现 | 100% 本项目原创 |
| `aurora/assets/glb/*.glb`（8 个二进制 glTF 2.0 资产） | **MIT（本项目原创）** | 海口钟楼、椰子树、大榕树、海口轿车、电动车、滨水路灯、公交候车亭、老爸茶茶座 | 100% 本项目程序化生成，零第三方搬运 |
| OpenStreetMap（道路、水系、建筑轮廓） | **ODbL 1.0** | `haikou-zhonglou-qilou` 街区真实道路、水体与部分建筑轮廓 | 合规开源地理数据（署名 `© OpenStreetMap contributors`） |
| 3D-GloBFP / ESA WorldCover / Copernicus DEM | **CC BY 4.0** | 建筑高度补充、地表分类与海岸高程网格 | 合规开放科学数据 |
| Dot 海口视觉参考与街景研究 | **本项目团队内部成果** | 海口骑楼、钟楼、长堤路色彩与尺度校准 | 团队自有成果 |

---

## 3. 版本化开放世界接口与模块化迁移路线

Project Aurora 通过 `aurora/spec/aurora-city-v1.md`、`aurora/spec/aurora-city-v1.schema.json` 与 `aurora/engine/interfaces/contracts.js` 建立清晰的六大运行时契约：

1. **`ISceneLoader`**（已实现：`aurora/engine/world/sceneLoader.js`）  
   按 `aurora-city-v1` 协议加载地形、水体、道路、建筑、植被、车辆、路灯与生活道具，并自动挂载 `THREE.LOD` 层次细节与碰撞体。
2. **`ICollisionWorld`**（已实现：`aurora/engine/world/collisionWorld.js`）  
   提供 `sampleGroundHeight(x, z)`、`resolveHorizontalMove(x, z, dx, dz, radius)`、`raycast()` 等查询，当前基于 DEM 双线性插值 + 建筑/灯杆/乔木 2D/AABB 碰撞，后续可无缝替换为 Rapier3D / Jolt WASM 物理引擎而不改动上层玩法代码。
3. **`IPlayerController`**（已实现：`aurora/engine/world/playerController.js`）  
   支持固定摄影机位与第一人称 WASD/奔跑/鼠标视角漫游，后续可直接升级为第三人称骨骼动画角色控制器。
4. **`IWeatherController`**（已实现：`aurora/engine/core/atmosphere.js` + `weather.js`）  
   统一管理连续 24 小时昼夜循环、5 套海南天气预设、降雨强度与地面湿润度。
5. **`IVehicleController`**（接口已预留）  
   用于后续接入物理悬挂驾驶、转向、灯光、喇叭及海口出租车/公交/电动车载具系统。
6. **`INPCSystem`**（接口已预留）  
   用于后续接入基于 OSM 路网与人行道拓扑的交通流、行人、骑楼摊贩与任务交互系统。

### 从 `haikou-online` 渐进迁移策略

| 阶段 | 里程碑 | 交付内容 |
| --- | --- | --- |
| **Phase 1（本轮已完成）** | 渲染内核 + 首个 400×300 m 真实街区 | 自主 WebGPU/WebGL2 渲染实验室、`aurora-city-v1` 规范、8 个原创 `.glb` 资产、海口钟楼-长堤路-骑楼老街实景漫游与 5 天气验收 |
| **Phase 2** | 批处理优化 + 多瓦片流式加载 | `InstancedMesh`/`BatchedMesh` 合批、将 Dot 现有海口数据批量导出为 `256m × 256m` `aurora-city-v1` 瓦片、覆盖万绿园 / 世纪大桥 / 云洞图书馆 / 骑楼全片区 |
| **Phase 3** | 物理、驾驶与角色系统接入 | 接入 Rapier3D 物理引擎实现 `ICollisionWorld` & `IVehicleController`，迁移海口本土化 UI、小地图、公交/驾驶与钓鱼玩法（仅复用海口业务数据与设计，零旧版渲染代码） |
| **Phase 4** | 全城开放世界与 WebGPU 高级特性 | 全城流式加载、WebGPU TSL 体积云/GTAO/SSR、Blender 精细英雄地标资产持续替换 |

---

## 4. 回滚与切换机制

由于 `experiment/project-aurora` 对原有 `haikou-online/` 目录做到 **零文件修改**，回滚成本为零：

1. **即时切换回上一代可游玩集成版本（Round VII）**：
   ```bash
   git checkout haikou-online/ang-integration
   ```
   `haikou-online/` 与研究基线（`test_baseline_unchanged`）完好无损。
2. **在同一分支下并行验证旧版与新版**：
   - 启动 Aurora 独立预览：
     ```bash
     cd aurora && npm install && node tools/serve_aurora.mjs
     ```
     浏览器访问 `http://127.0.0.1:4175/`（可通过 `PORT=xxxx` 自定义端口）。
   - 启动旧版集成客户端（原方案保持不变，互不干扰）。
3. **废弃或重置实验分支**：
   如需重置实验，直接从 `haikou-online/ang-integration` 重新拉取分支或 `git rm -r aurora/`，不会对主集成线产生任何残留影响。
