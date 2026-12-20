# 空间约束引擎

`genesis/spatial.py` 是 8815 原生瓦片之上的统一空间占用层。它不替换 8815 渲染器、物理或碰撞交付，只在 Genesis 追加对象进入 `tile['t']` 前复用同一套世界米制坐标进行约束。

## 约束模型

- 建筑使用二维占地环和高度包络。
- 道路、人行道、护栏、路灯和设施使用带宽度的线走廊。
- 水域包括 `w` 与 `a` sidecar 中的 type `1` 环，桥梁可以显式跨水。
- 树木分别记录树干半径、树冠半径和根部间距。树干进入建筑、道路走廊或水域是错误。树冠边缘最多允许 2 米的浅层重叠并保留 warning，深层穿墙是错误。
- 可选地形函数检查物体基座是否低于地形。

`SpatialWorld` 使用 50 米网格 broad phase，扫描输出稳定排序的 `hainan.spatial-constraints.v1` 冲突记录。`repair()` 只移动或删除 `generated=True` 的对象，原生对象保持原位。移动采用固定 16 方向、0.5 米步长，并把无法放置的树点记录为 `drop`。`repair_tile_trees()` 将修复结果量化回 8815 的树点分米数组，原生树点三元组字节保持不变。

## 离线审计

```sh
python3 -m genesis.spatial_audit city/tiles/-6_-4.json
python3 -m genesis.spatial_audit city/tiles/-6_-4.json \
  --generated-start 241 --repair /tmp/haidian-spatial-proof.json
```

命令不会联网，也不会覆盖输入文件。`--repair` 输出扫描结果和自动修复 proof，可用于发布前审计与回归测试。

## 当前边界

地形采样由调用方提供，默认不假设 DEM 高程。桥梁是否可承载车辆仍由 8815 原生碰撞数据决定，本层只处理水域占用和几何走廊。自动修复只作用于 Genesis 本轮生成的植被，建筑、道路和原生树点的冲突保留为证据，不能以移动原生对象掩盖数据源问题。
