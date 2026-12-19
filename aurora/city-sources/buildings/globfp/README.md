# 海口 · 3D-GloBFP 建筑候选层

此层是**约 2020 年的建筑足迹及模型估高**，不是现状普查、逐栋实测或可直接套用的楼层。以海口 OSM 关系 2784613 作为工作范围（含水域，不声明法定边界），仅做相交筛选，不将面切碎。原作没有参与这条生产链。

## 来源、署名与使用范围

- Che, Yangzi; Li, Xuecao; Liu, Xiaoping; Wang, Yuhao; Liao, Weilin; Zheng, Xianwei; et al. (2025). *3D-GloBFP: the first global three-dimensional building footprint dataset (PART Ⅸ, grid ID: 2000–2299)*. [Figshare v4](https://doi.org/10.6084/m9.figshare.28904453.v4). [总目录 v2、切片表和下载清单](https://doi.org/10.5281/zenodo.15487037) · [论文及模型验证范围](https://doi.org/10.5194/essd-16-5357-2024)。
- 建筑源按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 标示。总目录 API 的 license 为 cc-by-4.0。具体版本 Figshare API 此次未给出 license 值，所以另查[该版本 DOI 的 DataCite 注册元数据](https://api.datacite.org/dois/10.6084/m9.figshare.28904453.v4)，其 rightsList 明确 cc-by-4.0。保留署名、许可链接、来源和改动说明；不表示原作者认可本游戏。改变包括地理筛选、去重、字段化、索引和压缩，未改变估高或按道路裁楼。
- 工作边界 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)，[relation 2784613](https://www.openstreetmap.org/relation/2784613)。边界本身另存，不在楼体流中混入 OSM 道路或楼房；涉及公开衍生数据库时须单独审查署名、同许可和提供途径。不要把全部图层视为同一授权。仅使用获许可的数据，不访问私人端点。
- 数据集年份与版本发布日期不同。论文的跨区域误差不能当海口本地精度，现场误差未知。海口工作区仅 8 个估高超过 100 m，显著高楼应另行核查。桥西示例 21 面，最高约 10.52 m，并不覆盖后来建成的教师住宅，应保留更高等级、更近期的独立实证。

## 产物与质量

- catalog.json：边界摘要、原始网格 URL、文件哈希、格式和范围说明、每分片路径、字节、条数、SHA-256。checks.json：独立回查结果。review.json：同环重复记录的保留 ID、重复 ID、规范化几何哈希、重复属性和高度；无效候选只登记，不擅自修复。
- data/*.geojsonl.gz：gzip 解压后每行一个 GeoJSON Feature（不是 FeatureCollection）。EPSG:4326，经度、纬度；GeoJSON 的环方向按格式转换，不插新点、不裁边、不简化。id 格式 globfp:网格号:源记录零基行；仅对所列版本稳定。properties.raw 为读出的 DBF 属性，目标字段 height_m 是原始 Height（米），height_basis=model_2020；禁止直接除以三转换为真实层数。
- 用 world_grid.shp 对工作区求交，只下载 #2268 与 #2225，原 ZIP 合计 117,510,504 字节。两档共 1,596,408 行，包围框候选 337,598；精确相交后排除 100,876 个外部对象、隔离 122 个规范化完全等环，保留 236,600 个候选面；其中 72 个跨界。#2268 先读，等环先到者仅作存储代表，不能据此定哪份高度更准。以面内代表点 0.05° 归档，105 个有数据格、110 个压缩分片、22,307,127 字节，最大分片 663,177 字节。面积、导航和业务用图不能直接用角度计算。
- 独立回查每分片哈希、行数、唯一 ID、边界相交、有效性、正高度和索引归属；每片首、中、尾抽查共 327 个源记录，DBF 属性和几何与原件相符。这不是全部 236,600 行逐点回查，更不是现场核验。跨来源实体、近似重叠、地物改建、裙楼/塔楼与相邻来源优先级另行判定。不要把示例与全集相加，二者有重叠。

## 从云端重建

在独立云端空工作目录运行，原 ZIP 及展开的世界分格放在版本库外。Python 3.12，测试版本 numpy 2.5.5、shapely 2.2.0、pyshp 3.1.14；可在隔离环境安装。第二参数是上游保留的海口 OSM 边界 FeatureCollection 文件，不是整省矩形。以本次 catalog.json 内的 boundary_sha256 为复现依据，使用较新边界出现变化时，另起版本并复审。

    python fetch.py /tmp/haikou-globfp-cache
    python process.py /tmp/haikou-globfp-cache /path/to/osm-haikou.geojson /tmp/haikou-buildings
    python verify.py /tmp/haikou-globfp-cache /path/to/osm-haikou.geojson /tmp/haikou-buildings

第二步输出目录必须不存在；若仅测桥西，在第二步末尾附 --sample 并另取路径。fetch.py 查询主目录、分片及许可，按来源 MD5 与本批 SHA-256 校验，遇到版本变化、缓存不一致应停止并在新缓存中重新获取，禁止覆盖原始输入。只上传经过审查的程序、署名、目录和筛选产物，不发整块原件、第三方依赖或缓存。空数据格计数为零，不能解释为现实不存在楼房。
