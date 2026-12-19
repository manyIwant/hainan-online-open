# Project Aurora II (SUBSTANCE) · 资产来源、开源许可证台账与实拍对照说明

> **合规红线**：Project Aurora 全套代码、Shader、纹理、模型与数据均采用许可清晰的自主原创或开放许可来源，**零复制、零引用任何未经授权的旧版学习包源码、Shader、纹理或模型**（由 `aurora/tests/test_aurora.py::test_zero_legacy_coupling_in_aurora_runtime` 持续门禁校验）。

---

## 1. 3D 资产来源与许可证台账（共 29 个二进制 `.glb` 文件）

### A. 集成自 Codex `origin/assets/haikou-fleet`（提交 `7029620`）的高精度 Blender 原创资产（23 个 `.glb`）

全部原样集成至 `aurora/assets/fleet/`，未作低质量重复建模，遵循仓库 **MIT License**：

| 资产 ID | 文件路径（3 级 LOD Meshopt / 街景 GLB） | 近/中/远三角面 | 来源说明 | 许可 |
| --- | --- | --- | --- | --- |
| `fleet_taxi` | `aurora/assets/fleet/taxi/taxi{.mid,.far}.meshopt.glb` | `89,096 / 30,809 / 19,496` | Codex 原创海口金色沙滩巡游出租 | MIT |
| `fleet_family` | `aurora/assets/fleet/family/family{.mid,.far}.meshopt.glb` | `78,428 / 27,490 / 17,640` | Codex 原创雾蓝微型家用车 | MIT |
| `fleet_shuttle` | `aurora/assets/fleet/shuttle/shuttle{.mid,.far}.meshopt.glb` | `87,340 / 24,201 / 12,300` | Codex 原创海口 8 米级纯电公交（参考 Dot batch05 涂装线索） | MIT |
| `fleet_scooter` | `aurora/assets/fleet/scooter/scooter{.mid,.far}.meshopt.glb` | `35,688 / 8,942 / 4,108` | Codex 原创踏板通勤电动车 | MIT |
| `fleet_delivery` | `aurora/assets/fleet/delivery/delivery{.mid,.far}.meshopt.glb` | `87,768 / 20,631 / 9,072` | Codex 原创椰城配送三轮 | MIT |
| `fleet_haifu` | `aurora/assets/fleet/haifu/haifu{.mid,.far}.meshopt.glb` | `56,852 / 13,366 / 5,864` | Codex 原创海府路 1988 三脚猫边斗摩托 | MIT |
| `street_shelter` | `aurora/assets/fleet/street/shelter.glb` | `21,652` | Codex 原创海口智能公交候车亭（参考 Dot street-assets.json） | MIT |
| `street_tea` | `aurora/assets/fleet/street/tea.glb` | `20,856` | Codex 原创老爸茶低桌、竹椅与茶具 | MIT |
| `street_coconut` | `aurora/assets/fleet/street/coconut.glb` | `21,028` | Codex 原创海口路边椰子摊 | MIT |
| `street_shade` | `aurora/assets/fleet/street/shade.glb` | `1,952` | Codex 原创遮阳伞与小凳 | MIT |
| `street_utility` | `aurora/assets/fleet/street/utility.glb` | `5,392` | Codex 原创分类垃圾桶、单车架与路桩 | MIT |

### B. Aurora II 原创高精度重建资产（`aurora/assets/glb/`，6 个 `.glb`，MIT License）

由 [build_glb_assets.py](../pipeline/build_glb_assets.py) 原创生成，全面替换第一阶段低精度占位模型：

| 资产 ID | 文件路径 | 三角面数 | 参考依据与细节 | 许可 |
| --- | --- | ---: | --- | --- |
| `haikou_clock_tower` | `aurora/assets/glb/haikou_clock_tower.glb` | `13,982` | 严格依据 Dot `batch04/landmark-references.json`（27.3 m、6 层、27.56 m² 塔基、四段竖列尖拱窗+木格棂、突出腰线与齿饰、4×2.0 m 背光钟盘与立体刻度指针、三角山墙、四坡肋条尖顶与铜刹） | MIT |
| `coconut_palm` | `aurora/assets/glb/coconut_palm_lod{0,1}.glb` | `5,114 / 1,412` | 弯曲环纹树干、根基纤维脊、椰果簇、18 支拱形羽状复叶及独立 V 折小叶片 | MIT |
| `banyan_tree` | `aurora/assets/glb/banyan_tree_lod{0,1}.glb` | `4,763 / 1,800` | 6 道板状根、扭曲主次枝干、25 条垂悬气生根与多层透空有机叶簇冠层 | MIT |
| `street_lamp_classic` | `aurora/assets/glb/street_lamp_classic.glb` | `1,086` | 海口长堤路滨水铸铁双臂卷草纹路灯与六角暖光灯笼 | MIT |

---

## 2. 城市地理与开源引擎依赖台账

| 组件 / 数据源 | 版本 / 提交 | 许可协议 | 用途 |
| --- | --- | --- | --- |
| `three`（含 `WebGPURenderer`、`TSL`、`MeshoptDecoder`、`GTAOPass`、`CSM`） | `0.172.0` | **MIT** | 渲染引擎底层、Meshopt 解码、阴影与后期 |
| OpenStreetMap（龙华区/美兰区道路、建筑、院落、水系） | Dot Atlas 快照 | **ODbL 1.0** | `© OpenStreetMap contributors`，1.05 km² 路网与建筑轮廓 |
| 3D-GloBFP 建筑足迹与高度 | Dot Atlas 快照 | **CC BY 4.0** | 补充海口老城区高密度建筑群与真实高度 |
| Dot Reality VII / VIII 立面色板与地标配准库 | `22978f1` / `d8cf20e` | **团队自有成果** | 骑楼色板、钟楼 4 角度观察说明与摄影坐标配准 |
| Copernicus DEM / ESA WorldCover | Dot Atlas 快照 | **Free License / CC BY 4.0** | 海岸高程趋势与地表校准 |
| `@dimforge/rapier3d-compat`（Phase III 物理评估） | 评估报告见 `rapierAdapter.js` | **Apache-2.0** | 推荐作为 Phase III 载具悬挂与第三人称角色控制器物理内核 |

---

## 3. 真实摄影与游戏固定机位对照说明（Dot `clock-registration.json`）

遵循 Dot 的 `reuseInThisPack: false` 版权规范，本仓库**不复制任何 Wikimedia Commons 原始摄影图像**，而是严格按照 `data/haikou/reality8-visual/batch04/clock-registration.json` 的实测摄影机位建立 1:1 游戏固定机位对照：

- **实拍参考（Photo 01，Author: JULIANISME, 2026-01-19, CC BY-SA 4.0）**：
  - 实拍机位坐标：`[110.337381, 20.046003]`（对应 Aurora 局部坐标 `[-52.36, -43.96]`）
  - 实拍真方位角：`346.28°`（偏北微西），距钟楼中心 `69.1 m`
  - 实拍观察要素：隔长堤路车行道远望完整钟楼剪影、红砖浅缝塔身、四段竖列尖拱窗、下部拱门、上部 2 m 钟面与三角山墙、前方铺装广场与热带椰林。
- **游戏对照渲染**：见 [03_dot_clock_photo_match.png](acceptance/aurora-ii/screenshots/03_dot_clock_photo_match.png)（预设机位 `dot_clock_photo_match`），完整复现隔长堤路（含行驶中的海口巡游出租车、8 米纯电公交、双臂路灯、智能公交候车亭与花岗岩广场）正面仰望 27.3 m 海口钟楼的真实空间尺度与透视关系。
