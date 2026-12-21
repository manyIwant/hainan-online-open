# 南宁城市生成机制研究

**阶段**：PROJECT REGENESIS / Phase 1

**研究对象**：本机保存的 Nanning Online 0.8.63 学习包和历史研究档案。研究对象不是海口 8815 客户端，也不是南宁服务端源码。

**研究结论**：目前可以复原南宁客户端可观测的数据链、资源组织、道路语义、地形采样、生活层和流式加载契约。原作者服务器端的 ETL、人工测绘编辑过程、私有后端协议和未随包交付的原始生产脚本仍不可见，因此报告不会把这些部分写成已确认事实。

## 文档索引

- [architecture.md](architecture.md) 生成架构图、证据等级和完整数据链
- [geodata.md](geodata.md) 地理数据、坐标变换、瓦片索引和来源登记
- [roads.md](roads.md) 道路几何、道路档案、路口语义和确定性道路陈设
- [buildings.md](buildings.md) 建筑足迹、高度、外观、院落、地标和生活层
- [vegetation.md](vegetation.md) 植被数据、树点约束和未确认的树种规则
- [terrain.md](terrain.md) TER1 高程、pads、插值、坡度和碰撞关系
- [tiles-lod.md](tiles-lod.md) 资源交付、瓦片边界、LOD、Worker、预加载和回收
- [haikou-diff.md](haikou-diff.md) 南宁原版与当前海口生成层的差异
- [reusable-modules.md](reusable-modules.md) 可独立复用的工程模块
- [non-reusable.md](non-reusable.md) 不能直接复用的部分及原因
- [evidence.md](evidence.md) 本地证据文件、复算命令、哈希和权限边界

## 研究输入

- `/Users/a11/Downloads/Nanning-Online-0.8.63-research`
- `/Users/a11/Documents/Hainan-Online/Nanning-Online-Study`
- 本仓库 `genesis/docs/original.md`、`genesis/docs/sources.md`、`genesis/docs/architecture.md`
- 本仓库 `genesis/` 与 `reality/` 的海口独立实现

原始学习包不复制进本仓库。报告只记录工程事实、统计结果和可独立实现的设计原则，遵守原资料 README 中关于源码、美术资产和研究记录的授权边界。
