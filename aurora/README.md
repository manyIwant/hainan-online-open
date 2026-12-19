# HAINAN ONLINE · PROJECT AURORA II (SUBSTANCE)

自主渲染引擎、高精度写实原创资产、多瓦片 1.05 km² 真实海口城区与开放世界物理基础（`experiment/project-aurora` 独立实验分支）。

## 快速启动本地预览

```bash
cd aurora
npm install
node tools/serve_aurora.mjs
```

启动后在浏览器访问 `http://127.0.0.1:4175/`（默认端口 `4173`，可通过 `node tools/serve_aurora.mjs 4175` 指定；支持 `?backend=auto|webgpu|webgl2` 与 `?ao=1|0` 切换 GTAO）。

### 交互控制
- **5 套海南天气/时段**：`清晨` / `正午` / `黄昏` / `夜晚` / `雨天`，支持连续 24h 时间滑块、降雨量滑块、**GTAO 环境光遮蔽开关**与自动昼夜循环。
- **5 个固定摄影机位**：钟楼滨海大道、**Dot 实拍机位对照（346.28° / 69.1 m）**、长堤路 Codex 车队与街景特写、中山路 3D 骑楼老街、1.05 km² 连续多瓦片俯瞰。
- **第一人称漫游（WASD）**：支持真实多边形建筑碰撞、**穿行骑楼柱廊避雨**、**登上钟楼石台阶**、连续扫掠 CCD 防穿墙与跨 16 块 256×256 m 瓦片异步无缝流式加载。
- **纯净截屏模式**：按 `H` 隐藏/恢复 HUD。

## 目录结构

```text
aurora/
├── app/                         # 独立预览客户端 (index.html, style.css, main.js)
├── engine/
│   ├── core/                    # WebGPU-auto/WebGL2 渲染器、GTAO、CSM 阴影、通道剖析、大气、海洋、雨天
│   ├── materials/               # 海南写实 PBR/背光透光/湿街 Shader (hainanPbr.js) + 原生 WebGPU TSL (tslMaterials.js)
│   ├── world/                   # GPU 实例化与 3 级 LOD (instancedAssetManager.js)、异步多瓦片流式 (tileStreamManager.js)、
│   │                            # 精确多边形/柱廊/台阶 CCD 物理 (collisionWorld.js)、Rapier3D 适配评估 (rapierAdapter.js)
│   └── interfaces/              # 六大开放世界运行时契约
├── pipeline/                    # 高精度英雄/植被 GLB 构建 (build_glb_assets.py) + 1.05 km² 多瓦片提取 (extract_world_tiles.py)
├── assets/
│   ├── glb/                     # 6 个 Aurora II 高精度原创 GLB（13.9k 面海口钟楼、羽状叶椰树、气生根榕树、双臂路灯）
│   ├── fleet/                   # 集成自 Codex assets/haikou-fleet 的 6 款 3 级 LOD 高精载具 + 5 款 Blender 街景套件
│   └── scenes/haikou-1km/       # 1.05 km² 16 瓦片真实海口城区 (world.aurora.json + tiles/tile_0_0..3_3)
├── docs/
│   ├── acceptance/aurora-ii/    # 9 张 1280×720 验收截图、benchmark-raw.json 与 haikou_roam_clip.mp4 漫游录像
│   ├── benchmark-report.md      # 分通道性能报告、WebGPU 5 阶段矩阵与 GitHub 截图画廊
│   ├── asset-provenance-licenses.md  # 资产来源、开源许可证台账与 Dot 实拍对照
│   ├── visual-style-guide.md    # 海南地域写实视觉规范
│   └── architecture-migration.md     # 工程隔离、迁移路线与零成本回滚指南
├── tools/                       # 独立本地 HTTP 预览服务 (serve_aurora.mjs)
└── tests/                       # 静态零耦合/GLB/TSL 校验 (test_aurora.py) + 独立 Chrome 验收与录像 (verify_aurora_ii_browser.py)
```

## 自动化测试与复现验收

```bash
# 1. 静态零耦合、29 个 GLB 二进制校验、1km² 多瓦片校验与 WebGPU TSL 编译测试
python3 -I aurora/tests/test_aurora.py

# 2. 独立无头 Chrome 视觉验收、GTAO ON/OFF 分通道剖析、多瓦片卸载、物理与漫游录像
python3 -u aurora/tests/verify_aurora_ii_browser.py

# 3. 确认原 haikou-online 基线与生产分支零破坏
python3 -I haikou-online/tests/test_phase01.py
```
