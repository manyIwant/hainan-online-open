# 网上海口 · HAIKOU ONLINE

把现实中的海南变成一个可以自由探索、生活，并由海南人共同创造的游戏世界。

本仓库是私有的正式团队开发空间。保留独立 Git 历史，不包含旧学习包。第三方数据和资产遵循各自的授权，不统一再授权。

## 当前开发基线

- `aurora/`：独立运行的 Aurora 引擎、1.05 km² 海口场景、车队、人物和基本驾驶步行玩法。
- `aurora/rebirth/`：下一代人物运动核心和 Blender 生产脚本（未集成运行时；概念模型与原始动捕待审核）。
- `assets/polyhaven-icons/`：六套 CC0 PBR 材质（30 张贴图，含校验清单）。
- `project-icons-claude/materials/applied/`：世纪大桥、天空之山、钟楼的近期原创模型、可编辑源工程及材质回执；尚未接入独立 Aurora。

## 本地开发

需要 Node.js 22 或更新版本及 Python 3。

```sh
cd aurora
npm ci --ignore-scripts
npm --prefix app/independence ci --ignore-scripts
npm run serve -- 4785
```

打开 http://127.0.0.1:4785/app/independence/index.html 。

```sh
npm test
python3 app/independence/verify.py
node --test rebirth/motion/tests/core.test.mjs
```

## 大范围海口城市预览

依赖安装完成后，在 `aurora/` 运行：

```sh
npm run city
```

- 驾驶与自由步行：http://127.0.0.1:4790/app/independence/index.html?world=city
- 第一人称探索（支持快速前往四个方向的城区）：http://127.0.0.1:4790/app/index.html?world=city&backend=webgl

首次运行由已随仓库提供的源数据离线生成瓦片，无需旧仓库、旧客户端或网络数据下载。保留原始中心精细场景。详见 [城市源数据](aurora/city-sources/README.md) 与 [验收记录](docs/city-preview.md)。

## 迁移边界

当前仍不是 8812 完整客户端的逐项复现。新增城市开发预览约 32.768 × 32.768 km，外围建筑、路网和 DSM 为独立来源的近似场景；旧客户端及原始学习包未迁入。外围桥隧、精细建筑、交通、玩法和地面校准仍待接入。原始私有研究仓库不删除、不改写。

[贡献与资产准入](docs/CONTRIBUTING.zh.md) · [基线文件清单](docs/aurora-file-manifest.tsv) · [人物迁移记录](docs/rebirth-import.md) · [地标迁移记录](docs/icons-import.md)

城市预览新增三个原创地标机位（世纪大桥、天空之山、钟楼）；当前地标为视觉层，桥面可驶性和周边配准仍待完善。


### 8815 R3 原创协作预览

城市模式使用本项目 8815 R3 原创地标模型与 26 个原始机位；驾驶模式默认使用 Claude PROJECT MOTOR 的海岸轿车，可选 12 个原创车型。直接上下车，无出场过场。原始 R3 碰撞数据随源资产保存，但尚未适配当前独立碰撞系统。灯光与天气均由本项目 Aurora 运行时提供，不包含旧研究客户端。

### 8815 通用环境逻辑

城市预览已经接入获准复用的原始天气过渡模块与时钟/天体几何计算（见模块来源说明）。驾驶预览默认自动昼夜与天气，可在天气下拉框手动切换；步行模式可选天气或启用昼夜循环。绘制层目前仍是 Aurora，保留并应用 8815 的团队自有 LUMEN 光照修正，不是完整的原渲染器移植。

8815 LUMEN 的太阳/月亮、物理散射、照度、曝光与大气染色原始实现已经接入预览并完成实际浏览器回归。
