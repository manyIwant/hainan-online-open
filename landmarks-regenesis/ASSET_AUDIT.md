# PROJECT REGENESIS · Phase III 资产审计表（Haikou Landmarks）

- **审计时间**：2026-12-21
- **执行工具**：`landmarks-regenesis/pipeline/audit_existing_assets.py`（Blender 5.2.3 LTS，数据快照见 [`audit.json`](./audit.json)）
- **分支隔离**：`experiment/regenesis-landmarks`（独立 worktree `/Users/a11/manyiwant/hainan-online-regenesis-landmarks`，基线 `collaboration/8815-convergence` @ `7e3ca43`；**未改动 `8815/` 原生基线及 `experiment/regenesis-road-iii` 工作树**）

---

## 一、核心原则与结论摘要

- 已有高质量母版（**世纪大桥、海口钟楼、天空之山**的 `project-icons-claude/materials/applied/` `.blend` 源工程）**直接在其上修复、补 UV、焊接顶点并补齐完整城市环境**，不重复造轮子。
- **云洞图书馆**与**骑楼老街**尚无合格高精度母版：现有 `docs/haikou_bay_hero.blend` 中的云洞为粗布尔切口草案且配低模二十面体树，`haikou-online/landmarks/models/{cloudscape,qilou}.py` 为低多边形类型学占位脚本 → 判定为 **`REBUILD_HIGH_CRAFT`**。
- **PROJECT ECOLOGY**（`banyan.py`、`coconut.py`、`royal.py`、`terminalia.py`、`texgen.py`）和 **PROJECT HUMAN**（`asheng-rebirth.glb`）、**PROJECT MOTOR**（`8815/motor/m01..m12`）、**Poly Haven CC0**（6 套 1K PBR）均已审计并通过 Blender 5.2 验证，**直接复用**（注意对植被和车辆进行实例化与 LOD 预算控制）。

---

## 二、既有地标与草稿资产审计表

| 资产组 | 文件 | 格式 | 体积 | 对象数 | 顶点 (原始→焊接) | 焊接节省 | 三角面 | 尺寸 (m) | UV 覆盖 | 焊接后非流形边 | 零面积面 | 材质 / 贴图 | 质量评级 | 复用裁决 |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|
| **01 世纪大桥（applied 源）** | `project-icons-claude/materials/applied/bridge/source/century-bridge-materials.blend` | BLEND | 5.98 MB | 40 | 155,620 → 75,439 | 51.5% | 101,324 | 111.8 × 2312.6 × 110.7 | 9/40 | 49,424 | 0 | 22 / 8 | **B+（结构完整，缺 UV 与周边环境）** | **`REPAIR_AND_UPGRADE`** |
| 01 世纪大桥（applied 近景 GLB） | `.../bridge/game/century-bridge.glb` | GLB | 8.33 MB | 40 | 155,620 → 75,439 | 51.5% | 101,324 | 111.8 × 2312.6 × 110.7 | 9/40 | 49,424 | 0 | 22 | B+（未压缩、缺 31 个网格 UV） | `REPAIR_AND_UPGRADE` |
| 01 世纪大桥（applied 远景 GLB） | `.../bridge/game/century-bridge-far.glb` | GLB | 1.17 MB | 22 | 32,458 → 13,630 | 58.0% | 17,874 | 111.7 × 2312.6 × 109.9 | 8/22 | 7,255 | 0 | 14 | B（含双塔与加粗 176 根远索） | 参考其远索加粗策略 |
| 01 世纪大桥（8815 bundle） | `8815/bundle/bridge/century-bridge.glb` | GLB | 5.62 MB | 40 | 155,620 → 75,439 | 51.5% | 101,324 | 111.8 × 2312.6 × 110.7 | 9/40 | 49,424 | 0 | 22 | B（R5 旧材质，缺环境） | 保留 8815 基线不动 |
| 01 世纪大桥（8815 上下文） | `8815/bundle/bridge/context-near.glb` | GLB | 62.9 KB | 1 | 2,595 → 658 | 74.6% | 865 | 663.6 × 1244.7 × 4.4 | 0/1 | 481 | 0 | 3 | D（仅极简几何轮廓占位） | **`REJECT_LOWPOLY`** |
| **03 天空之山（applied 源）** | `project-icons-claude/materials/applied/sky/source/sky-mountain-materials.blend` | BLEND | 3.78 MB | 19 | 174,120 → 64,149 | 63.2% | 88,424 | 194.5 × 185.8 × 9.3 | 3/19 | 24,794 | 0 | 31 / 6 | **B+（环形曲面与内院完整，缺 16 个 UV）** | **`REPAIR_AND_UPGRADE`** |
| 03 天空之山（applied 近景 GLB） | `.../sky/game/sky-mountain-lod0.glb` | GLB | 6.00 MB | 19 | 174,120 → 64,149 | 63.2% | 88,424 | 194.5 × 185.8 × 9.3 | 3/19 | 24,794 | 0 | 30 | B+（未焊接、缺周边沙滩与绿带） | `REPAIR_AND_UPGRADE` |
| 03 天空之山（applied 远景 GLB） | `.../sky/game/sky-mountain-lod2.glb` | GLB | 1.07 MB | 15 | 36,306 → 13,152 | 63.8% | 18,614 | 194.5 × 185.8 × 9.3 | 2/15 | 5,042 | 0 | 25 | B | 参考其远景策略 |
| 03 天空之山（8815 上下文） | `8815/bundle/sky/context-{near,far}.glb` | GLB | 114 / 51 KB | 1 | 2,529 / 1,622 | 0% | 3,723 / 2,015 | 613.6 × 389.4 × 2.5 | 1/1 · 0/1 | 1,353 / 1,289 | 0 | 1 | D（简化平地占位） | **`REJECT_LOWPOLY`** |
| **04 海口钟楼（applied 源）** | `project-icons-claude/materials/applied/clock/source/clock-materials.blend` | BLEND | 3.35 MB | 37 | 32,420 → 14,181 | 56.3% | 17,906 | 20.8 × 17.8 × 27.3 | **37/37** | 6,484 | 0 | 30 / 9 | **A-（比例 27.3m 准确，UV 全满，待补 2K PBR 与海甸溪环境）** | **`REPAIR_AND_UPGRADE`** |
| 04 海口钟楼（applied 远/近 GLB） | `.../clock/game/clock{,-lod2}.glb` | GLB | 3.92 / 0.87 MB | 37 / 35 | 32,420 / 10,264 | 56.3% / 53.8% | 17,906 / 5,636 | 20.8 × 17.8 × 27.3 | 37/37 · 35/35 | 6,484 / 2,360 | 0 | 30 / 28 | A-（需补海甸溪北岸、长堤路与骑楼边缘） | `REPAIR_AND_UPGRADE` |
| 04 海口钟楼（8815 上下文） | `8815/bundle/clock/context-near.glb` | GLB | 563.4 KB | 1 | 19,188 → 13,284 | 30.8% | 6,396 | 55.2 × 8.1 × 6.4 | 0/1 | 13,284 | 0 | 1 | D（无贴图、非流形严重） | **`REJECT_LOWPOLY`** |
| **海口湾草稿场景（docs）** | `docs/haikou_bay_hero.blend` | BLEND | — | 297 | 308,494 → 228,285 | 26.0% | 401,606 | 12000 × 12000 × 118.7 | 258/297 | 52,586 | 7 | 99 | **D（低模二十面体树、云洞布尔破口锯齿、纯发光网格大楼）** | **`REJECT_LOWPOLY`**（仅作概念构图参考） |
| 海口湾草稿 GLB（docs） | `docs/haikou-bay-hero.glb` | GLB | — | 296 | 602,948 → 155,548 | 74.2% | 315,342 | — | 257/296 | 34,555 | — | — | D（顶点冗余 4 倍、视觉失真） | **`REJECT_LOWPOLY`** |

---

## 三、外部/跨分支参考与可复用资产审计表

| 类别 | 资产 / 来源 | 位置 / 引用 | 规模与指标 | 质量与限制 | 复用裁决 |
|---|---|---|---|---|---|
| **植被 ECOLOGY** | 椰子树 / 王棕 / 榕树 / 小叶榄仁生成器 + 程序贴图 | `origin/cinematic/the-city-awakens` → 已提取至 [`shared/eco/`](./shared/eco/) 及 [`shared/eco_tex/`](./shared/eco_tex/) | `coconut('adult')`: 57,950 faces（含真实羽状小叶、茎节、果束、树皮凹凸） | Blender 5.2.3 LTS 直接跑通；**高模需 GPU 实例化**（远景配简化代理） | **`REUSE_DIRECT`**（注意：`texgen.py` 已修补为支持 Blender 内置 PNG 写出） |
| **人物 HUMAN** | 阿生 `asheng-rebirth.glb` | `origin/cinematic/the-city-awakens` → 已提取至 [`shared/human/asheng-rebirth.glb`](./shared/human/asheng-rebirth.glb) | 7.3 MB，89,404 tris，22/24 UV | MakeHuman CC0 + 原创服装，适合比例参考与近景行人 | **`REUSE_DIRECT`**（仅近景少量参考） |
| **载具 MOTOR** | `m01_ebike` ~ `m12_van`（12 款车型 × LOD0/1/2） | `8815/motor/m*/` | LOD1 约 12k–54k tris（轿车 `m06` 31.3k、出租 `m07` 34.1k、SUV `m08` 34.2k、公交 `m11` 54.0k） | 材质/UV 偏碎片化（如 `m06` 3/100 UV），但远中景轮廓清晰；**桥面车流建议取 LOD2 并实例化** | **`REUSE_DIRECT`**（交通实例） |
| **PBR 材质库** | Poly Haven CC0（6 套 × 5 通道 = 30 张 1K JPG） | `assets/polyhaven-icons/` | `asphalt_track`, `concrete_wall_009`, `granite_tile_03`, `red_brick`, `rough_concrete`, `smooth_concrete_floor` | SHA256 全校验；CC0 许可；仅 1K（近景特写需配合程序细节或升级 2K） | **`REUSE_DIRECT`** |
| **电影摄影参考** | Claude Cinematic (`ck.py` & `panels/*.py`) | `origin/cinematic/the-city-awakens` `haikou-online/cinematic/art/` | Nishita 物理天光、`AgX - Punchy`、冷暖海色渐变、多机位规范 | 构图/光照/色温极佳，其 `skyline`/`tower`/`shrub` 为插画简体块，不直接搬进 Phase III | **借鉴光照与机位标准，几何升级为写实建筑** |
| **云洞/骑楼旧脚本** | `cloudscape.py` / `qilou.py` | `origin/haikou-online/landmarks` `haikou-online/landmarks/models/` | 轻量化 glTF 类型学脚本（单 GLB ≤ 600 KiB 预算） | 适合研究真实 OSM 坐标（`way/1128191043`、`way/215347746`）与空间关系，但精度远不够 Phase III | **`REBUILD_HIGH_CRAFT`**（仅借鉴真实数据与类型学） |

---

## 四、第一批 5 大地标 Phase III 生产路线图

| 编号 | 地标 | 策略 | 核心修复 / 重建重点 | 必须补齐的城市环境 |
|---|---|---|---|---|
| **01** | **世纪大桥 Century Bridge**（试点） | `REPAIR_AND_UPGRADE` + 完整环境重建 | 焊接 155k→75k 顶点、补全 31 个网格米制 UV、优化双塔浅冷灰涂装与水线潮痕、保留 176 根斜拉索与「世纪大桥」红色桥名、导出 LOD0/1/2（远索加粗） | 世纪公园南岸曲面花岗岩海堤与滨海步道、标志性观景电梯与折返步梯塔、桥下世纪公园广场/草坪/跑道、海甸岛南岸海堤与引桥接驳、80+ 实例化 PROJECT ECOLOGY 椰树/王棕、海口湾与海甸岛双岸立体城市天际线、海甸溪口反射水面与港湾渡轮、桥面实例化车流 |
| **02** | **云洞图书馆 Cloudscape** | `REBUILD_HIGH_CRAFT` | 基于真实 OSM 轮廓重建光滑双曲清水混凝土薄壳（SubD，无锯齿破口）、椭圆与圆形真洞口、双层楼板与阶梯阅读区、内缩弧形玻璃幕墙 | 世纪公园沙滩、岸线礁石、海口湾水面与远处世纪大桥/城市天际线 |
| **03** | **天空之山 Sky Mountain** | `REPAIR_AND_UPGRADE` | 焊接 174k→64k 顶点、补全 16 个网格 UV、核验全环可行走屋面与玻璃栏板、优化清水白壳与内院水景 PBR | 海口湾北端沙滩、滨海绿带椰林、人行步道与远岸天际线 |
| **04** | **海口钟楼 Haikou Clock Tower** | `REPAIR_AND_UPGRADE` | 焊接 32k→14k 顶点、升级 2K 仿红砖瓷片与花岗岩 PBR、加深哥特窗套/尖拱百叶/镀金四面钟盘 | **钟楼背后必须是海甸溪**（暖色阶梯驳岸+溪水倒影+对岸海甸岛），南侧长堤路与骑楼街口、西北角成组椰林 |
| **05** | **骑楼老街 Qilou Old Street** | `REBUILD_HIGH_CRAFT` | 多年代模块化南洋骑楼组件库（山花、柱廊、百叶窗、灰塑线脚、阳台、旧灰泥包浆、商铺匾额，绝不单一建筑复制粘贴） | 中山路步行街石板路面、遮阳骑楼内廊、沿街商铺生活道具与热带三角梅绿植 |

---

## 五、已知限制与待确认项

1. 本机尚未安装 `KTX-Software`（`toktx`），Homebrew Cask 中无同名包；目前优化管线启用 **WebP 纹理压缩 + Meshopt / Draco 几何压缩**，并保留 `gltf-transform etc1s/uastc` 的 KTX2 CLI 接口。
2. `8815/bundle/manifest.json` 记载的三地标 WGS84 锚点仅基于项目既有 `WORLDCRAFT` 相对水面高程基准（非测绘高程），模型内以 `Z = 0.0 m` 为平均海平面视觉基准。
3. 桥头观景电梯、两岸天际线建筑体块与植被精确单株点位属**基于文字/影像特征的合理重建（inferred/approximated）**，已在验收报告中逐项标记。
