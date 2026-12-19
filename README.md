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

## 迁移边界

当前不是最新完整海口客户端。全城数据、更晚的完整运行时、原始动捕及校园资产须分模块核实来源、权限和独立运行依赖后再接入。原始私有研究仓库不删除、不改写。

[贡献与资产准入](docs/CONTRIBUTING.zh.md) · [基线文件清单](docs/aurora-file-manifest.tsv) · [人物迁移记录](docs/rebirth-import.md) · [地标迁移记录](docs/icons-import.md)
