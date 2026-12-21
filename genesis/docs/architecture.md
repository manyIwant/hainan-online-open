# Genesis 技术地图

```mermaid
flowchart LR
  A[WGS84 GeoJSONL / DEM / GloBFP] --> B[ingest.py]
  B --> C[空间索引与来源回执]
  C --> D[8815 tile b/r/a/w/t]
  D --> E[Genesis rules.py]
  E --> F[styles / streets / life sidecars]
  F --> G[genesis.mount]
  G --> H[8815 delivery-index public assets]
  H --> I[流式 worker 与运行时裁剪]
```

## 坐标

R6 原点是 `(110.39199951510668, 20.029393510835042)`。X 向东，Z 向南。米制近似使用 `D=6378137*pi/180` 和 `E=D*cos(origin_lat)`。瓦片键必须使用 `floor(x/1000)_floor(z/1000)`，负数也向负无穷取整。原生几何使用分米整数。树数组是 `[x_dm,z_dm,height_dm]`，树高使用确定性 6.5–10.5 米范围。

## 数据可信度

A级是官方工程范围或现场测量。B级是带版本的 OSM 几何。C级是 GloBFP 2020 轮廓和高度模型、DEM、WorldCover 和人口栅格。D级是海口规则推断出的外观、树点和街设。几何对照只能证明转换保真，不能表示现场测量准确率。

## 隔离

原始南宁文件不会被当作海口输入。运行时资源必须先从 delivery-index 的 `SHA256 -> game/assets/public/<sha>/city/...` 读取。Genesis 只覆盖三个签名瓦片和明确的空院落 sidecar。完整底包、私有增量压缩包、原作者人物、交通、音频、纹理和缓存仍在外部授权依赖中。
