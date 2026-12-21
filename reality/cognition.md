# PROJECT REALITY × PROJECT COGNITION

物理事实只读。协作者从现成的 `hainan-city-data/1.0` 开放区包和同版 8815 行序表生成 `haikou-world-v1` 交换视图。认知程序消费这个视图，将活动、用途、需求等作为限时模拟事件返回。事件不会改写来源记录、瓦片、人员、碰撞或道路通行权。启动游戏无需安装这些离线工具。

## 复现

准备与城市修订 `648759104e4518b8` 配套的海口组数据。将 `HAIKOU_BUILD` 设为外部 `haikou-online/build`，其中包括 `real-shell/city/{index.bin.gz,appearance/layout.json.gz}`、`packs/sources-haikou.json` 和 `packs/open/haikou`。将 `GENESIS_OUTPUT` 指向本次启动 8815 时设置并已生成三区产物的目录。两者均在 Git 工作树外。

在仓库根目录执行。下面使用独立虚拟环境。已验证 Python 3.12、Node 24 和列出的包版本。转换仅需 pyproj 和 Shapely。jsonschema 用于对照外部契约。

```sh
: "${HAIKOU_BUILD:?请设置外部海口数据构建目录}"
: "${GENESIS_OUTPUT:?请设置本次 Genesis 导出目录}"
OUT="$(mktemp -d)"
python3.12 -m venv "$OUT/venv"
PY="$OUT/venv/bin/python"
"$PY" -m pip install pyproj==3.7.2 shapely==2.1.2 jsonschema==4.25.1
export HAIKOU_BUILD GENESIS_OUTPUT
"$PY" -B reality/cognition.py --build "$HAIKOU_BUILD" --compiled "$GENESIS_OUTPUT" --out "$OUT/all"
"$PY" -B reality/cognition.py --build "$HAIKOU_BUILD" --compiled "$GENESIS_OUTPUT" --owner=-4_3 --out "$OUT/fucheng"
export REALITY_SNAPSHOT="$OUT/all/world.json"
"$PY" -B reality/test_cognition.py -v
node --test reality/test_cognition.mjs
```

若团队的独立 Cognition SDK 已在本机，将 `COGNITION_ROOT` 设为含 `schema` 和 `src` 的 SDK 根目录。以下测试会使用该团队模块，执行真实 `WorldModel.applySnapshot`。上面的基础命令在缺少 SDK 时会明确跳过对应两项测试。

```sh
: "${COGNITION_ROOT:?请设置已审阅的 Cognition SDK 目录}"
export COGNITION_SCHEMA="$COGNITION_ROOT/schema/haikou-world-v1.json"
export COGNITION_MODEL="$COGNITION_ROOT/src/world-model.mjs"
"$PY" -B reality/test_cognition.py -v
node --test reality/test_cognition.mjs
```

导出的 `world.json` 与 `summary.json` 保存在本机。用 `--owner=-6_-4` 或 `--owner=-8_-3` 选择其他实验片区。多次指定可合并多个片区。相同输入与参数重复构建时内容稳定。额外导入同一份快照会增加 WorldModel 内部 revision，更新时请按快照哈希去重。局部快照只含被选中的原生行，须在独立的派生视图内载入，覆盖全量视图会丢失跨片路段的其他行号。

## 坐标与身份

- `geometry` 保留开放包 EPSG:32649 东向、北向米坐标。原生行从分米还原到 X 东、Z 南的局部米坐标，用 Genesis 的 `lonlat` 还原到 WGS84，经 `always_xy` 转回 UTM 49N。入口点采用负数向下取整，栅栏按线与原生格相交判断。保留完整跨界源线及节点，`inPilot` 标记节点是否在选定范围内。GCJ-02、BD-09 和其他受限源不进这一交换层。
- 每个实体的 `id` 等于 `stableId('haikou', type, properties.sourceKey)`。原始 `osm:w…`、`osm:n…` 和 `globfp:…` 保留命名空间。源分件由 `properties.layer` 区分，视图不复制地产权属或私人住户信息。来源表、分层 HEAD 摘要、对象内容、行序表、三区几何摘要和 Genesis 交付摘要都需匹配。版本变更时先重新核验，禁止仅按最近几何重绑。
- `properties.nativeRows` 是原生渲染行的零起点地址。每项含 `owner`、`table` 和 `row`。表 `b` 与 `r` 通过 `appearance/layout.json.gz` 的固定行序绑定。街道另验 `ri` 和 `rp`。表 `c` 仅对带来源 ID 的院落边界建立映射。源道路可对应许多渲染段。渲染高度、道路名义宽度、人行道宽度单列于行元数据，不能用来回填实测属性。
- `road.properties.nodeIds` 和关系 `next_on_way` 保留原 OSM 节点顺序。共用节点按源 ID 合并，坐标冲突会拒收。几何相交不自动建立通道。单行、道路层、桥隧、通行限制留在源属性中。相邻关系表达源折线拓扑，未作转向许可或可行驶认证。
- 入口、门和实体障碍分为 `entrance`、`gate`、`barrier`。地块边缘或道路近邻不会推断出门。通行、遮雨和楼体公共入口等缺口列在 `properties.unknown`。建筑轮廓面积按投影面计算。低置信量、私域及个人信息不会自动晋升为核验事实。

| 数据契约层级 | Cognition 状态 | REALITY 等级 |
|---|---|---|
| E5 实测或已核官方信息 | verified | A |
| E4 可追溯公开描绘 | public_record | B |
| E3 遥感或模型 | estimate | C |
| E2 跨字段计算、E1 推断 | inference | D |
| E0 占位 | design | D |

保留 `fieldEvidence` 的原始等级与几何来源。未校准的证据等级不转成数值概率。OSM 编辑时间不充当拍摄日期。证据状态不会自动改变授权级别。

## 反向事件

`createEventView(snapshot)` 接收导出器原始快照，保留 `bindingId` 与原生行地址。SDK 的 `world.snapshot()` 仅含标准字段，不保留这些附加的顶层映射。一个模拟会话使用同一个整数时钟，事件从生效时刻开始顺序投递。每个实体、每个事件种类分别从修订 1 递增。重复的上一条事件幂等，过期、跳号、早于前一条的时钟、非法字段、错版绑定和未知实体均不会成为有效的当前状态。区间为 `[tick, until)`，只缓存各类最新状态，不作历史回放或未来调度。

```js
import { createEventView } from './reality/cognition-events.mjs'
const view = createEventView(snapshot)
const road = snapshot.entities.find(e => e.type === 'road')
view.receive({
  schema: 'hainan.cognition.event.v1',
  bindingId: snapshot.bindingId, entityId: road.id, kind: 'roadState',
  revision: 1, tick: 10, until: 30, value: { status: 'delayed' }
})
const activeRows = view.active(12, road.properties.nativeRows[0].owner)
```

| 事件 | 输入范围 |
|---|---|
| buildingUse | 建筑用途枚举，允许 unknown |
| activity | 当前活动类别，允许 unknown |
| demand | 匿名汇总人数，非负安全整数 |
| functionalLink | 已知实体间的服务、供应、访问或目的地关系 |
| roadState | 模拟道路状态 closed、delayed 或 clear |

这些事件只产生标记为 simulation 的行级决策。未接管真实驾驶、实时 NPC 行为或碰撞。近邻查询使用 WorldModel 原有外包框索引，须再作精确几何和通行审查才能用于导航。

## 实测记录

2026-12-20，三个试验块完整快照经外部 Draft 2020-12 Schema 和团队 WorldModel 验证，Python 7 项、Node 4 项全部通过。来源版本和行号重复生成两次，快照及摘要逐字节相同。SDK 模块 SHA-256 为 `2c7148526e70baa9bebdf458c549ba02d780c51c357e3e3a2346f5c593ba461c`。采用 8815 修订 `648759104e4518b8`。快照哈希以本轮 `summary.json` 为准，局部步道或围栏变化会改变绑定。

共导入 5,173 个逻辑实体、4,217 对有序节点相邻关系。满量空模型导入后 revision 为 9,390。865 条建筑行由 815 个 GloBFP 候选、49 个 OSM 建筑、1 个 OSM 建筑分件组成。649 条路段绑定 190 条源道路，跨界源线展开后含 4,114 个唯一节点，1,541 个位于三区内。四个区的开放包有 141 条入口和 46 条门记录，三个实验块内均无此类记录，只有 2 条栅栏和 2 处花箱障碍。单独以区外真实入口测试了未知通行状态，未将其加入实验区。

| 原生瓦片 | 建筑行 | 路段行 | 建筑外环偏差 P95 米 | 路段端点偏差 P95 米 |
|---|---:|---:|---:|---:|
| 府城 -4_3 | 535 | 59 | 0.1294 | 0.1534 |
| 海甸 -6_-4 | 241 | 293 | 0.1282 | 0.1698 |
| 大桥 -8_-3 | 89 | 297 | 0.1283 | 0.1351 |

建筑用同 ID 外环之间的离散 Hausdorff 距离，多面取对应外环。道路按每行两个端点到对应源折线的距离最大值计，分位取最近秩。超过本轮 0.8 米保守转换检查阈值的记录拒收。仅衡量同源压缩和投影误差，不能证明现场绝对位置。

## 来源和隔离

只读取开放频道已核验的 OSM 和 GloBFP 来源。保留原始来源表中的署名、许可和限制。地图 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。建筑候选来自 [Che 等的 3D-GloBFP](https://doi.org/10.5281/zenodo.15487037)，CC BY 4.0。公开包登记的 DOI 与 Atlas 分片登记分别保留，参考 [Genesis 来源](../genesis/docs/sources.md)。输出包含筛选、几何转换和索引等派生数据，分发前需复核各项义务。Git 只保存工具、契约与汇总，不上传运算输入、地理快照、商业地图、外部 SDK 或研究历史。
