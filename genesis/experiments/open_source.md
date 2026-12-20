# 道路基础设施研究 · 五个项目的取舍

针对基线 `7e3ca434a9475495bc6eb75a1f30f2982b950795`。本次查阅五个仓库的固定提交，逐件核对许可证、项目说明和相关源文件，见 [22 份文件的提交、路径和 SHA-256](sources.json)。没有安装这些引擎，也没有将其代码或资产并入项目。以下兼容性为接口评估，未在三片实景区运行第三方引擎。

## 结论

优先采用按里程定义纵断面、路口与区间分开建面、纵横断面分开验算的做法。地形、草地和接触查询应消费同一版路面，跨桥场景还需层级和上一帧所处路段。平面邻近不足以证明立交上下层相连。每次转码都需独立核对原生消费者实际输出。以下为研究建议，运行情况以原生实测报告为准。

|项目与固定提交|适合借鉴|无法直接替代的部分|
|---|---|---|
|[Autoware RoadGen](https://github.com/autowarefoundation/roadgen/blob/b3bf159afb9a60864b215bb924b9dd96aaf978b0/README.md) · `b3bf159afb`|道路中间模型、竖曲线、立交关系|原生瓦片和 Worker 适配|
|[Symbios Tensor](https://github.com/TheJanusStream/symbios-tensor/blob/67faa1bb7c4110d8809b5615ebaea934a94b07d2/README.md) · `67faa1bb7c`|先保路口和路面，再处理边坡与地块|针对既有路网的竖曲线约束|
|[CityGraph](https://github.com/boozegar/procedural-citygraph/blob/7d88cf1ddbeba4a100b32556bd1a55a6855074bb/README.md) · `7d88cf1ddb`|二维连通分量、断头路和街区诊断|桥隧、纵断面与轮胎接触|
|[CARLA OpenDRIVE](https://github.com/carla-simulator/carla/blob/3e446dd2bf03bcf1b21d934a46e8af2b42a5050b/README.md) · `3e446dd2bf`|按里程和车道求面，实测消费者的几何改写|原生游戏物理与渲染验证|
|[Procgen Maps](https://github.com/Beneking102/bene-proggen-maps/blob/f883ddb59eadcff319d3b28eee59da90d7c8c21f/README.md) · `f883ddb59e`|独立验证已生成网格和侵入|基于设计纵断面的路面求解|

## 1　Autoware RoadGen

[Apache 2.0](https://github.com/autowarefoundation/roadgen/blob/b3bf159afb9a60864b215bb924b9dd96aaf978b0/LICENSE)，另附 [NOTICE](https://github.com/autowarefoundation/roadgen/blob/b3bf159afb9a60864b215bb924b9dd96aaf978b0/NOTICE)。该项目用统一中间模型组织道路、车道、路口、地形与结构物。[纵断面实现](https://github.com/autowarefoundation/roadgen/blob/b3bf159afb9a60864b215bb924b9dd96aaf978b0/crates/roadgen-core/src/geometry/vertical.rs)按水平里程排列变坡点，用抛物线过渡相邻坡段，空间不足会缩短过渡。变坡点是两条坡线的交点，曲线未必经过它。测量锚点必须单独约束曲线值。

[路口和路面导出](https://github.com/autowarefoundation/roadgen/blob/b3bf159afb9a60864b215bb924b9dd96aaf978b0/README.md)使用带入口和出口切线的三次连接曲线，区分平面转向与竖向变化。横坡、路缘高差和局部起伏可独立表达。[桥隧和填挖设计](https://github.com/autowarefoundation/roadgen/blob/b3bf159afb9a60864b215bb924b9dd96aaf978b0/docs/highway-design.md)把结构所在区间、上跨下穿关系和地形折线分开。路堤仅连接触地部分，桥下保留地形，隧道保留覆土。可取其离线编译思路。Rust、Python 或 WebAssembly 能生成交换文件，仍需另行验证原生端的采样、量化和截断。

## 2　Symbios Tensor

[MIT](https://github.com/TheJanusStream/symbios-tensor/blob/67faa1bb7c4110d8809b5615ebaea934a94b07d2/LICENSE)。[张量场生成流程](https://github.com/TheJanusStream/symbios-tensor/blob/67faa1bb7c4110d8809b5615ebaea934a94b07d2/README.md)按等高线与地势梯度设定方向，中点法双向追踪，以空间索引吸附和拆边形成路口。[图整理实现](https://github.com/TheJanusStream/symbios-tensor/blob/67faa1bb7c4110d8809b5615ebaea934a94b07d2/src/rationalize.rs)按方向识别主通路，简化折线并圆顺弯道。节点高程先经拉普拉斯平滑再限坡，邻点限坡没有给出连续曲率保证。现状 OSM 路网只借用候选搜索与诊断，禁用自动补路。

[地形实现](https://github.com/TheJanusStream/symbios-tensor/blob/67faa1bb7c4110d8809b5615ebaea934a94b07d2/src/carve.rs)按路口、区间核心、边坡的顺序改写高度场，用路面掩码阻止建筑平整再次覆盖。道路网格使用路口多边形和区间带状面。其 Rust 网格缓冲可作为离线概念参考。单值地形无法同时存储桥面与下层地面，平坦路口也不能替代有横坡的共面拼接。

## 3　CityGraph

这里按名称及道路用途匹配 boozegar 的 procedural-citygraph。[MIT](https://github.com/boozegar/procedural-citygraph/blob/7d88cf1ddbeba4a100b32556bd1a55a6855074bb/LICENSE)。[拓扑生成器](https://github.com/boozegar/procedural-citygraph/blob/7d88cf1ddbeba4a100b32556bd1a55a6855074bb/src/citygraph/generator.py)从候选道路逐步扩展，经网络分析反馈调整，再由拆分后的无向边提取闭合街区。[项目范围](https://github.com/boozegar/procedural-citygraph/blob/7d88cf1ddbeba4a100b32556bd1a55a6855074bb/README.md)包含道路等级、车行带、人行道、交叉口及尽端元数据。障碍和方向场属于二维规划输入，未见连续纵断面、三维路口或地形填挖模型。

Python 离线导出 JSON、GeoJSON 或 SVG 可用于复查孤立边、环路和伪街区。真实路网必须先分层再构造平面图，封闭街区、补齐断头路或强制连通都不能作为改写原始数据的理由。

## 4　CARLA 与 ASAM OpenDRIVE

[CARLA 专用代码 MIT](https://github.com/carla-simulator/carla/blob/3e446dd2bf03bcf1b21d934a46e8af2b42a5050b/LICENSE)。[发行说明](https://github.com/carla-simulator/carla/blob/3e446dd2bf03bcf1b21d934a46e8af2b42a5050b/README.md)另列 CARLA 专有资产采用 CC BY，Unreal Engine 和第三方组件有各自条款。[ASAM OpenDRIVE 1.9.0 声明](https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.9.0/specification/)允许使用和分发该标准，版权归 ASAM，不能把标准条款扩展到模拟器、资产或任意地图文件。

[ASAM 路网模型](https://www.asam.net/standards/detail/opendrive/)围绕参考线表达平面、纵断面、横向轮廓、车道及路口连接。沿参考线以局部里程求分段高程，车道和附件再按横向偏距与曲面法向确定位置。路口需记录进口、连接道路和车道对应关系，同层共节点是接缝约束，不能替代整片路口的三角面。

[锁定版本的网格生成说明](https://github.com/carla-simulator/carla/blob/3e446dd2bf03bcf1b21d934a46e8af2b42a5050b/Docs/core_opendrive.md)与[解析器](https://github.com/carla-simulator/carla/blob/3e446dd2bf03bcf1b21d934a46e8af2b42a5050b/LibCarla/source/carla/opendrive/parser/ProfilesParser.cpp)表明，纵断面和横断面 shape 可到达网格，超高与 crossfall 未生效。路口平滑与加宽可能修改设计，人行道采用固定高度。地面向路外延伸，路面分块，行人导航、碰撞和可见性分开。可借鉴导出后再验证的流程。8815 没有经过验证的 XODR 直读路径，无法据此宣称引擎兼容。

## 5　Procgen Maps

按同名 Blender 插件目录 procgen_maps 识别为 Beneking102/bene-proggen-maps。[插件作者声明 GPL-3.0-or-later](https://github.com/Beneking102/bene-proggen-maps/blob/f883ddb59eadcff319d3b28eee59da90d7c8c21f/LICENSE)。[道路生成器](https://github.com/Beneking102/bene-proggen-maps/blob/f883ddb59eadcff319d3b28eee59da90d7c8c21f/procgen_maps/generators/city/streets.py)组织街道图、路口扇面、带状路面、路缘和步道拐角。项目按地形取高并固定抬升 0.05 米，还会压低道路下地形。此策略不能处理桥下空间或纵断面约束，本轮排除。

[校验实现](https://github.com/Beneking102/bene-proggen-maps/blob/f883ddb59eadcff319d3b28eee59da90d7c8c21f/procgen_maps/validation.py)对街道几何建立层次包围盒，按地形顶点向下求交，检查地形高于路面的程度。该方法会漏掉顶点之间的面内相交，最高命中也可能跳到桥面。应按层筛选并补查三角形边界和内部。[导出说明](https://github.com/Beneking102/bene-proggen-maps/blob/f883ddb59eadcff319d3b28eee59da90d7c8c21f/README.md)支持 glTF 碰撞几何等离线产物，Blender API 无法直接在浏览器 Worker 内运行。

## 8815 验证建议

基线 genesis/road_geometry.py 的 build_profile_sidecars 按原行已有顶点编码相对地形的分米偏移。若仅有首尾两点，平地上同为零端点的水平线与中段凸起的竖曲线会产生相同的 n。单独 n 不能无损携带曲线、断面、层级及路口面。基线编码器还把首点外的每个点都按行尾坐标取样，多点行需逐顶点复核。原生消费者的实际行为由本地 Worker A/B 确认。

1. 府城按层建立路口约束，分别比较中心、进口边界和三角面内部高差。另列不应连接的近邻。
2. 海甸岛用同一条跨瓦片路段分别从两侧解码，在相同世界坐标核验高程、坡度、断面和草地实例。缺少对端单独计数。
3. 世纪大桥同时检查桥面、下层地面及两端接坡，桥下净空和真悬空分开统计。轮胎与人物沿连续路径选层，过渡只允许发生在已确认的通行连接。
4. 先核对设计面与编码回读，再核对实际 Worker 顶点、地形和碰撞。分米舍入产生的顶点量化误差上限在无溢出且 DEM 相同时为 0.05 米，这个界不适用于区间内部或运行时重采样。以上方法不构成三片实机验收结论。
