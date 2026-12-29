# 地形与空间约束机制

## TER1 高程栅格

本地 `deep-terrain.py` 对 `city/terrain.bin.gz` 的实测结果如下：

- magic `TER1`
- 2083 × 1871 个格点
- 20 m 栅格
- 头部 566 字节
- 数据范围约 X -22791..18869、Z -13575..23845
- p50 约 4 m、p99 约 38 m、最大值约 249 m
- 零值约占 16.4%，包含水面和未覆盖区

`terrain-meta.bin.gz` 声明 `encoding: rg16-decimetres` 和 `datumMeters: 103`。运行模块 `Terrain-l67Rsm7c.js` 对完整高程使用 Int16 数据，双线性插值后乘 0.1。高程查询越界在非完整栅格模式返回 0，不能把越界 0 当作海平面实测。

## pads 场地平整

terrain-meta 实测有 1,257 个 pads，总面积约 14.7 km²。每个 pad 至少有 ring、height、blend 和 group。典型组包括邕江岸线、学校运动场、CBD 建筑、南湖公园、隧道沟槽、车站、体育场和机场。

运行模块会把 pads 分为内部替换和边缘过渡两类，在 256 m 空间单元建立缓存，按组计算权重，再与基础地形混合。`blend` 是边缘过渡宽度，不是道路宽度。由此可确认原版不是把所有道路机械地压成水平面，而是用少量场地工程修正覆盖基础地形。

## 道路、地形和碰撞的关系

碰撞打包模块把 colliders、decks、roadCells、apronCells 和 surface triangles 分层传输。道路段包含端点、半宽、步行参数和 lift。地形模块提供 `heightAt` 和 `slopeAt`，道路生成、桥面、地面和碰撞可以共享这些查询。

本研究能确认的是数据分层和接口关系，不能确认每个道路段采用的实际工程纵坡曲线。海口道路修复需要补一层明确的道路纵向剖面和断面所有权，不能只调用 `heightAt` 逐点贴地。
