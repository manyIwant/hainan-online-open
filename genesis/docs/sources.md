# 海口地理数据登记与原生瓦片对照

## 复算

在仓库根目录使用 Python 3.9+，指定本机已有 Reality Atlas 和已验证的 8815 目录。原始数据、分层结果和回执均保存在仓库外。示例目录后缀须按实际位置设置。

```sh
ATLAS="$HOME/Downloads/Haikou-ANG-45c7bf0-local/atlas/data/haikou"
PREVIEW="$HOME/Downloads/Hainan-8815-Preview.CQyzXr"
OUT="$(mktemp -d)"
python3 -B genesis/ingest.py --root "$ATLAS" --out "$OUT" --tiles -4_3 -6_-4 -8_-3
python3 -B genesis/compare_atlas.py --preview "$PREVIEW" --folder "$OUT"
```

若没有 Atlas 快照，先向数据负责人取得与下表同批的 `provenance/osm-control.json`、`buildings/{globfp,osm}`、`roads/osm` 及 `reality3/roads/{audit.json,cross-sections.ndjson.gz}`。最新公开下载可能比固定快照新，不可直接当作该批输入。导入器从已分区的 GeoJSON / GeoJSONL 开始，不解码 PBF 和 SHP。上游 Atlas 的 `buildings/globfp/process.py` 以 SHX 记录和外包框筛选，再按边界相交保留整栋。`reality3/roads/build.py` 计算横断面侧表，`import_roads.py` 给出版本关联规范。

### 数据契约

`sources.json` 记录输入及输出 SHA-256。导入时校验 GloBFP 分片、OSM 道路、横断面哈希和道路版本。建筑源 ID 去重，去掉相邻重复点及末尾闭合点，保留孔洞和多面分件。坐标只接受 WGS84 经度在前。参照 8815 R6 的 `bundle/runtime/core.mjs`，原点 (110.39199951510668, 20.029393510835042)，D = 6378137 × π / 180，X = (经度 − 原点经度) × D × cos(原点纬度)，Z = (原点纬度 − 纬度) × D。X 向东、Z 向南，单位米。原生键为 floor(X/1000)_floor(Z/1000)，负数不可向零截断。使用交付索引解析资源哈希，禁止直接用未覆盖的裸 city/index。

每个 `i_j.json` 是完整几何外包框相交的空间索引，不裁剪跨界几何。跨瓦片统计要按图层、ID 和 part 去重，宽相检索可能包含实际不相交的记录。只改写有变化的输出。为保证长边跨区不丢失，重建索引时仍扫描源分片。`buildings` 为模型足迹和 height_m，`osm_buildings` 单列带 tags 的 OSM 面，`roads` 保留折线、节点、版本、tags、width_m 与 width_basis。道路层保留原节点顺序，不能根据相交就为跨线桥新增路口。各层不自动并库或复制楼高。

## 数据来源与证据等级

A级为已核实的实测或竣工资料，B 级为可追溯的图绘矢量或影像判读，C 级为模型或统计推断，D 级为场景假设。不同字段分别评级。没有 A 级信息时，不得将层间拟合度写成绝对准确率。

| 来源与入口 | 时间、尺度及证据 | 本次使用和限制 |
|---|---|---|
| [海口市公共资源交易中心，环海甸岛岸线贯通工程](https://ggzy.haikou.gov.cn/gonggao/80708) | 2024 年项目范围，官方文字 | 只作范围参考，未取得可复用竣工矢量。向市资规部门申请现状建筑轮廓、地形控制点和正射资料，向道路、桥梁权属单位申请中心线、坡度、桥面净空和树位。登记坐标、垂直基准、测量时间与用途授权后方能对齐。尚无该批 A 级输入 |
| [Geofabrik 海南](https://download.geofabrik.de/asia/china/hainan/) · [PBF](https://download.geofabrik.de/asia/china/hainan-latest.osm.pbf) | 2026-12-12 21:21:21 UTC 本地快照，EPSG:4326，B | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL 1.0。海口工作界关系 2784613 非法定界线。12,290 条道路、3,961 个建筑面。节点可核查，标签时间为编辑时间。无宽度标签的场景宽度为 D，不据此切楼。分发前复核衍生数据库义务 |
| Che et al. [3D-GloBFP Part IX v4](https://doi.org/10.6084/m9.figshare.28904453.v4) · [2268](https://ndownloader.figshare.com/files/54101366) · [2225](https://ndownloader.figshare.com/files/54101450) | 约 2020 年，2025 发布，WGS84，轮廓与估高 C | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。Atlas 留存 236,600 面。处理包括筛选、去重、投影、索引。近年建筑、超高层缺漏须实测，模型高度不等于测量楼高 |
| [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) · [来源条款](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) | S3 对象 2017，SRTM/GMTED2010 更早，Z13 EPSG:3857，派生 20 米，C | 本地 terrain/full 与 processed。保留 Mapzen、USGS 分源署名。未校准潮位和工程标高，保留原生地形 |
| [OpenTopography Copernicus DEM](https://portal.opentopography.org/datasetMetadata.jsp?otCollectionID=OT.032021.4326.1) | COP30 / COP90，DSM，C | 备选。下载前核验产品及高程基准、Copernicus 许可与 API 访问条件。未把屋顶当裸地 |
| [ESA WorldCover](https://esa-worldcover.org/en/data-access) | 本地 2021 v200，约 10 米，C | CC BY 4.0，地表类别参考，不能给出单树位置 |
| [JRC GHS-POP](https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php) | R2023A，原生 Mollweide 100 米，2020 估算、2025 预测，C | 本地 Population Engine 的 density-grid，保留欧委会 JRC 署名及产品声明，仅作权重。不能与 UTM 按行对齐 |
| [WorldPop 2020](https://hub.worldpop.org/geodata/summary?id=29818) · [新版入口](https://hub.worldpop.org/geodata/summary?id=72927) | 本地 2020 为 30 弧秒 EPSG:4326，约 1 公里，C | University of Southampton / CIESIN，保留 CC BY 4.0 及具体产品例外。仅用于独立比较，不叠加人口或推断真实住户 |
| 现场街景、测高和影像 | 需记录拍摄日期、位置、方向、镜头及授权 | 待申请。仅凭地理吻合不能核验立面、树种或人行道宽度。未复制商业街景、个人信息或底图 |

## 三地实算

以下对照固定的 8815 交付表，未混入后续美术调整。宽相候选按 GloBFP 面 / OSM 建筑分件 / OSM 道路计数。双向偏差对两轮廓各顶点求到对方最近边的距离，再取两方向最大值，仅统计 0.75 米以内唯一候选，无孔简单面。道路用 streets.ri 的原始 way ID 查找，并量化瓦片各顶点到该 way 折线的最短距离。分位数为最近秩。高度只对匹配 GloBFP 的建筑比较原生 b[1]/10 与模型值。

| 样区 | 候选 | 唯一匹配 / 原生建筑 | 轮廓偏差 P95 米 | 估高样本 / 绝对差中位米 | 同 ID 路段 / 总数 | 道路顶点数 / P95 米 |
|---|---|---|---:|---|---|---|
| 府城 -4_3 | 627 / 0 / 18 | 535 / 535 | 0.1314 | 535 / 0.0448 | 59 / 59 | 118 / 0.1419 |
| 海甸 -6_-4 | 263 / 25 / 113 | 240 / 241 | 0.1281 | 217 / 0.0475 | 293 / 293 | 586 / 0.1198 |
| 世纪大桥 -8_-3 | 74 / 27 / 84 | 88 / 89 | 0.1274 | 63 / 0.0407 | 297 / 297 | 594 / 0.1087 |

863 / 865 轮廓近似吻合，但量化到分米后逐顶点严格相等仅 3 个。两处不唯一或未匹配记录保留复核，不自动覆盖。815 个估高样本均与模型高度差小于 0.10 米。这反映同源转换的保真度，不能证明真实建筑同样准确。府城瓦片没有匹配到 OSM 建筑源，尤其不能据此断言完整复原传统民居。
