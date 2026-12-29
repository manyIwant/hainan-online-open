# 从地理证据到 8815 的城市生产链

## 证据范围

本地复核对象包括 0.8.63 学习包、工具链、研究档案、已签名 8814 与开发增量 8815。本文用三类证据标注边界。

- **客户端实证**来自实际交付表、解压数据与 JS 调用。函数短名只针对下列版本，不能作为长期 API。
- **团队实现**来自私有研究档案中的可执行代码。档案提交标识仅供有权限的开发者定位，本文未携带原仓库对象。相邻实验分支与实际二进制可能存在差异。
- **未确认**包括原作者的服务器端 ETL、人工测绘精度、每栋建筑的测量凭证和完整编辑历史。交付包可以证明客户端怎样读、怎样画，不能据此声称拿到了原作者从航片提取轮廓的源程序。不要把团队重建脚本署名给原作者。

## 技术地图

```mermaid
flowchart TD
  S[OSM / GloBFP / DEM / 人工记录] --> X[原作者离线生产环节，源码不完整]
  X --> N[原城发布数据，仅研究]
  S --> A[海口 Atlas 与 Reality 证据层]
  A --> I[hocity 导入、坐标转换、图层与证据]
  I --> G[real_shell 几何、道路断面、地形]
  G --> L[street_realism 围合、设施、生活层]
  G --> P[reality7_styles 建筑外观]
  G --> D[海口交付表与校验]
  L --> D
  P --> D
  D --> R[8815 与 R6 动态挂载]
  R --> Q[createCityWorld 需求、预算、缓存]
  Q --> W[tile.worker 解码、裁剪、地形采样、生成网格]
  W --> B[渲染、碰撞与实例批次]
  R --> M[R6 地标模型、碰撞与局部环境]
  M --> B
```

## 校验入口与坐标

1. 读取外部开发包的 `dev-overlay.json`，以 `changes[].path` 和 `after[0]` 定位变更后的 blob，其他对象继承签名底包。实际服务由外部 `dev_delta.py` 的 `install`、`resource`、`serve` 负责。应用层按 `assets/delivery-index-a4d5994c55cc8c8a117e94e3.js` 的 `publicAssets[相对路径] = [SHA256, 字节数]` 查找 `assets/public/<sha>/<路径>`。R6 经 `8815/mount_water.py:build_mount` 和 `mount_material.py:build_material_routes` 再改写部分交付项，端到端检验需复读 HTTP 响应。保留原 collisionDelivery，并核对受影响的碰撞数据，不能只改视觉网格。
2. **同名异城**。本机 8814 的扁平 `game/city/index.bin.gz` 实读原点 (108.385, 22.81135)，修订 a9a8bc839bce48f2。8815 按交付表读取的海口修订为 648759104e4518b8，原点 (110.39199951510668, 20.029393510835042)，2394 条瓦片索引，第三列累计 222583 条建筑统计。计数不等于独立产权建筑数。不要混用扁平目录，缺项应按数据层契约处理。字段有 gzip 魔数 1f 8b 时先解压，即使扩展名是 .json。解压后再识别 JSON、NCP1、TER1。
3. 团队档案 0a85281 的 `haikou-online/pipeline/real_shell.py:legacy_frame` 进入 `importer/hocity/crs.py:LegacyShellFrame`。经纬顺序 lon,lat，角度单位度。局部近似 M=6378137π/180，x=(lon−lon₀)M cos(lat₀π/180)，z=(lat₀−lat)M，均为米。不要把 EPSG:32649 的北向米直接当 z，也不要把其他互联网地图偏移坐标直接代入。以实际 index.origin 为准，避免按旧出生锚重新求原点。
4. 瓦片大小 1000 m，键为 floor(x/1000)_floor(z/1000)，负数不能截断。Worker `tile.worker-CLVxuCzz.js` 中查找 `H4(RL(t.tile,F))` 之后的 G、K，局部整数坐标除以 **10** 后加瓦片原点。旧研究笔记里的“厘米”不适用于此处。跨界外环可以含负数和超过 10000 的分米值，逐点夹紧会切断连续面。

## 海口数据进入生产层

下列路径前缀在 d8cf20e 为 `data/haikou/reality3/`，在 0a85281 为 `haikou-online/`。

| 阶段 | 可复查代码 | 行为及约束 |
|---|---|---|
| 原始资料组织 | d8cf20e 同级 buildings/globfp/fetch.py、process.py；reality3/buildings/build.py 的 main | 按 ID 排序、校验重复、构建 STRtree，核验与 GloBFP 的对应表。该批 OSM 快照断言 3961 栋主体和 253 个部件，绝非整城覆盖。POI 要严格位于唯一覆盖面内部，存在店铺点不等于整栋商业。 |
| 断面与植被证据 | roads/import_roads.py 的 load、green/build.py 的 select 与 add_info | 校验输入和 cross-sections.ndjson.gz 的哈希后联结。树点、树列和绿地分层，树桩不计树；施工绿化带暂缓；缺树种标 taxon_unknown。 |
| 入库与修订 | importer/hocity/adapters/dot_atlas.py、adapters/reality.py、ingest.py、sidecar.py 的 apply/read、export.py 的 infer | 按来源及城市关联几何、属性、证据与可发布范围。调试层可读不等于协作可分发。楼层推高按 3.0 m/层，车道推宽按 3.25 m/车道，仅是 export 的 E2 规则。 |
| 实壳与附属层 | pipeline/real_shell.py 的 build、fit_profiles、build_terrain；street_realism.py；reality7_styles.py 的 emit | 读取分层记录，输出 city/tiles、streets、styles、life、compounds、terrain 等。build_shell.py 的沿路散点、随机楼族属于早期占位实验，不能替代 real_shell。 |
| 资源挂载 | runtime/make_overlay.py、8815 的 launch_icons.py 及 bundle/runtime/entry.mjs | 交付表解析到解码器；普通建筑从参数生成，专项地标另加载 GLB、环境和碰撞。无证据表明每栋普通住宅先离线生成一份 GLB。 |

## 可执行规则与损失

### 建筑与外观

团队 `real_shell.py:build` 先检查候选代表点是否被 OSM 建筑覆盖。覆盖时保留 OSM 轮廓，可从首个有高度的候选借高；已经有部件的主体让位给部件。优先用已有高度及 export 推断，其次候选高度 E3，缺失时 E1 取 9 m。孤立候选同样可保留。代表点测试不能排除一切边缘重叠；部件 min_height 在这个导出器里被计数但忽略，桥下、架空和骑楼通道需独立核验。

外环经 simplify_ring（默认 0.3 m）和 ccw，小于 12 m² 或不足三点舍弃。归属按包围盒中心，非逐点切割。b 行为 [屋顶码, 高度分米, 保留位, 保留位, x0,z0,…]，高度上限 600 m。该代码只输外环，不能自动保留天井。楼层、用途、立面与几何应各自保留来源。不得把 9 m 反推成实测三层。

styles v2 的 b 每栋四个整数，另有 p、c 表。几何行序必须一致。reality7_styles._tile_fp 从 2166136261 起，对每行长度和整数逐一异或后乘 16777619，取低 32 位，八位十六进制。空块为 811c9dc5。实读 styles/index.json 的 dotOverlay 指向 d8cf20e，模式 module_and_palette_only，changed_rows 156957，changed_tiles 1761，mergedCoverage 0.707。此比例描述覆盖，不能作为立面真实准确率。特别是 -9_-6 的海口 tiles 和 appearance 都有空 b；街道有六条 ri，交付表无同键 styles 二进制。扁平同键样式 8933c9ac 属于不同城市，不能拿来消除 404。

### 道路、街廓与植被

- 团队 real_shell.CLASS 将 primary 默认映射到主干模板 3，四车道、步行 4.6 m、非机动车 2.5 m、分隔带 3 m；residential 默认模板 5、两车道、步行 3.2 m。service 和 footway 默认模板 6。以上为模板，绝非现场宽度。_rdp 用 0.6 m 容差，长段等分至每段不超过 200 m，以中点归块。r 行为 [模板,宽度分米,标志,x,z,相对高程,…]。单行标志 2，分幅涉及 64。分段后的 ri 可多次引用同一 OSM way，不能按 ID 删除重复段。图拓扑要保留共享节点、单向与桥隧层级，线在平面相交并不意味着可转向。
- 客户端 la 逐九整数读取 rp，依次为行索引、模板、车道数、步行宽度、非机动车宽度、分隔带侧、分隔带宽、磨损、标志。宽度分米，车道至少 1。标志低三位铺地，8 和 16 控制护栏，右移 5 取两位为中心线，128 和 256 决定中带与引道护栏。r7 尊重显式值，缺省巷道无中心线，其余四车道起双线，否则虚线。RL 按 junctions 过滤 jc、jp、jm、sg，后两者步长 7；H4 针对 gr 指定的带位 1 路段清位并归零高度。修正表跟行号绑定，改序需重建。
- fit_profiles 使用 25 m 网格。_fit_row 对推定不足的净宽按步道、自行车道、车道宽（3.4 降至 3.0 m）、非分幅中带、推定车道数、步行路宽依次尝试收窄。仍碰建筑写入 roadRowsStillTouching。不能把它报告为全城碰撞已解决。street_realism.deduplicate_dual_carriageways 用 50 m 格做反向平行配对，副轴 medianSide=-1 且 median=0，避免重复内侧设施。
- _classify_compound 跳过自然面、水体、开放区及面积小于 450 或大于 220 万 m² 的候选。住宅墙默认 2.2 m，校园 2.3 m，公园 1.15 m 且不封门。_nearest_road_point 默认搜 45 m。build_life_layer 以门口切向两侧 5.8 m 放花箱、长椅，7.5 m 加法向偏移放树，树与建筑包围盒留 1.5 m。另有 _hero_district_life_plans 人工定点层。life 树点与道路自动行道树要分开验收，不能从通用模型断言树种。
- 客户端 mV 在 (3,-2) 存在特殊水面替换，属于空间绑定的原城规则。应按城市与区域选择是否启用，不能把所有地名字符串全局替换。原生产端如何采集路口设施及逐处人工修正仍未确认。

### 地形、LOD 与缓存

real_shell.build_terrain 将有 400 m 边缘的客户端网格反算到米制投影，查 1 km DEM 数据块，采样缺值补 0，量化为有符号分米。海口实读 terrain-meta 为 3181×3254，20 m，minX=-28636.32、minZ=-7288.37，datumMeters=0，SRTM/GMTED 衍生，初始 pads 为空。缺测补零不可视作测量海平面。学习包 toolchain/ter1.py 的 Terrain 解码器区分 ENC_U8、ENC_RG16 和预测残差。旧 deep-terrain.py 的固定字节偏移猜测不能用来解当前图。Worker 根据 isFullElevation、heightAt、hasRelief 选择地面采样与附加高程；水面和道路跨块都要比较边界高程。

createCityWorld-BJFeWGPu.js 的 fA1 把网格范围、相机、角色、运动向量、速度和 near/far/mid 半径交给 WASM computeTileDemand；gA1 调 applyTileBudget。需求类别含 collision、predicted、view-near、view-far、view-mid。队列用等待时间修正 rank，BA1 持有字节预算和释放回调。tile.worker 按 near、mid、far 与地形条件构建数据，远树可用卡片，专项地标另有近远模型。局部包围盒和掩膜是几何生成期裁剪，不能等同所有对象逐帧开启视锥剔除。未从 JS 包装代码确认 WASM 的全部阈值或每帧真实显存占用。禁止把猜测半径写成固定引擎常量。

## 质量、可复现性与权利边界

对每个字段记录来源 ID、日期、原 CRS、转换、输入摘要、方法与许可。建议审查顺序为现场或权威可追溯值、原始标注、遥感候选、规则推断、占位、冲突待审。上文 E1/E2/E3 是旧实现标签，不代表统一的测量精度。几何经过编辑仍要保留其原始版本。按 ID 稳定排序、固定配置及投影版本、gzip 固定时间，抽查重复构建哈希。修改一个要素时先取新旧包围盒并集，再纳入附近道路、院落、裁剪、地形与 LOD 依赖。按差异更新几何、样式指纹、交付表及必要的碰撞索引。旧代码中基于枚举序号的种子遇到插入会漂移，新增规则宜以稳定源 ID 派生。

学习资料中的原城数据、原作美术和研究记录留在外部。通用运行代码按项目确认的私有授权使用。OSM 保留贡献者和 ODbL，GloBFP 保留数据版本、作者和许可，DEM 与材质各自核对来源。研究记录引用的原城 Mapzen Terrain、ambientCG 不自动成为海口数据来源。团队原创增量与第三方底图分开登记。仅当单项许可和用途明确时进入协作发布。
