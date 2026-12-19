# Project Aurora II (SUBSTANCE) · 性能基准、渲染通道拆解与视觉验收报告

> **分支**：`experiment/project-aurora`（继承自 Aurora I 提交 `e0420fa`）  
> **验收世界**：`haikou-zhonglou-qilou-1km`（`1.049 km²`，`4 × 4 × 256 m` 异步流式多瓦片真实海口城区）  
> **原始遥测数据**：[acceptance/aurora-ii/benchmark-raw.json](acceptance/aurora-ii/benchmark-raw.json)  
> **短程第一人称漫游录像**：[acceptance/aurora-ii/haikou_roam_clip.mp4](acceptance/aurora-ii/haikou_roam_clip.mp4)（`841.6 KiB`，H.264 MP4，长堤路实景步行 `17.46 m`）  
> **验收工具**：独立无头 Chromium（[verify_aurora_ii_browser.py](../tests/verify_aurora_ii_browser.py)，专用临时 `--user-data-dir`，不接触用户指纹浏览器）

---

## 1. Aurora I → Aurora II 核心指标跃升对照

| 指标 | Aurora I（`e0420fa`） | Aurora II · SUBSTANCE（本轮） | 变化 |
| --- | --- | --- | --- |
| 场景覆盖面积 | `0.12 km²`（400×300 m 单文件） | **`1.049 km²`（16 块 256×256 m 异步流式瓦片）** | **+8.7×** |
| 真实建筑数 / 3D 可穿行骑楼柱廊 | `81` 栋简单挤出盒体 / `0` 柱廊 | **`904` 栋（含 `447` 栋真 3D 柱廊+内退商铺+山花骑楼）** | **+11.2×** |
| 核心地标（海口钟楼） | `808 tris` 占位盒体 | **`13,982 tris`（按 Dot 核验尺寸与四面尖拱窗重建）** | **+17.3×** |
| 载具精度 | `508 tris` 轿车 / `164 tris` 电动车占位 | **直接接入 Codex `assets/haikou-fleet` 6 款 3 级 LOD（`35k–89k tris`）** | **+175×** |
| 街景设施 | `120–202 tris` 占位模型 | **直接接入 Codex 5 款 Blender 街景套件（`2k–21.6k tris`）** | **+107×** |
| 热带植被 | `786 / 1,266 tris` 球体/简面 | **`5,114 / 4,763 tris` 羽状叶椰树 & 气生根榕树（含 LOD0/1 与背光透光）** | **+4–6×** |
| **Draw Calls（同构管线 GTAO OFF）** | `1,496 – 2,185 calls` | **`126 calls`（M:69 / S:43 / P:14）** | **↓ 14.7×（远低于 220）** |
| **Draw Calls（开启全屏 GTAO ON）** | 无 GTAO | **`129 – 207 calls`（钟楼正午 `199`：M:69 / S:43 / P:87）** | **全机位 < 220** |
| 物理碰撞 | 建筑 AABB + 固定边界 | **精确 2D/3D 多边形 + 266 处可行走骑楼柱廊 + 连续扫掠 CCD + 台阶/坡度** | **质变** |
| HTTP / Console 报错 | `0 / 0` | **`0 / 0`** | 保持零报错 |

---

## 2. 分通道性能实测拆解（主渲染 / 阴影 / 后期）

> **诚实环境声明**：本机为无 `/dev/dri` 硬件 GPU 的远端 Linux VM，Chrome 在 **WebGL2（SwiftShader CPU 软渲染）** 下运行；下表 CPU 软光栅帧耗时不代表硬件 GPU 帧率，Draw Calls、Triangles、Geometries、Textures 与显存结构与硬件端完全一致。

### A. 核心机位（`hero_waterfront` 正午）GTAO 开关对比

| 模式 | 总 Draw Calls | 主渲染 Main | 阴影 Shadow（3 级 CSM） | 后期 Post | 总三角形数 | GPU 几何体 / 纹理 | 估算显存 | SwiftShader 软渲染耗时 |
| --- | ---: | --- | --- | --- | ---: | --- | ---: | ---: |
| **GTAO OFF**（CSM + Bloom + ACES） | **`126`** | `69 calls` / `584.8k tris` | `43 calls` / `941.8k tris` | `14 calls` / `14 tris` | `1,526,603` | `119 geo` / `55 tex` | `~144.8 MB` | `1,315.6 ms` |
| **GTAO ON**（+ 半分辨率 GTAO + 降噪） | **`199`** | `69 calls` / `584.8k tris` | `43 calls` / `941.8k tris` | `87 calls` / `584.9k tris` | `2,111,441` | `119 geo` / `55 tex` | `~154.8 MB` | `2,613.2 ms` |

### B. 全部 9 组验收机位实测数据（均开启 GTAO ON）

| 验收截图 | 时段 / 天气 | 总 Calls | 主渲染 M | 阴影 S | 后期 P | 总三角形 | 活跃瓦片 | 活跃实例化批次 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_waterfront_dawn.png` | 清晨 | `205` | `69` | `49` | `87` | `2,169,713` | `9` | `40` |
| `02_waterfront_noon.png` | 正午（含实机 HUD） | `199` | `69` | `43` | `87` | `2,111,441` | `9` | `40` |
| `03_dot_clock_photo_match.png` | 正午（Dot 实拍对照） | `192` | `65` | `44` | `83` | `2,263,101` | `9` | `34` |
| `04_fleet_street_closeup.png` | 正午（Codex 车队与街景） | `181` | `57` | `49` | `75` | `2,170,577` | `9` | `34` |
| `05_qilou_arcade_noon.png` | 正午（中山路 3D 骑楼） | `165` | `58` | `31` | `76` | `822,384` | `12` | `10` |
| `06_waterfront_sunset.png` | 黄昏（背光透光） | `203` | `69` | `47` | `87` | `2,127,597` | `9` | `40` |
| `07_waterfront_night.png` | 夜晚（钟盘/路灯/窗灯） | `201` | `69` | `45` | `87` | `2,229,193` | `9` | `40` |
| `08_waterfront_rain.png` | 雨天（雨幕/积水波纹） | `207` | `70` | `50` | `87` | `2,143,449` | `9` | `40` |
| `09_aerial_1km_sunset.png` | 黄昏（1 km² 俯瞰） | `129` | `51` | `9` | `69` | `745,996` | `9` | `12` |

---

## 3. WebGPU 后端 5 阶段诚实状态矩阵（不提前宣称完整支持）

`AuroraRenderer` 已修复 `preferredBackend = 'auto'` 自动探测逻辑，并按以下 5 阶段严格区分真实能力（来自 `benchmark-raw.json` 实测）：

| 阶段 | 状态（当前云端 Linux VM） | 说明 |
| --- | --- | --- |
| 1. `apiAvailable`（`navigator.gpu` 接口存在） | `true` | Chromium 暴露 WebGPU API |
| 2. `tslCheck`（`three/tsl` 材质节点图构建） | **`PASS`（4/4）** | `tsl_wet_surface`、`tsl_foliage_sss`、`tsl_ocean`、`tsl_sky` 在 Node 与浏览器均编译通过，零错误 |
| 3. `adapterReady`（硬件 WebGPU Adapter 就绪） | `false` | 远端 Linux VM 无硬件 GPU，`requestAdapter()` 返回 `null`，自动平滑回退 WebGL2 |
| 4. `rendererInitialized` & `frameRendered` | `false`（未触发硬件渲染） | 需在支持 WebGPU 的 Mac / Windows 硬件端验证实际帧输出 |
| 5. `visualParityStatus`（双后端像素级一致性） | `UNVERIFIED_NO_HARDWARE_WEBGPU_IN_ENV` | **诚实标注未在硬件 WebGPU 上完成双后端像素比对**，待硬件端运行 `?backend=webgpu` 与 `?backend=webgl2` 对比验收 |

---

## 4. 多瓦片流式加载、卸载与物理实测结果

- **异步多瓦片流式与缓存（`TileStreamManager`）**：
  - 西北角 `(-420, -420)`：`4` 块瓦片驻留（`tile_0_0`, `tile_0_1`, `tile_1_0`, `tile_1_1`），GPU 几何体缓冲由 `119` 降至 **`82`**；
  - 移动至东南角 `(400, 400)`：异步加载 `tile_2_2..tile_3_3`（`4` 块驻留，`87` 几何体），累计真正卸载 **`23`** 次并释放 `BufferGeometry`/碰撞体/实例化槽位，`16/16` 瓦片全部进入 LRU 数据缓存。
- **精细物理与可行走柱廊（`AuroraCollisionWorld`）**：
  - 当前加载区包含 **`427`** 个精确建筑多边形、**`266`** 处可行走骑楼柱廊、**`2,937`** 根离散圆柱/柱廊立柱、**`4`** 级钟楼台阶平台与 `680` 个空间哈希网格；
  - 实测成功步入骑楼柱廊下（`underColonnade: true` @ `[314.09, 244.34]`）、平稳登上钟楼石台阶（`+0.40 m` 连续抬升）、连续扫掠 CCD 在冲刺撞向海堤时被可靠阻挡于 `z = -124.83` 未穿入海甸溪水体。

---

## 5. GitHub 可直接预览的高画质验收截图画廊

| 清晨 · 钟楼滨海大道 | 正午 · 实机 HUD（`199 calls`） | Dot 实拍机位对照（`346.28° / 69.1m`） |
| :---: | :---: | :---: |
| ![清晨](acceptance/aurora-ii/screenshots/01_waterfront_dawn.png) | ![正午](acceptance/aurora-ii/screenshots/02_waterfront_noon.png) | ![Dot 实拍对照](acceptance/aurora-ii/screenshots/03_dot_clock_photo_match.png) |

| 长堤路 Codex 车队与街景特写 | 中山路 3D 可行走骑楼柱廊 | 黄昏 · 椰城晚霞与背光透光 |
| :---: | :---: | :---: |
| ![街景特写](acceptance/aurora-ii/screenshots/04_fleet_street_closeup.png) | ![骑楼柱廊](acceptance/aurora-ii/screenshots/05_qilou_arcade_noon.png) | ![黄昏](acceptance/aurora-ii/screenshots/06_waterfront_sunset.png) |

| 夜晚 · 钟盘与骑楼灯火 | 雨天 · 骤雨湿街 | 1.05 km² 连续多瓦片城区俯瞰 |
| :---: | :---: | :---: |
| ![夜晚](acceptance/aurora-ii/screenshots/07_waterfront_night.png) | ![雨天](acceptance/aurora-ii/screenshots/08_waterfront_rain.png) | ![俯瞰](acceptance/aurora-ii/screenshots/09_aerial_1km_sunset.png) |
